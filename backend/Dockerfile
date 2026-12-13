# KrediLens API imajı.
# Derleme bağlamı DEPO KÖKÜDÜR: arka uç, model dosyasını açarken src/ altındaki ön işleme kodunu da
# içe aktarır.   docker build -f backend/Dockerfile .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# libgomp1: LightGBM ve XGBoost'un çalışma zamanı bağımlılığı (OpenMP).
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Bağımlılıklar ayrı katmanda: kod değişince yeniden kurulmaz.
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt

COPY backend/ backend/
COPY src/ src/
COPY reports/ reports/

# Model dosyası imaja girmez; models/artifacts çalışma anında birim olarak bağlanır.
# Dosya yoksa API sahte modelle açılır (ALLOW_MOCK_MODEL=1).
RUN useradd --create-home --uid 10001 app \
    && mkdir -p models/artifacts \
    && chown -R app:app /app
USER app

EXPOSE 8000
# Başlatma iki adımdır:
# 1) Veritabanı şeması tek süreçte hazırlanır (eksik tablolar ve sütunlar). Birden çok işçi boş bir veritabanında
#    aynı anda tablo oluşturmaya kalkınca çakışıp çöküyordu; şema önce burada kurulunca işçiler hazır bulur.
# 2) uvicorn başlar. İşçi sayısı WEB_CONCURRENCY ortam değişkeniyle verilir (uvicorn --workers olarak okur);
#    verilmezse tek süreç. Compose'da .env içindeki API_WORKERS ile ayarlanır.
CMD ["sh", "-c", "python -c 'from backend.app.config import get_settings; from backend.app.db import init_db, make_engine; init_db(make_engine(get_settings().database_url))' && exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
