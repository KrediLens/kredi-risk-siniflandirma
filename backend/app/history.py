"""KrediLens arka uç — başvuru geçmişi (GET /applications, GET /applications/{id}).

Kayıtlı başvuruları ve her birinin SON tahminini okur; hiçbir şey yazmaz, tabloları değiştirmez.
Kayıt yazmayan tahminler (POST /predict?save=false) burada görünmez.
"""
from __future__ import annotations

from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .db import Application, Prediction
from .input_warnings import InputRanges
from .model_service import ModelService
from .schemas import (ApplicationDetail, ApplicationList, ApplicationListItem, Explanation, PredictionBrief,
                      StoredApplication, StoredPrediction)


def _utc(dt: datetime) -> datetime:
    """SQLite saat dilimsiz saklar (değerler UTC'dir); yanıtta saat dilimi her zaman belirtilir."""
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _latest_predictions(db: Session, application_ids: list[int]) -> dict[int, Prediction]:
    """Verilen başvuruların en son tahminleri (başvuru başına tek sorgu yerine toplu)."""
    if not application_ids:
        return {}
    latest_ids = (select(func.max(Prediction.id))
                  .where(Prediction.application_id.in_(application_ids))
                  .group_by(Prediction.application_id))
    rows = db.execute(select(Prediction).where(Prediction.id.in_(latest_ids))).scalars().all()
    return {p.application_id: p for p in rows}


def list_applications(db: Session, limit: int, offset: int) -> ApplicationList:
    total = db.execute(select(func.count(Application.id))).scalar_one()
    apps = db.execute(
        select(Application).order_by(Application.created_at.desc(), Application.id.desc())
        .limit(limit).offset(offset)
    ).scalars().all()
    preds = _latest_predictions(db, [a.id for a in apps])

    items = []
    for a in apps:
        p = preds.get(a.id)
        items.append(ApplicationListItem(
            id=a.id,
            created_at=_utc(a.created_at),
            loan_amnt=a.loan_amnt,
            purpose=a.purpose,
            annual_inc=a.annual_inc,
            fico_range_low=a.fico_range_low,
            fico_range_high=a.fico_range_high,
            prediction=None if p is None else PredictionBrief(
                prediction_id=p.id,
                probability_default=p.probability_default,
                risk_group=p.risk_group,
                model_version=p.model_version,
                is_mock_model=p.is_mock_model,
                created_at=_utc(p.created_at),
            ),
        ))
    return ApplicationList(total=total, limit=limit, offset=offset, items=items)


def _provisional(p: Prediction, model: ModelService) -> bool | None:
    """Eşiklerin geçici olup olmadığı tahminle birlikte KAYDEDİLMEZ. Kayıt, şu an yüklü modelle ve aynı
    eşiklerle üretilmişse yüklü modelin bilgisi kullanılır; aksi hâlde bilinmiyor (None) döner."""
    if p.model_version == model.version and p.thresholds == model.thresholds.as_dict():
        return model.thresholds.provisional
    return None


def _explanation(raw: dict | None) -> Explanation | None:
    """Kayıtlı gerekçe güncel biçime uymuyorsa (eski kayıt) gerekçesiz döner; yanıt bozulmaz."""
    if raw is None:
        return None
    try:
        return Explanation.model_validate(raw)
    except ValidationError:
        return None


def get_application(db: Session, application_id: int, model: ModelService,
                    input_ranges: InputRanges | None = None) -> ApplicationDetail | None:
    """Uyarılar kayıtla birlikte saklanmaz; kayıtlı girdiler şu anki aralık tablosuyla yeniden denetlenir."""
    a = db.get(Application, application_id)
    if a is None:
        return None
    p = _latest_predictions(db, [a.id]).get(a.id)
    stored = StoredApplication.model_validate(a, from_attributes=True)
    return ApplicationDetail(
        id=a.id,
        created_at=_utc(a.created_at),
        request_id=a.request_id,
        application=stored,
        input_warnings=input_ranges.check(stored, stored.application_date) if input_ranges is not None else [],
        input_warnings_checked=input_ranges is not None,
        prediction=None if p is None else StoredPrediction(
            prediction_id=p.id,
            probability_default=p.probability_default,
            risk_group=p.risk_group,
            model_version=p.model_version,
            is_mock_model=p.is_mock_model,
            thresholds=p.thresholds,
            thresholds_provisional=_provisional(p, model),
            # Eski kayıtlarda taban olasılık yoktur; kaydı üreten model yüklü modelse eklenir.
            explanation=_explanation(
                model.with_base_probability(p.explanation) if p.model_version == model.version else p.explanation
            ),
            created_at=_utc(p.created_at),
        ),
    )
