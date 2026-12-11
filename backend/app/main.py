"""KrediLens arka uç — FastAPI uygulaması.

Çalıştırma (depo kökünden):
    uvicorn backend.app.main:app --reload

Uç noktalar:
    GET  /health          servis, veritabanı ve model durumu
    GET  /stats/summary   portföy özeti (risk grubu dağılımı, günlük sayılar)
    GET  /models/metrics  model ölçütleri (Tunahan'ın ölçüt dosyasından; varsayılan reports/bureau_metrics.json)
    GET  /models/test-results  test kümesi 2015 sonuçları (H2–H5, H8, kalibrasyon; reports/test/)
    POST /predict         başvuruyu alır, temerrüt olasılığı + risk grubu + Türkçe gerekçe döndürür ve kaydeder
                          (?save=false: kaydetmeden yalnızca hesaplar); eğitim aralığı dışındaki girdiler
                          input_warnings listesinde döner (istek reddedilmez)
    GET  /applications        kayıtlı başvurular, en yeniden eskiye (limit, offset)
    GET  /applications/{id}   tek başvurunun girdileri ve son tahmini
"""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone

from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db import Application, Prediction, init_db, make_engine, make_session_factory
from .errors import error_response, field_error, install_error_handlers
from .history import get_application, list_applications
from .input_warnings import InputRanges
from .metrics import MetricsStore, MetricsUnavailable
from .model_service import ModelService
from .schemas import (ApplicationDetail, ApplicationList, HealthResponse, LoanApplication, ModelMetricsResponse,
                      PredictionResponse, StatsSummary, TestResultsResponse)
from .stats import portfolio_summary
from .test_results import TestResultsStore

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("kredilens.api")


