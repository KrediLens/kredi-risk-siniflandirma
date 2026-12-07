"""KrediLens arka uç — veritabanı bağlantısı ve ORM tabloları (SQLAlchemy 2.x).

Tablolar:
  applications : gelen başvurunun ham alanları
  predictions  : her başvuru için model çıktısı (olasılık, risk grubu, model sürümü, eşikler)
"""
from __future__ import annotations

import logging
from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Date, DateTime, Float, ForeignKey, Integer, String, create_engine, inspect, text)
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from sqlalchemy.pool import StaticPool


log = logging.getLogger("kredilens.db")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Application(Base):
    __tablename__ = "applications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    request_id: Mapped[str | None] = mapped_column(String(64), index=True)

    loan_amnt: Mapped[float] = mapped_column(Float, nullable=False)
    annual_inc: Mapped[float] = mapped_column(Float, nullable=False)
    dti: Mapped[float] = mapped_column(Float, nullable=False)
    emp_length: Mapped[int | None] = mapped_column(Integer)
    home_ownership: Mapped[str] = mapped_column(String(16), nullable=False)
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    fico_range_low: Mapped[int] = mapped_column(Integer, nullable=False)
    fico_range_high: Mapped[int] = mapped_column(Integer, nullable=False)
    open_acc: Mapped[int] = mapped_column(Integer, nullable=False)
    delinq_2yrs: Mapped[int] = mapped_column(Integer, nullable=False)
    revol_util: Mapped[float | None] = mapped_column(Float)
    inq_last_6mths: Mapped[int] = mapped_column(Integer, nullable=False)
    earliest_cr_line: Mapped[date] = mapped_column(Date, nullable=False)
    application_date: Mapped[date] = mapped_column(Date, nullable=False)

    # T5.2 kredi raporu alanları (20 adet, hepsi boş bırakılabilir; schemas.BureauFields ile aynı ad ve sıra)
    acc_open_past_24mths: Mapped[int | None] = mapped_column(Integer)
    bc_open_to_buy: Mapped[float | None] = mapped_column(Float)
    mths_since_recent_bc: Mapped[int | None] = mapped_column(Integer)
    total_bc_limit: Mapped[float | None] = mapped_column(Float)
    revol_bal: Mapped[float | None] = mapped_column(Float)
    bc_util: Mapped[float | None] = mapped_column(Float)
    avg_cur_bal: Mapped[float | None] = mapped_column(Float)
    mo_sin_old_il_acct: Mapped[int | None] = mapped_column(Integer)
    tot_hi_cred_lim: Mapped[float | None] = mapped_column(Float)
    mths_since_recent_inq: Mapped[int | None] = mapped_column(Integer)
    mo_sin_old_rev_tl_op: Mapped[int | None] = mapped_column(Integer)
    num_tl_op_past_12m: Mapped[int | None] = mapped_column(Integer)
    total_acc: Mapped[int | None] = mapped_column(Integer)
    num_il_tl: Mapped[int | None] = mapped_column(Integer)
    mo_sin_rcnt_tl: Mapped[int | None] = mapped_column(Integer)
    total_rev_hi_lim: Mapped[float | None] = mapped_column(Float)
    total_bal_ex_mort: Mapped[float | None] = mapped_column(Float)
    total_il_high_credit_limit: Mapped[float | None] = mapped_column(Float)
    percent_bc_gt_75: Mapped[float | None] = mapped_column(Float)
    mths_since_last_delinq: Mapped[int | None] = mapped_column(Integer)

    predictions: Mapped[list["Prediction"]] = relationship(back_populates="application")


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(ForeignKey("applications.id"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    probability_default: Mapped[float] = mapped_column(Float, nullable=False)
    risk_group: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    model_version: Mapped[str] = mapped_column(String(128), nullable=False)
    is_mock_model: Mapped[bool] = mapped_column(nullable=False)
    thresholds: Mapped[dict] = mapped_column(JSON, nullable=False)
    # SHAP gerekçeleri sonraki görevde doldurulacak
    explanation: Mapped[dict | None] = mapped_column(JSON)

    application: Mapped[Application] = relationship(back_populates="predictions")


def make_engine(database_url: str) -> Engine:
    if database_url.startswith("sqlite"):
        if make_url(database_url).database in (None, "", ":memory:"):
            # Testler için bellek içi SQLite: tüm bağlantılar aynı veritabanını görsün
            return create_engine(database_url, connect_args={"check_same_thread": False}, poolclass=StaticPool)
        # Dosya tabanlı SQLite (yerel geliştirme): tek bağlantıyı iş parçacıkları arasında paylaşmak koşut
        # isteklerde hataya yol açar. Her istek havuzdan kendi bağlantısını alır; aynı anda yazanlar
        # "database is locked" hatası yerine kilidin açılmasını bekler (timeout, saniye).
        return create_engine(database_url, connect_args={"check_same_thread": False, "timeout": 30})
    return create_engine(database_url, pool_pre_ping=True)


def make_session_factory(engine: Engine) -> sessionmaker:
    return sessionmaker(bind=engine, expire_on_commit=False)


def add_missing_columns(engine: Engine) -> list[str]:
    """Var olan tablolara, modelde tanımlı olup tabloda bulunmayan BOŞ BIRAKILABİLİR sütunları ekler.

    `create_all` yalnızca eksik tabloları oluşturur; daha önce oluşturulmuş bir veritabanında (ör. Compose'un
    kalıcı PostgreSQL birimi) yeni sütunlar kendiliğinden gelmez. Burada yalnızca sütun EKLENİR: hiçbir sütun
    silinmez, türü değiştirilmez, var olan kayıtlara dokunulmaz (yeni sütunlar eski kayıtlarda boş kalır).
    Zorunlu (NOT NULL) bir sütun eksikse eklenmez, hata verilir; o durum elle göç gerektirir.
    Dönüş: eklenen sütunlar ("tablo.sütun").
    """
    added: list[str] = []
    existing_tables = set(inspect(engine).get_table_names())
    for table in Base.metadata.sorted_tables:
        if table.name not in existing_tables:
            continue
        present = {c["name"] for c in inspect(engine).get_columns(table.name)}
        for column in table.columns:
            if column.name in present:
                continue
            if not column.nullable:
                raise RuntimeError(f"Veritabanında zorunlu sütun eksik: {table.name}.{column.name}; "
                                   "kendiliğinden eklenemez, elle göç gerekir.")
            ddl_type = column.type.compile(dialect=engine.dialect)
            with engine.begin() as conn:
                conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {ddl_type}'))
            added.append(f"{table.name}.{column.name}")
    return added


def init_db(engine: Engine) -> None:
    """Tabloları oluşturur (yoksa) ve var olan tablolara sonradan eklenen isteğe bağlı sütunları ekler.
    Kapsamlı şema göçleri (Alembic) ileride eklenebilir."""
    Base.metadata.create_all(engine)
    added = add_missing_columns(engine)
    if added:
        log.info("Veritabanına %d sütun eklendi: %s", len(added), ", ".join(added))
