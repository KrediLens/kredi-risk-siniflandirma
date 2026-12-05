# KrediLens — yedekleme betiklerinin ortak parçaları (doğrudan çalıştırılmaz; source edilir).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

die() { echo "HATA: $*" >&2; exit 1; }

command -v docker >/dev/null 2>&1 || die "docker bulunamadı."
docker compose version >/dev/null 2>&1 || die "docker compose bulunamadı."

# Veritabanı konteynerinde komut çalıştırır; kullanıcı ve veritabanı adı konteynerin kendi ortamından okunur.
db_sh() { docker compose exec -T db sh -c "$1"; }

require_db() {
  [ -n "$(docker compose ps -q --status running db 2>/dev/null)" ] \
    || die "db servisi çalışmıyor. Önce: docker compose up -d db"
  db_sh 'pg_isready -q -U "$POSTGRES_USER" -d "$POSTGRES_DB"' || die "veritabanı bağlantı kabul etmiyor."
}

# "başvuru=<n> tahmin=<n>"; tablolar yoksa "tablo yok".
row_counts() {
  db_sh 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -At -c "
    select case when to_regclass('"'"'applications'"'"') is null then '"'"'tablo yok'"'"'
      else (select '"'"'başvuru='"'"' || count(*) from applications) || '"'"' tahmin='"'"' || (select count(*) from predictions) end"'
}
