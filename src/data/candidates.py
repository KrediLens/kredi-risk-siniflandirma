"""KrediLens — T5.2 aday değişkenlerin ham veriden çıkarılması (yalnızca eğitim ve doğrulama).

prepare_data.py'yi yeniden çalıştırmadan (o betik kilitli test dosyasını da yazar) aday sütunları ayrı dosyalara
çıkarır. Yalnızca data/processed altındaki eğitim ve doğrulama kümelerinin kimlikleri (id) tutulur; başka hiçbir
satır saklanmaz. Kilitli klasör okunmaz ve yazılmaz.

Çıktılar:
    data/interim/candidates_train.parquet   (id + CANDIDATE_COLS)
    data/interim/candidates_valid.parquet
    reports/features/candidate_extract_summary.json

Kullanım:
    python -m src.data.candidates [--raw data/raw/accepted_2007_to_2018Q4.csv]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.data.leakage import CANDIDATE_COLS, ID_COL, is_leaky
from src.models.preprocessing import PROJECT_ROOT, SPLIT_PATHS

DEFAULT_RAW = PROJECT_ROOT / "data" / "raw" / "accepted_2007_to_2018Q4.csv"
INTERIM = PROJECT_ROOT / "data" / "interim"
OUT_REPORT = PROJECT_ROOT / "reports" / "features"
CHUNK = 200_000


def extract(raw: Path, ids: dict[str, set[str]]) -> dict[str, pd.DataFrame]:
    leaky = [c for c in CANDIDATE_COLS if is_leaky(c)]
    if leaky:
        raise ValueError(f"Aday listesinde yasaklı sütun: {leaky}")
    keep = {k: [] for k in ids}
    reader = pd.read_csv(raw, usecols=[ID_COL, *CANDIDATE_COLS], dtype={ID_COL: str},
                         chunksize=CHUNK, low_memory=False)
    for chunk in reader:
        for name, s in ids.items():
            part = chunk[chunk[ID_COL].isin(s)]
            if len(part):
                keep[name].append(part)
    return {k: pd.concat(v, ignore_index=True) for k, v in keep.items()}


def main(raw: Path) -> None:
    INTERIM.mkdir(parents=True, exist_ok=True)
    OUT_REPORT.mkdir(parents=True, exist_ok=True)
    ids = {}
    for name in ("train", "valid"):                 # yalnızca bu iki küme; SPLIT_PATHS kilitli yolu içermez
        df = pd.read_parquet(PROJECT_ROOT / SPLIT_PATHS[name], columns=[ID_COL])
        ids[name] = set(df[ID_COL].astype(str))

    parts = extract(raw, ids)
    summary = {"raw": str(raw.name), "candidate_cols": list(CANDIDATE_COLS)}
    for name, df in parts.items():
        dup = int(df[ID_COL].duplicated().sum())
        if dup:
            raise ValueError(f"{name}: {dup} yinelenen id")
        missing_ids = len(ids[name] - set(df[ID_COL]))
        if missing_ids:
            raise ValueError(f"{name}: {missing_ids} id ham veride bulunamadı")
        df.to_parquet(INTERIM / f"candidates_{name}.parquet", index=False)
        summary[f"n_{name}"] = len(df)
        summary[f"missing_rate_{name}"] = {c: round(float(df[c].isna().mean()), 4) for c in CANDIDATE_COLS}
    summary["test_set_opened"] = False
    (OUT_REPORT / "candidate_extract_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print({k: v for k, v in summary.items() if k.startswith("n_")})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens T5.2 aday değişken çıkarma")
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    main(ap.parse_args().raw)
