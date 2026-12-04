"""KrediLens arka uç — portföy özeti (GET /stats/summary).

Veritabanındaki tahminlerden risk grubu dağılımı, ortalama olasılıklar ve günlük sayılar.
Toplama SQL'de yapılır (PostgreSQL ve SQLite'ta çalışır).

Not: Risk grubu, tahmin anındaki eşiklere göre kaydedilir. Eşikler değişirse (geçici -> kalibre) eski
kayıtlar eski eşiklerle kalır; model_version / tarih süzgeciyle ayrılabilir.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import Integer, cast, func, select
from sqlalchemy.orm import Session

from .db import Prediction

RISK_GROUPS = ["Düşük", "Orta", "Yüksek"]


def _filters(start: date | None, end: date | None, model_version: str | None, include_mock: bool):
    conds = []
    if start is not None:
        conds.append(Prediction.created_at >= datetime.combine(start, time.min, tzinfo=timezone.utc))
    if end is not None:  # bitiş günü dahil
        conds.append(Prediction.created_at < datetime.combine(end + timedelta(days=1), time.min,
                                                              tzinfo=timezone.utc))
    if model_version:
        conds.append(Prediction.model_version == model_version)
    if not include_mock:
        conds.append(Prediction.is_mock_model.is_(False))
    return conds


def _utc_day(db: Session):
    """Günlük gruplama ifadesi. PostgreSQL'de timestamptz oturum saat dilimine göre güne çevrildiği
    için önce UTC'ye alınır; SQLite saat dilimsiz saklar (değerler zaten UTC)."""
    if db.get_bind().dialect.name == "postgresql":
        return func.date(func.timezone("UTC", Prediction.created_at))
    return func.date(Prediction.created_at)


def portfolio_summary(db: Session, start: date | None = None, end: date | None = None,
                      model_version: str | None = None, include_mock: bool = True) -> dict:
    conds = _filters(start, end, model_version, include_mock)

    total, mean_p, n_mock = db.execute(
        select(func.count(Prediction.id), func.avg(Prediction.probability_default),
               func.coalesce(func.sum(cast(Prediction.is_mock_model, Integer)), 0))
        .where(*conds)
    ).one()

    by_group = {g: (0, None) for g in RISK_GROUPS}
    for g, n, avg in db.execute(
        select(Prediction.risk_group, func.count(Prediction.id), func.avg(Prediction.probability_default))
        .where(*conds).group_by(Prediction.risk_group)
    ):
        by_group[g] = (n, avg)

    day = _utc_day(db)
    daily: dict[str, dict] = {}
    for d, g, n in db.execute(
        select(day, Prediction.risk_group, func.count(Prediction.id))
        .where(*conds).group_by(day, Prediction.risk_group).order_by(day)
    ):
        key = str(d)
        row = daily.setdefault(key, {"date": key, "total": 0, "counts": {x: 0 for x in RISK_GROUPS}})
        row["counts"][g] = row["counts"].get(g, 0) + n
        row["total"] += n

    by_version = {v: n for v, n in db.execute(
        select(Prediction.model_version, func.count(Prediction.id))
        .where(*conds).group_by(Prediction.model_version)
    )}

    return {
        "filters": {"start": start, "end": end, "model_version": model_version, "include_mock": include_mock},
        "total": total,
        "mock_predictions": int(n_mock),
        "mean_probability": None if mean_p is None else float(mean_p),
        "groups": [
            {
                "risk_group": g,
                "count": n,
                "share": (n / total) if total else 0.0,
                "mean_probability": None if avg is None else float(avg),
            }
            for g, (n, avg) in by_group.items()
        ],
        "daily": list(daily.values()),
        "by_model_version": by_version,
    }
