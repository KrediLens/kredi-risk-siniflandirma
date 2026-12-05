"""KrediLens arka uç — veritabanı bağlantısı ve ORM tabloları (SQLAlchemy 2.x).

Tablolar:
  applications : gelen başvurunun ham alanları
  predictions  : her başvuru için model çıktısı (olasılık, risk grubu, model sürümü, eşikler)
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import (JSON, Date, DateTime, Float, ForeignKey, Integer, String, create_engine)
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker
from sqlalchemy.pool import StaticPool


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


def init_db(engine: Engine) -> None:
    """Tabloları oluşturur (yoksa). Şema göçleri (Alembic) ileride eklenebilir."""
    Base.metadata.create_all(engine)
