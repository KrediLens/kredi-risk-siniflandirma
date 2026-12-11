"""KrediLens arka uç — yapılandırma.

Tüm ayarlar ortam değişkenlerinden okunur (bkz. backend/.env.example). Varsayılanlar yerel geliştirme içindir.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Geçici risk eşikleri: GERÇEK DEĞİLDİR. Kalibre eşikler T4.3 + T5.3 sonrasında Tunahan'ın
# model kartından (model_card.json) gelecek. Raporlardaki sayılar bilerek kullanılmadı (CLAUDE.md Kural 4).
PROVISIONAL_LOW_THRESHOLD = 0.10
PROVISIONAL_HIGH_THRESHOLD = 0.20


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    return float(raw) if raw not in (None, "") else default


@dataclass(frozen=True)
class Settings:
    database_url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL", "postgresql+psycopg://kredilens:kredilens@localhost:5432/kredilens"
        )
    )
    # Eğitilmiş Pipeline (ön işleme + model). Varsayılan: dondurulmuş ana model (lgbm_bureau20 + Platt,
    # git etiketi model-v1-frozen). Dosya yoksa sahte (mock) modele düşülür.
    model_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("MODEL_PATH", str(PROJECT_ROOT / "models" / "artifacts" / "lgbm_bureau20_platt.joblib"))
        )
    )
    # Kalibre eşikleri içeren model kartı. Eşikler yalnızca kartın model_sha256'sı yüklenen model
    # dosyasıyla eşleşirse kullanılır (bkz. model_service._load_thresholds).
    model_card_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("MODEL_CARD_PATH", str(PROJECT_ROOT / "models" / "artifacts" / "model_card.json"))
        )
    )
    # Model ölçütleri dosyası (Tunahan'ın eğitim betiği üretir; GET /models/metrics)
    metrics_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("METRICS_PATH", str(PROJECT_ROOT / "reports" / "bureau_metrics.json"))
        )
    )
    # Test kümesi sonuçları (Tunahan'ın final_test.py çıktısı, T9.1; GET /models/test-results). Aynı klasördeki
    # t04/t06/t07 tabloları da okunur.
    test_results_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("TEST_RESULTS_PATH", str(PROJECT_ROOT / "reports" / "test" / "test_results.json"))
        )
    )
    # Girdi uyarı aralıkları (Tunahan'ın T7.4 tablosu; imaja reports/ ile girer). Yoksa uyarılar kapalı.
    input_ranges_path: Path = field(
        default_factory=lambda: Path(
            os.getenv("INPUT_RANGES_PATH", str(PROJECT_ROOT / "reports" / "input_ranges.json"))
        )
    )
    low_threshold: float = field(default_factory=lambda: _env_float("RISK_LOW_THRESHOLD", PROVISIONAL_LOW_THRESHOLD))
    high_threshold: float = field(default_factory=lambda: _env_float("RISK_HIGH_THRESHOLD", PROVISIONAL_HIGH_THRESHOLD))
    allow_mock_model: bool = field(default_factory=lambda: os.getenv("ALLOW_MOCK_MODEL", "1") == "1")


def get_settings() -> Settings:
    return Settings()
