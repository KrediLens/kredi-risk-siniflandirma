#!/usr/bin/env bash
# KrediLens — eğitim, kalibrasyon ve sınamaları tek komutla çalıştırır.
#
#   ./run_pipeline.sh            # hepsi: eğitim adımları, ardından sınamalar
#   ./run_pipeline.sh train      # yalnızca eğitim adımları
#   ./run_pipeline.sh test       # yalnızca sınamalar (veri gerekmez)
#   ./run_pipeline.sh plan       # hiçbir şey çalıştırmadan adımları ve ön koşulları yazar
#
# Ayarlar ortam değişkeniyle verilir:
#   PYTHON        kullanılacak yorumlayıcı            (varsayılan: .venv/bin/python, yoksa python3)
#   RAW           ham Kaggle dosyası                  (varsayılan: data/raw/accepted_2007_to_2018Q4.csv)
#   TUNE          1: Optuna araması ve ayarlı eğitim  (varsayılan: 1)
#   TRIALS        model başına Optuna deneme sayısı   (varsayılan: 10)
#   EXT_FEATURES  1: ek büro değişkenleri adımları    (varsayılan: 1)
#   N_BOOT        yeniden örnekleme sayısı            (varsayılan: 1000)
#   N_JOBS        çekirdek sayısı                     (varsayılan: 4)
#
# Betik yalnızca depodaki eğitim betiklerini sırayla çağırır; kendisi veri satırı okumaz (yalnızca işlenmiş
# dosyaların sütun adlarına bakar). Kilitli test kümesini (data/locked/) okuyan hiçbir adım yoktur.
# İlk hatada durur.
#
# DİKKAT: eğitim adımları reports/ altındaki ölçüt dosyalarını, tabloları ve şekilleri YENİDEN ÜRETİR.
# Bu dosyalar depoda izlenir; çalıştırmadan sonra `git status reports/` ile neyin değiştiğine bakın.
# Her adımın çıktısı logs/pipeline_<zaman>/ altına yazılır (logs/ git'e girmez).

set -euo pipefail
cd "$(dirname "$0")"

MODE="${1:-all}"
case "$MODE" in all|train|test|plan) ;; *)
  echo "Kullanım: $0 [all|train|test|plan]" >&2; exit 64 ;;
esac

if [ -z "${PYTHON:-}" ]; then
  if [ -x .venv/bin/python ]; then PYTHON=.venv/bin/python; else PYTHON=python3; fi
fi
RAW="${RAW:-data/raw/accepted_2007_to_2018Q4.csv}"
TUNE="${TUNE:-1}"
TRIALS="${TRIALS:-10}"
EXT_FEATURES="${EXT_FEATURES:-1}"
N_BOOT="${N_BOOT:-1000}"
N_JOBS="${N_JOBS:-4}"

TRAIN_FILE=data/processed/train_2007_2013.parquet
VALID_FILE=data/processed/valid_2014.parquet
CAND_TRAIN=data/interim/candidates_train.parquet
CAND_VALID=data/interim/candidates_valid.parquet

# ---------------------------------------------------------------------------------------------------
# Adım listesi: "ad|komut". Koşullar burada çözülür; plan kipi de aynı listeyi yazar.
# ---------------------------------------------------------------------------------------------------
STEPS=()
add() { STEPS+=("$1|$2"); }

NEED_PREP=0
NEED_CANDIDATES=0
if [ "$MODE" != "test" ]; then
  if [ ! -f "$TRAIN_FILE" ] || [ ! -f "$VALID_FILE" ]; then
    NEED_PREP=1
    add "veri_hazirlama" "$PYTHON -m src.data.prepare_data --raw $RAW --out data"
  fi
  add "temel_cizgi" "$PYTHON -m src.models.train_baseline --n-boot $N_BOOT"
  add "gbm" "$PYTHON -m src.models.train_gbm --n-boot $N_BOOT --n-jobs $N_JOBS"
  if [ "$TUNE" = "1" ]; then
    add "optuna_arama" "$PYTHON -m src.models.tune --model both --n-trials $TRIALS --n-jobs $N_JOBS"
    add "ayarli_egitim" "$PYTHON -m src.models.train_tuned --n-boot $N_BOOT --n-jobs $N_JOBS"
  fi
  if [ "$EXT_FEATURES" = "1" ]; then
    if [ ! -f "$CAND_TRAIN" ] || [ ! -f "$CAND_VALID" ]; then
      NEED_CANDIDATES=1
      add "aday_degiskenler" "$PYTHON -m src.data.candidates --raw $RAW"
    fi
    add "degisken_secimi" "$PYTHON -m src.models.feature_selection --n-boot $N_BOOT --n-jobs $N_JOBS"
    add "buro_modeli" "$PYTHON -m src.models.train_bureau --n-boot $N_BOOT --n-jobs $N_JOBS"
    CALIB_MODEL=lgbm_bureau20
  else
    CALIB_MODEL=lgbm_unweighted
  fi
  add "kalibrasyon" "$PYTHON -m src.models.calibrate --model $CALIB_MODEL --n-boot $N_BOOT"
fi
if [ "$MODE" != "train" ]; then
  add "model_sinamalari" "$PYTHON -m pytest tests -q"
  add "arka_uc_sinamalari" "$PYTHON -m pytest backend/tests -q"
fi

# ---------------------------------------------------------------------------------------------------
# Ön koşullar
# ---------------------------------------------------------------------------------------------------
PROBLEMS=()
if ! command -v "$PYTHON" >/dev/null 2>&1; then
  PROBLEMS+=("Python bulunamadı: $PYTHON (PYTHON değişkeniyle verin ya da .venv oluşturun)")
