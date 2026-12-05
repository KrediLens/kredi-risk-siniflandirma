"""KrediLens arka uç — gösterim için tohum verisi.

Veritabanına YAPAY başvurular ekler ki başvuru geçmişi ve portföy paneli boş açılmasın.

    python -m backend.db.seed_demo                 # 60 başvuru, son 14 güne yayılmış
    python -m backend.db.seed_demo --count 120 --days 30
    python -m backend.db.seed_demo --replace       # önceki tohum kayıtlarını silip yeniden ekle
    python -m backend.db.seed_demo --clear         # yalnızca tohum kayıtlarını sil

Compose yığınında:
    docker compose exec api python -m backend.db.seed_demo

Kurallar:
- Başvurular bu betikte üretilir; gerçek kredi verisinden ALINMAZ ve hiçbir veri dosyası okunmaz.
  Değer aralıkları gösterim için seçilmiştir, eğitim verisinin dağılımını yansıtmaz.
- Tahminler elle yazılmaz: her başvuru /predict ile aynı model servisinden geçer. Sahte model yüklüyse
  kayıtlar is_mock_model=true olur ve portföy panelinde ancak "sahte model tahminlerini dahil et" ile görünür.
- Tohum kayıtlarının request_id değeri "tohum-" ile başlar. --replace ve --clear YALNIZCA bu kayıtları
  siler; arayüzden girilen başvurulara dokunulmaz.
- Aynı --seed, --count ve --days ile üretilen başvurular aynıdır; kayıt zamanları çalıştırma anına göredir.
"""
from __future__ import annotations

import argparse
import random
import sys
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from backend.app.config import Settings, get_settings
from backend.app.db import Application, Prediction, init_db, make_engine, make_session_factory
from backend.app.model_service import ModelService
from backend.app.schemas import HomeOwnership, LoanApplication, Purpose

SEED_PREFIX = "tohum-"

# (değer, ağırlık): gösterimde çeşitlilik olsun diye seçildi; veriden türetilmedi.
_PURPOSES = [(Purpose.debt_consolidation, 8), (Purpose.credit_card, 4), (Purpose.home_improvement, 2),
             (Purpose.major_purchase, 1), (Purpose.small_business, 1), (Purpose.car, 1), (Purpose.medical, 1),
             (Purpose.other, 2)]
_HOMES = [(HomeOwnership.MORTGAGE, 5), (HomeOwnership.RENT, 4), (HomeOwnership.OWN, 1)]


def _pick(rng: random.Random, weighted):
    values, weights = zip(*weighted)
    return rng.choices(values, weights=weights, k=1)[0]


