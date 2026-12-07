"""KrediLens — T5.3 parasal değerlendirme sütunlarının ham veriden çıkarılması (yalnızca eğitim ve doğrulama).

Net kâr hesabı (src/evaluation/profit.py) faiz geliri ve batık kaybı için kredi sonrası tutarlara ihtiyaç duyar.
Bu sütunlar MODEL GİRDİSİ DEĞİLDİR (CLAUDE.md Bölüm 2): yalnızca data/benchmark/ altındaki ayrı dosyalara
yazılır, model kümelerine eklenmez; tahminler alındıktan sonra yalnızca `id` üzerinden birleştirilir.

prepare_data.py'ye dokunulmaz (o betik kilitli test dosyasını da yeniden yazar). candidates.py ile aynı kalıp:
yalnızca data/processed altındaki eğitim ve doğrulama kümelerinin kimlikleri tutulur; kilitli klasör okunmaz ve
yazılmaz. 2015 için çıkarma yalnızca test açılışında (T8.1) yapılır.

Çıktılar:
    data/benchmark/monetary_train.parquet   (id + MONETARY_COLS)
    data/benchmark/monetary_valid.parquet
    reports/profit/monetary_extract_summary.json

Kullanım:
    python -m src.data.eval_columns [--raw data/raw/accepted_2007_to_2018Q4.csv]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.data.leakage import FEATURE_COLS, ID_COL
from src.models.preprocessing import PROJECT_ROOT, SPLIT_PATHS

DEFAULT_RAW = PROJECT_ROOT / "data" / "raw" / "accepted_2007_to_2018Q4.csv"
BENCHMARK_DIR = PROJECT_ROOT / "data" / "benchmark"
OUT_REPORT = PROJECT_ROOT / "reports" / "profit"
CHUNK = 200_000

# Yalnızca parasal değerlendirme için (kredi sonrası ya da kurum kararı; hiçbiri model girdisi olamaz)
MONETARY_COLS = [
    "funded_amnt",              # fonlanan anapara (net kâr paydası ve kayıp tabanı)
    "int_rate",                 # sözleşme faizi (%; yalnızca bilgi / karşılaştırma)
    "total_pymnt",              # toplam geri ödeme (batık kredilerde tahsilatlar dahil)
    "recoveries",               # batık sonrası tahsilat
    "collection_recovery_fee",  # tahsilat masrafı (kayıptan düşülmez, kayba eklenir)
    "total_rec_prncp",          # geri alınan anapara (denetim için)
]
SPLITS = ("train", "valid")


def check_not_model_inputs(cols=MONETARY_COLS) -> None:
    """Parasal sütunlardan hiçbiri model beyaz listesinde olmamalı."""
    clash = [c for c in cols if c in FEATURE_COLS]
    if clash:
        raise ValueError(f"Parasal sütun model beyaz listesinde: {clash}")


def split_path(name: str, root: Path | None = None) -> Path:
    """Yalnızca eğitim/doğrulama yolları; kilitli klasör reddedilir."""
    if name not in SPLITS:
        raise ValueError(f"Yalnızca {SPLITS} kümelerinin kimlikleri okunabilir: {name!r}")
    path = (root or PROJECT_ROOT) / SPLIT_PATHS[name]
    if "locked" in path.parts:
        raise PermissionError(f"Kilitli veri okunamaz: {path}")
    return path


def extract(raw: Path, ids: dict[str, set[str]]) -> dict[str, pd.DataFrame]:
    keep = {k: [] for k in ids}
    reader = pd.read_csv(raw, usecols=[ID_COL, *MONETARY_COLS], dtype={ID_COL: str},
                         chunksize=CHUNK, low_memory=False)
    for chunk in reader:
        for name, s in ids.items():
            part = chunk[chunk[ID_COL].isin(s)]
            if len(part):
                keep[name].append(part)
    return {k: pd.concat(v, ignore_index=True) for k, v in keep.items()}


def main(raw: Path) -> None:
    check_not_model_inputs()
    BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.mkdir(parents=True, exist_ok=True)

    ids = {name: set(pd.read_parquet(split_path(name), columns=[ID_COL])[ID_COL].astype(str))
           for name in SPLITS}
    parts = extract(raw, ids)

    summary = {"raw": raw.name, "monetary_cols": MONETARY_COLS,
               "note": "Model girdisi değildir; yalnızca net kâr değerlendirmesi (T5.3) için."}
    for name, df in parts.items():
        dup = int(df[ID_COL].duplicated().sum())
        if dup:
            raise ValueError(f"{name}: {dup} yinelenen id")
        missing_ids = len(ids[name] - set(df[ID_COL]))
        if missing_ids:
            raise ValueError(f"{name}: {missing_ids} id ham veride bulunamadı")
        out = BENCHMARK_DIR / f"monetary_{name}.parquet"
        df.to_parquet(out, index=False)
        summary[f"n_{name}"] = len(df)
        summary[f"missing_rate_{name}"] = {c: round(float(df[c].isna().mean()), 6) for c in MONETARY_COLS}
        summary[f"file_{name}"] = str(out.relative_to(PROJECT_ROOT)).replace("\\", "/")
    summary["test_set_opened"] = False
    (OUT_REPORT / "monetary_extract_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print({k: v for k, v in summary.items() if k.startswith("n_")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T5.3 parasal değerlendirme sütunları")
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    main(ap.parse_args().raw)