def create_app(settings: Settings | None = None, model_service: ModelService | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = make_engine(settings.database_url)
        init_db(engine)
        app.state.engine = engine
        app.state.session_factory = make_session_factory(engine)
        app.state.model = model_service or ModelService.from_settings(settings)
        app.state.metrics = MetricsStore(settings.metrics_path)
        app.state.test_results = TestResultsStore(settings.test_results_path)
        app.state.input_ranges = InputRanges.load(settings.input_ranges_path)
        yield
        engine.dispose()

    app = FastAPI(title="KrediLens API", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = rid
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("request_id=%s path=%s beklenmeyen hata", rid, request.url.path)
            response = error_response(request, 500, "Sunucu hatası", log_error=False)
        response.headers["X-Request-ID"] = rid
        # Sunucuda geçen süre (doğrulama, model, gerekçe, veritabanı yazımı); ağ ve istemci payı hariç.
        # Yük testi (H7) uçtan uca süreyi bu değerle ayrıştırır.
        response.headers["X-Process-Time-Ms"] = f"{(time.perf_counter() - started) * 1000:.2f}"
        return response

    install_error_handlers(app)

    def get_db(request: Request):
        db: Session = request.app.state.session_factory()
        try:
            yield db
        finally:
            db.close()

    @app.get("/health", response_model=HealthResponse)
    def health(request: Request, db: Session = Depends(get_db)):
        model: ModelService = request.app.state.model
        try:
            db.execute(text("SELECT 1"))
            db_status = "ok"
        except Exception:
            log.exception("Veritabanı denetimi başarısız")
            db_status = "error"
        return HealthResponse(
            status="ok" if db_status == "ok" else "degraded",
            database=db_status,
            model_version=model.version,
            is_mock_model=model.is_mock,
        )

    @app.post("/predict", response_model=PredictionResponse)
    def predict(
        payload: LoanApplication,
        request: Request,
        db: Session = Depends(get_db),
        save: bool = Query(True, description="false: tahmin ve gerekçe üretilir, veritabanına yazılmaz (simülatör)"),
    ):
        model: ModelService = request.app.state.model
        app_date = payload.application_date or date.today()
        if payload.earliest_cr_line > app_date:
            raise HTTPException(status_code=422,
                                detail=field_error("earliest_cr_line", "Başvuru tarihinden sonra olamaz."))

        prob, group, explanation = model.predict(payload, app_date)

        ranges: InputRanges | None = request.app.state.input_ranges
        warnings = ranges.check(payload, app_date) if ranges is not None else []
        if warnings:
            log.info("request_id=%s girdi uyarısı: %s", request.state.request_id,
                     ",".join(f"{w['field']}:{w['kind']}" for w in warnings))
        warn_fields = {"input_warnings": warnings, "input_warnings_checked": ranges is not None}

        if not save:
            # Kayıtsız kip: simülatörün denemeleri başvuru geçmişine ve portföy özetine girmez.
            log.info("request_id=%s kayıtsız tahmin p=%.4f grup=%s model=%s",
                     request.state.request_id, prob, group, model.version)
            return PredictionResponse(
                prediction_id=None,
                application_id=None,
                saved=False,
                probability_default=prob,
                risk_group=group,
                model_version=model.version,
                is_mock_model=model.is_mock,
                thresholds=model.thresholds.as_dict(),
                thresholds_provisional=model.thresholds.provisional,
                explanation=explanation,
                created_at=datetime.now(timezone.utc),
                **warn_fields,
            )

        application = Application(
            request_id=request.state.request_id,
            **payload.model_dump(exclude={"application_date", "home_ownership", "purpose"}),
            home_ownership=payload.home_ownership.value,
            purpose=payload.purpose.value,
            application_date=app_date,
        )
        pred = Prediction(
            application=application,
            probability_default=prob,
            risk_group=group,
            model_version=model.version,
            is_mock_model=model.is_mock,
            thresholds=model.thresholds.as_dict(),
            explanation=explanation,
        )
        db.add_all([application, pred])
        db.commit()
        log.info("request_id=%s prediction_id=%s p=%.4f grup=%s model=%s",
                 request.state.request_id, pred.id, prob, group, model.version)

        return PredictionResponse(
            prediction_id=pred.id,
            application_id=application.id,
            saved=True,
            probability_default=prob,
            risk_group=group,
            model_version=model.version,
            is_mock_model=model.is_mock,
            thresholds=model.thresholds.as_dict(),
            thresholds_provisional=model.thresholds.provisional,
            explanation=explanation,
            created_at=pred.created_at,
            **warn_fields,
        )

    @app.get("/applications", response_model=ApplicationList)
    def applications_list(
        db: Session = Depends(get_db),
        limit: int = Query(50, ge=1, le=200, description="Sayfadaki kayıt sayısı"),
        offset: int = Query(0, ge=0, description="Atlanacak kayıt sayısı"),
    ):
        return list_applications(db, limit, offset)

    @app.get("/applications/{application_id}", response_model=ApplicationDetail)
    def applications_detail(application_id: int, request: Request, db: Session = Depends(get_db)):
        detail = get_application(db, application_id, request.app.state.model, request.app.state.input_ranges)
        if detail is None:
            raise HTTPException(status_code=404, detail="Başvuru bulunamadı")
        return detail

    @app.get("/stats/summary", response_model=StatsSummary)
    def stats_summary(
        db: Session = Depends(get_db),
        start: Optional[date] = Query(None, description="Başlangıç günü (dahil, UTC)"),
        end: Optional[date] = Query(None, description="Bitiş günü (dahil, UTC)"),
        model_version: Optional[str] = Query(None, description="Yalnızca bu model sürümünün tahminleri"),
        include_mock: bool = Query(True, description="Sahte model tahminleri dahil edilsin mi"),
    ):
        if start and end and start > end:
            raise HTTPException(status_code=422, detail="start, end'den sonra olamaz")
        return portfolio_summary(db, start, end, model_version, include_mock)

    @app.get("/models/metrics", response_model=ModelMetricsResponse)
    def models_metrics(request: Request):
        try:
            return request.app.state.metrics.summary(request.app.state.model.version)
        except MetricsUnavailable as e:
            raise HTTPException(status_code=503, detail=str(e))

    @app.get("/models/test-results", response_model=TestResultsResponse)
    def models_test_results(request: Request):
        try:
            return request.app.state.test_results.summary(request.app.state.model.version)
        except MetricsUnavailable as e:
            raise HTTPException(status_code=503, detail=str(e))

    return app


app = create_app()