def generate(count: int, days: int, seed: int, now: datetime) -> list[tuple[LoanApplication, datetime]]:
    """Yapay başvurular ve kayıt zamanları (UTC), eskiden yeniye sıralı. Hiçbir kayıt `now`dan sonra değildir."""
    rng = random.Random(seed)
    today = now.date()
    out = []
    for _ in range(count):
        app_date = today - timedelta(days=rng.randrange(days))
        created = datetime.combine(app_date, time(rng.randrange(8, 18), rng.randrange(60)), tzinfo=timezone.utc)
        if created > now:
            # Bugüne düşen kayıt gelecekte görünmesin: günün başı ile şu an arasına çekilir.
            start = datetime.combine(today, time.min, tzinfo=timezone.utc)
            created = start + (now - start) * rng.random()
        fico = min(850, max(600, int(rng.gauss(700, 35)) // 5 * 5))
        application = LoanApplication(
            loan_amnt=rng.randrange(2, 71) * 500,
            annual_inc=rng.randrange(25, 181) * 1000,
            dti=round(min(45.0, max(1.0, rng.gauss(18, 8))), 1),
            emp_length=rng.choice([None, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 10, 10]),
            home_ownership=_pick(rng, _HOMES),
            purpose=_pick(rng, _PURPOSES),
            fico_range_low=fico,
            fico_range_high=min(850, fico + 4),
            open_acc=rng.randrange(2, 26),
            delinq_2yrs=rng.choices([0, 1, 2, 3], weights=[80, 12, 5, 3], k=1)[0],
            revol_util=None if rng.random() < 0.03 else round(min(100.0, max(0.0, rng.gauss(50, 24))), 1),
            inq_last_6mths=rng.choices([0, 1, 2, 3, 4], weights=[45, 28, 15, 8, 4], k=1)[0],
            earliest_cr_line=date(app_date.year - rng.randrange(4, 31), rng.randrange(1, 13), 1),
            application_date=app_date,
        )
        out.append((application, created))
    out.sort(key=lambda pair: pair[1])
    return out


def count_seed(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Application)
                     .where(Application.request_id.like(SEED_PREFIX + "%"))) or 0


def clear_seed(db: Session) -> int:
    """Yalnızca tohum başvurularını ve onların tahminlerini siler; silinen başvuru sayısını döndürür."""
    ids = select(Application.id).where(Application.request_id.like(SEED_PREFIX + "%"))
    db.execute(delete(Prediction).where(Prediction.application_id.in_(ids)))
    removed = db.execute(delete(Application).where(Application.request_id.like(SEED_PREFIX + "%"))).rowcount
    return removed or 0


def insert_seed(db: Session, model: ModelService, rows: list[tuple[LoanApplication, datetime]]) -> dict[str, int]:
    groups: dict[str, int] = {}
    for i, (payload, created) in enumerate(rows, start=1):
        prob, group, explanation = model.predict(payload, payload.application_date)
        application = Application(
            request_id=f"{SEED_PREFIX}{i:04d}",
            created_at=created,
            **payload.model_dump(exclude={"home_ownership", "purpose"}),
            home_ownership=payload.home_ownership.value,
            purpose=payload.purpose.value,
        )
        db.add(application)
        db.add(Prediction(
            application=application, created_at=created, probability_default=prob, risk_group=group,
            model_version=model.version, is_mock_model=model.is_mock,
            thresholds=model.thresholds.as_dict(), explanation=explanation,
        ))
        groups[group] = groups.get(group, 0) + 1
    return groups


def run(settings: Settings, *, count: int, days: int, seed: int, replace: bool = False, clear: bool = False,
        now: datetime | None = None, out=sys.stdout) -> int:
    engine = make_engine(settings.database_url)
    init_db(engine)
    try:
        with make_session_factory(engine)() as db:
            if clear:
                removed = clear_seed(db)
                db.commit()
                print(f"{removed} tohum başvurusu silindi.", file=out)
                return 0

            existing = count_seed(db)
            if existing and not replace:
                print(f"Veritabanında zaten {existing} tohum başvurusu var; bir şey eklenmedi. "
                      "Yeniden üretmek için --replace, silmek için --clear kullanın.", file=out)
                return 0
            if existing:
                print(f"{clear_seed(db)} eski tohum başvurusu silindi.", file=out)

            model = ModelService.from_settings(settings)
            rows = generate(count, days, seed, now or datetime.now(timezone.utc))
            groups = insert_seed(db, model, rows)
            db.commit()

        summary = ", ".join(f"{g}: {n}" for g, n in sorted(groups.items(), key=lambda kv: -kv[1]))
        print(f"{len(rows)} yapay başvuru eklendi (son {days} gün). Model: {model.version}. Risk grupları: {summary}.",
              file=out)
        if model.is_mock:
            print("UYARI: sahte model yüklü; bu tahminler gerçek değildir. Portföy panelinde görmek için "
                  "\"sahte model tahminlerini dahil et\" seçeneğini açın.", file=out)
        if model.thresholds.provisional:
            print("UYARI: risk grupları geçici eşiklerle belirlendi.", file=out)
        return 0
    finally:
        engine.dispose()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Gösterim için yapay başvurular ekler (tahminler yüklü modelden).")
    p.add_argument("--count", type=int, default=60, help="eklenecek başvuru sayısı (varsayılan 60)")
    p.add_argument("--days", type=int, default=14, help="kayıtların yayılacağı gün sayısı (varsayılan 14)")
    p.add_argument("--seed", type=int, default=42, help="rastgele sayı tohumu (varsayılan 42)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--replace", action="store_true", help="önceki tohum kayıtlarını silip yeniden ekle")
    g.add_argument("--clear", action="store_true", help="yalnızca tohum kayıtlarını sil")
    a = p.parse_args(argv)
    if not 1 <= a.count <= 5000:
        p.error("--count 1 ile 5000 arasında olmalı")
    if not 1 <= a.days <= 365:
        p.error("--days 1 ile 365 arasında olmalı")
    return run(get_settings(), count=a.count, days=a.days, seed=a.seed, replace=a.replace, clear=a.clear)


if __name__ == "__main__":
    raise SystemExit(main())
