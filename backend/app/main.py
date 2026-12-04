"""KrediLens arka uç — FastAPI uygulaması.

Çalıştırma (depo kökünden):
    uvicorn backend.app.main:app --reload

Uç noktalar:
    GET  /health    servis, veritabanı ve model durumu
    POST /predict   başvuruyu alır, temerrüt olasılığı + risk grubu + Türkçe gerekçe döndürür ve kaydeder
"""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager
from datetime import date

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db import Application, Prediction, init_db, make_engine, make_session_factory
from .model_service import ModelService
from .schemas import HealthResponse, LoanApplication, PredictionResponse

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
        yield
        engine.dispose()

    app = FastAPI(title="KrediLens API", version="0.1.0", lifespan=lifespan)

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = rid
        try:
            response = await call_next(request)
        except Exception:
            log.exception("request_id=%s path=%s beklenmeyen hata", rid, request.url.path)
            response = JSONResponse(status_code=500,
                                    content={"detail": "Sunucu hatası", "request_id": rid})
        response.headers["X-Request-ID"] = rid
        return response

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
    def predict(payload: LoanApplication, request: Request, db: Session = Depends(get_db)):
        model: ModelService = request.app.state.model
        app_date = payload.application_date or date.today()
        if payload.earliest_cr_line > app_date:
            raise HTTPException(status_code=422, detail="earliest_cr_line başvuru tarihinden sonra olamaz")

        prob, group, explanation = model.predict(payload, app_date)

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
            probability_default=prob,
            risk_group=group,
            model_version=model.version,
            is_mock_model=model.is_mock,
            thresholds=model.thresholds.as_dict(),
            thresholds_provisional=model.thresholds.provisional,
            explanation=explanation,
            created_at=pred.created_at,
        )

    return app


app = create_app()
