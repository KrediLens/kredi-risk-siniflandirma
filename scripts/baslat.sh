#!/usr/bin/env bash
# KrediLens — uygulamayı tek komutla derleyip başlatır (veritabanı + API + web).
#
#   scripts/baslat.sh            # derle, arka planda başlat, hazır olunca adresleri yaz
#   scripts/baslat.sh --tohum    # ayrıca gösterim için yapay başvuruları ekle (zaten varsa eklemez)
#
# Durdurmak için: docker compose down      (veriler kalır; silmek için: docker compose down -v)
#
# `docker compose up --build -d --wait` ile aynı işi yapar; farkı:
# - Hangi klasörden çağrılırsa çağrılsın depo kökünde çalışır.
# - Depo yolunda Türkçe karakter (ü, ğ, ö, ş, ç, İ) varsa derlemenin
#   "additional privileges requested: pass --allow=fs.read=..." diyerek durmasını önler (aşağıdaki nota bakın).
# - .env yoksa .env.example'dan oluşturur.
set -euo pipefail

die() { echo "HATA: $*" >&2; exit 1; }

SEED=0
for arg in "$@"; do
  case "$arg" in
    -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --tohum) SEED=1 ;;
    *) die "bilinmeyen argüman: $arg (yardım: scripts/baslat.sh --help)" ;;
  esac
done

# Yolu bileşik Unicode yazımına (NFC) çevirir; çeviremezse olduğu gibi döndürür.
#
# Neden: macOS'ta klasör adındaki "ü" tek karakter (bileşik) ya da "u" + iki nokta işareti (ayrışık) olarak
# yazılmış olabilir; ikisi aynı klasörü açar. Kabuk klasöre ayrışık yazımla girdiyse Docker'ın derleme aracı
# çalışma klasörünü tanımaz ve dosya okuma izni isteyip durur. Klasöre bileşik yazımla girilince derleme çalışır.
nfc() {
  local out
  if out="$(printf '%s' "$1" | iconv -f UTF-8-MAC -t UTF-8 2>/dev/null)" && [ -n "$out" ]; then
    printf '%s' "$out"
  elif out="$(python3 -c 'import sys, unicodedata; sys.stdout.write(unicodedata.normalize("NFC", sys.argv[1]))' "$1" 2>/dev/null)" \
      && [ -n "$out" ]; then
    printf '%s' "$out"
  else
    printf '%s' "$1"
  fi
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Bileşik yazımla girilemiyorsa (yazımı ayırt eden dosya sistemleri) özgün yol kullanılır.
cd "$(nfc "$ROOT")" 2>/dev/null || cd "$ROOT"

command -v docker >/dev/null 2>&1 || die "docker bulunamadı. Docker Desktop ya da OrbStack kurulu olmalı."
docker compose version >/dev/null 2>&1 || die "docker compose bulunamadı."
docker info >/dev/null 2>&1 || die "Docker çalışmıyor. Docker Desktop ya da OrbStack'i açıp yeniden deneyin."

if [ ! -e .env ]; then
  cp .env.example .env
  echo ".env dosyası .env.example'dan oluşturuldu (portları ya da parolayı değiştirmek için düzenleyin)."
fi

echo "Derleniyor ve başlatılıyor; ilk seferde birkaç dakika sürebilir…"
if ! docker compose up --build -d --wait; then
  echo >&2
  echo "HATA: yığın başlatılamadı. Servislerin durumu:" >&2
  docker compose ps >&2 || true
  die "ayrıntı için: docker compose logs --tail=100"
fi

if [ "$SEED" -eq 1 ]; then
  docker compose exec -T api python -m backend.db.seed_demo
fi

# Adresler çalışan yığından okunur (.env'deki WEB_PORT / API_PORT değişmiş olabilir).
WEB="$(docker compose port web 3000 2>/dev/null || true)"
API="$(docker compose port api 8000 2>/dev/null || true)"
echo
echo "KrediLens hazır."
echo "  Web uygulaması : http://${WEB:-localhost:3000}"
echo "  API belgeleri  : http://${API:-localhost:8000}/docs"

# Yüklü model sahteyse açıkça söylenir (model dosyası models/artifacts/ altında yoksa API sahte modelle açılır).
HEALTH="$(docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).read().decode())" 2>/dev/null || true)"
case "$HEALTH" in
  *'"is_mock_model":true'*)
    echo "  UYARI: model dosyası bulunamadı; API SAHTE modelle çalışıyor, tahminler gerçek değildir." ;;
esac
echo "Durdurmak için: docker compose down"