elif ! "$PYTHON" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'; then
  PROBLEMS+=("Python 3.10 ya da üstü gerekir; bulunan: $("$PYTHON" -c 'import platform; print(platform.python_version())')")
fi
if [ "$NEED_PREP" = "1" ] || [ "$NEED_CANDIDATES" = "1" ]; then
  if [ ! -f "$RAW" ]; then
    PROBLEMS+=("Ham veri yok: $RAW (Kaggle dosyasını buraya koyun ya da RAW değişkeniyle yolunu verin)")
  fi
fi

# Eski işlenmiş veri: büro sütunları eklenmeden önce hazırlanmış dosyalar varsa veri hazırlama atlanır ve
# büro modeli adımı saatler sonra hata verir. Yalnızca dosyanın sütun adları okunur; satır okunmaz.
if [ "$MODE" != "test" ] && [ "$EXT_FEATURES" = "1" ] && [ "$NEED_PREP" = "0" ] && command -v "$PYTHON" >/dev/null 2>&1; then
  set +e
  MISSING_COLS=$("$PYTHON" - "$TRAIN_FILE" "$VALID_FILE" <<'PY' 2>/dev/null
import sys
import pyarrow.parquet as pq
from src.data.leakage import BUREAU_FEATURE_COLS
missing = sorted({c for path in sys.argv[1:] for c in BUREAU_FEATURE_COLS if c not in pq.read_schema(path).names})
print(", ".join(missing))
PY
  )
  SCHEMA_STATUS=$?
  set -e
  if [ "$SCHEMA_STATUS" -ne 0 ]; then
    echo "  Uyarı: işlenmiş verinin sütunları denetlenemedi (pyarrow kurulu mu?); devam ediliyor." >&2
  elif [ -n "$MISSING_COLS" ]; then
    PROBLEMS+=("data/processed/ eski: büro sütunları yok ($MISSING_COLS). Eski dosyaları kendiniz kaldırıp ham veriyle yeniden çalıştırın ya da EXT_FEATURES=0 verin. Betik veri silmez.")
  fi
fi

echo "KrediLens tek komut akışı — kip: $MODE"
echo "  Python: $PYTHON   TUNE=$TUNE TRIALS=$TRIALS EXT_FEATURES=$EXT_FEATURES N_BOOT=$N_BOOT N_JOBS=$N_JOBS"
echo "  Adımlar:"
i=0
for step in "${STEPS[@]}"; do
  i=$((i + 1))
  printf "    %02d %-20s %s\n" "$i" "${step%%|*}" "${step#*|}"
done
if [ "${#PROBLEMS[@]}" -gt 0 ]; then
  echo "  Eksik ön koşullar:" >&2
  for p in "${PROBLEMS[@]}"; do echo "    - $p" >&2; done
fi
if [ "$MODE" = "plan" ]; then
  [ "${#PROBLEMS[@]}" -eq 0 ] && echo "  Ön koşullar tamam."
  exit 0
fi
[ "${#PROBLEMS[@]}" -eq 0 ] || exit 2

# ---------------------------------------------------------------------------------------------------
# Çalıştırma
# ---------------------------------------------------------------------------------------------------
LOG_DIR="logs/pipeline_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$LOG_DIR"
SUMMARY="$LOG_DIR/ozet.txt"
{
  echo "KrediLens tek komut akışı"
  echo "başlangıç : $(date '+%Y-%m-%d %H:%M:%S')"
  echo "kip       : $MODE"
  echo "commit    : $(git rev-parse HEAD 2>/dev/null || echo bilinmiyor)$(git diff --quiet 2>/dev/null || echo ' (+işlenmemiş değişiklik)')"
  echo "python    : $("$PYTHON" -c 'import platform; print(platform.python_version())')"
  echo "ayarlar   : TUNE=$TUNE TRIALS=$TRIALS EXT_FEATURES=$EXT_FEATURES N_BOOT=$N_BOOT N_JOBS=$N_JOBS"
  echo
} > "$SUMMARY"

TOTAL_START=$(date +%s)
i=0
for step in "${STEPS[@]}"; do
  i=$((i + 1))
  name="${step%%|*}"
  cmd="${step#*|}"
  log="$LOG_DIR/$(printf '%02d' "$i")_${name}.log"
  echo
  echo "=== [$i/${#STEPS[@]}] $name"
  echo "    $cmd"
  start=$(date +%s)
  set +e
  # shellcheck disable=SC2086  # komut bilerek sözcüklere ayrılır
  $cmd 2>&1 | tee "$log"
  status=${PIPESTATUS[0]}
  set -e
  elapsed=$(( $(date +%s) - start ))
  if [ "$status" -ne 0 ]; then
    printf "%02d %-20s HATA (çıkış kodu %d, %d sn)\n" "$i" "$name" "$status" "$elapsed" >> "$SUMMARY"
    echo
    echo "HATA: '$name' adımı $status koduyla bitti. Günlük: $log" >&2
    echo "Özet: $SUMMARY" >&2
    exit "$status"
  fi
  printf "%02d %-20s tamam (%d sn)\n" "$i" "$name" "$elapsed" >> "$SUMMARY"
done

{
  echo
  echo "toplam    : $(( $(date +%s) - TOTAL_START )) sn"
  echo "bitiş     : $(date '+%Y-%m-%d %H:%M:%S')"
} >> "$SUMMARY"

echo
echo "Bütün adımlar tamamlandı."
cat "$SUMMARY"
echo "Günlükler: $LOG_DIR/"
if [ "$MODE" != "test" ]; then
  echo "reports/ altında değişen dosyalar (git status):"
  git status --short reports/ 2>/dev/null | sed 's/^/  /' || true
fi
