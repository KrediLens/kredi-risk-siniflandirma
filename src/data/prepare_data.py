"""KrediLens — İP 2 veri hazırlama: süzme + sızıntı ayıklama + zamana göre bölme.

Kullanım:
    python -m src.data.prepare_data --raw data/raw/accepted_2007_to_2018Q4.csv.gz --out data

Çıktılar:
    data/processed/train_2007_2013.parquet
    data/processed/valid_2014.parquet
    data/locked/test_2015.parquet        (dönem sonuna kadar açılmaz)
    data/benchmark/grade_benchmark.parquet  (id, issue_d, grade, target — yalnızca H4)
    data/prep_summary.json               (her adımın kayıt sayısı)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.data.leakage import (
    BENCHMARK_COL, DATE_COL, FEATURE_COLS, ID_COL, READ_COLS, TARGET_COL, TERM_COL,
    assert_no_leakage,
)

FINAL_STATUSES = {"Fully Paid": 0, "Charged Off": 1}
YEAR_MIN, YEAR_MAX = 2007, 2015
SPLITS = {"train": (2007, 2013), "valid": (2014, 2014), "test": (2015, 2015)}
CHUNK = 200_000


def load_and_filter(raw_path: Path) -> tuple[pd.DataFrame, dict]:
    """Ham dosyayı yalnızca beyaz listedeki sütunlarla, parça parça okur ve kapsamı süzer."""
    counts = {"raw": 0, "term_36": 0, "year_2007_2015": 0, "final_status": 0,
              "dropped_not_final_2015": 0}
    kept = []
    reader = pd.read_csv(raw_path, usecols=READ_COLS, dtype={ID_COL: str},
                         chunksize=CHUNK, low_memory=False)
    for chunk in reader:
        counts["raw"] += len(chunk)
        chunk = chunk.dropna(subset=[DATE_COL, TERM_COL])   # dosya sonundaki özet satırları

        chunk = chunk[chunk[TERM_COL].str.strip() == "36 months"]
        counts["term_36"] += len(chunk)

        chunk = chunk.assign(**{DATE_COL: pd.to_datetime(chunk[DATE_COL], format="%b-%Y",
                                                         errors="coerce")})
        chunk = chunk[chunk[DATE_COL].dt.year.between(YEAR_MIN, YEAR_MAX)]
        counts["year_2007_2015"] += len(chunk)

        # Kesin eşleşme: "Does not meet the credit policy. Status:..." kayıtları da düşer
        final = chunk[TARGET_COL].isin(FINAL_STATUSES)
        counts["dropped_not_final_2015"] += int(((~final) & (chunk[DATE_COL].dt.year == 2015)).sum())
        chunk = chunk[final]
        counts["final_status"] += len(chunk)
        kept.append(chunk)

    df = pd.concat(kept, ignore_index=True)
    df["target"] = df[TARGET_COL].map(FINAL_STATUSES).astype("int8")
    return df, counts


def split_by_time(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    year = df[DATE_COL].dt.year
    return {name: df[year.between(lo, hi)].reset_index(drop=True)
            for name, (lo, hi) in SPLITS.items()}


def to_model_frame(part: pd.DataFrame) -> pd.DataFrame:
    """Model kümesi: beyaz liste özellikleri + hedef. issue_d yalnızca hesap yaşı için tutulur,
    İP 3'teki ön işleme hattı bunu credit_age_months'a çevirip düşürür."""
    out = part[[ID_COL, DATE_COL, *FEATURE_COLS, "target"]].copy()
    assert_no_leakage(c for c in out.columns if c not in {ID_COL, DATE_COL, "target"})
    return out


def main(raw: str, out: str) -> None:
    out_dir = Path(out)
    for sub in ("processed", "locked", "benchmark"):
        (out_dir / sub).mkdir(parents=True, exist_ok=True)

    df, counts = load_and_filter(Path(raw))

    # Kurum notu ayrı dosyaya — model kümelerinde bulunmaz
    df[[ID_COL, DATE_COL, BENCHMARK_COL, "target"]].to_parquet(
        out_dir / "benchmark" / "grade_benchmark.parquet", index=False)
    df = df.drop(columns=[BENCHMARK_COL, TARGET_COL, TERM_COL])

    parts = split_by_time(df)
    to_model_frame(parts["train"]).to_parquet(out_dir / "processed" / "train_2007_2013.parquet", index=False)
    to_model_frame(parts["valid"]).to_parquet(out_dir / "processed" / "valid_2014.parquet", index=False)
    to_model_frame(parts["test"]).to_parquet(out_dir / "locked" / "test_2015.parquet", index=False)

    counts.update({f"n_{k}": len(v) for k, v in parts.items()})
    counts["default_rate_overall"] = round(float(df["target"].mean()), 4)
    counts.update({f"default_rate_{k}": round(float(v["target"].mean()), 4)
                   for k, v in parts.items() if k != "test"})   # test oranı raporlanmaz
    (out_dir / "prep_summary.json").write_text(json.dumps(counts, indent=2, ensure_ascii=False))
    print(json.dumps(counts, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="KrediLens İP 2 veri hazırlama")
    p.add_argument("--raw", required=True, help="Kaggle accepted_2007_to_2018Q4.csv(.gz) yolu")
    p.add_argument("--out", default="data", help="Çıktı kök klasörü")
    a = p.parse_args()
    main(a.raw, a.out)
