#!/usr/bin/env bash
# KrediLens — veritabanı yedeği alır (Compose yığınındaki PostgreSQL).
#
#   scripts/backup_db.sh                 # backups/kredilens_<UTC zamanı>.dump
#   scripts/backup_db.sh yol/dosya.dump  # belirtilen dosyaya
#
# Yedek pg_dump "custom" biçimindedir; scripts/restore_db.sh ile geri yüklenir.
# Yedek dosyası başvuru kayıtlarını içerir: backups/ klasörü git'e girmez, dosyayı paylaşırken dikkat edin.
# Uygulama çalışırken alınabilir; pg_dump tutarlı bir anlık görüntü üretir.
source "$(dirname "${BASH_SOURCE[0]}")/_db_common.sh"

case "${1:-}" in -h|--help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; esac
[ $# -le 1 ] || die "en çok bir argüman (çıktı dosyası) verilebilir."

OUT="${1:-backups/kredilens_$(date -u +%Y%m%d_%H%M%S).dump}"
[ ! -e "$OUT" ] || die "dosya zaten var, üzerine yazılmaz: $OUT"
mkdir -p "$(dirname "$OUT")"
require_db

TMP="$OUT.kismi"
trap 'rm -f "$TMP"' EXIT
db_sh 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner' > "$TMP" \
  || die "pg_dump başarısız oldu; yedek alınmadı."
[ -s "$TMP" ] || die "yedek boş çıktı; alınmadı."
# Dosya okunabilir bir yedek mi? (içindekiler listesi çıkarılabiliyorsa evet)
db_sh 'pg_restore --list >/dev/null' < "$TMP" || die "alınan dosya doğrulanamadı; yedek geçersiz."
mv "$TMP" "$OUT"
trap - EXIT

echo "Yedek alındı: $OUT ($(wc -c < "$OUT" | tr -d ' ') bayt)"
echo "İçerik (yedek anında): $(row_counts)"
