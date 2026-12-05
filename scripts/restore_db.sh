#!/usr/bin/env bash
# KrediLens — veritabanını bir yedekten geri yükler (Compose yığınındaki PostgreSQL).
#
#   scripts/restore_db.sh backups/kredilens_20261205_120000.dump
#   scripts/restore_db.sh --yes <dosya>     # onay sorusunu atla (betiklerden çağırmak için)
#
# DİKKAT: veritabanındaki MEVCUT başvuru ve tahminler silinir, yerine yedektekiler gelir.
# - Geri yükleme tek işlemdir: hata olursa hiçbir şey değişmez, mevcut veri kalır.
# - Yükleme sırasında API durdurulur (araya yazma olmasın) ve betik başladığında çalışıyorsa yeniden başlatılır.
# - Boş bir veritabanına (ör. yeni bir birim) da yüklenebilir.
source "$(dirname "${BASH_SOURCE[0]}")/_db_common.sh"

YES=0; FILE=""
for arg in "$@"; do
  case "$arg" in
    -h|--help) sed -n '2,11p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --yes) YES=1 ;;
    -*) die "bilinmeyen seçenek: $arg" ;;
    *) [ -z "$FILE" ] || die "yalnızca bir yedek dosyası verilebilir."; FILE="$arg" ;;
  esac
done
[ -n "$FILE" ] || die "kullanım: scripts/restore_db.sh [--yes] <yedek dosyası>"
[ -f "$FILE" ] || die "dosya bulunamadı: $FILE"
[ -s "$FILE" ] || die "dosya boş: $FILE"
require_db
db_sh 'pg_restore --list >/dev/null' < "$FILE" || die "dosya geçerli bir yedek değil: $FILE"

echo "Yedek dosyası : $FILE"
echo "Şu anki içerik: $(row_counts)"
if [ "$YES" -ne 1 ]; then
  [ -t 0 ] || die "onay gerekli; etkileşimsiz kullanımda --yes verin."
  printf 'Mevcut veriler silinip yedek yüklenecek. Devam etmek için "evet" yazın: '
  read -r answer
  [ "$answer" = "evet" ] || die "vazgeçildi; hiçbir şey değişmedi."
fi

API_WAS_RUNNING=0
if [ -n "$(docker compose ps -q --status running api 2>/dev/null)" ]; then
  API_WAS_RUNNING=1
  docker compose stop api >/dev/null
fi
restart_api() { [ "$API_WAS_RUNNING" -eq 1 ] && docker compose start api >/dev/null || true; }
trap restart_api EXIT

db_sh 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction --exit-on-error' \
  < "$FILE" || die "geri yükleme başarısız oldu; veritabanı değişmedi."

echo "Geri yüklendi. Yeni içerik: $(row_counts)"
[ "$API_WAS_RUNNING" -eq 1 ] && echo "API yeniden başlatılıyor…" || echo "API çalışmıyordu; başlatılmadı."
