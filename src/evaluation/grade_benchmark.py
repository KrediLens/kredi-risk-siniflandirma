"""KrediLens — kurum notunun (A–G) sıralı puan olarak ölçülmesi (T3.2'nin Dila'ya ayrılan kısmı).

Bağlam (CLAUDE.md Bölüm 4, T3.2): "Kurum notunun sıralı puan olarak ölçülmesi Dila'nın işidir."
Tunahan'ın notu (1 Aralık 2026): A–G notunu src/evaluation/metrics.py içindeki evaluate() ve
bootstrap_ci() ile ölçersek model ile not aynı ölçüt koduyla karşılaştırılmış olur; model ile not
arasındaki farkı paired_bootstrap_diff() ile aynı yeniden örneklemlerle almak gerekir.

Yöntem:
  - Kurum notu (grade) bir olasılık değildir; yalnızca sıralı bir risk göstergesidir. metrics.py'nin
    kuralı "yüksek skor = yüksek batık riski" olduğundan A→1 (en düşük risk) ... G→7 (en yüksek risk)
    biçiminde artan bir sıra puanına çevrilir. Bu puan yalnızca SIRALAMA gerektiren ölçütlerde
    (ROC-AUC, KS) anlamlıdır.
  - evaluate()'in tam çıktısı Tunahan'ın notundaki gibi hesaplanır, ancak brier/log_loss/ece notun bir
    olasılık OLMAMASI nedeniyle yorumlanamaz (Hafta 5 raporunun "Kurum alt notu" satırında bu sütunlar
    "—"dir); rapora bu alanlar "not_applicable" olarak ayrıca işaretlenir, sessizce silinmez.
  - Model skoruyla karşılaştırma yalnızca ortak `id` üzerinde hizalanmış kayıtlarda yapılır; grade
    benchmark dosyası ve model kümesi aynı kayıtları farklı sırada tutabilir.
  - Test kümesi (2015) bu betikten asla okunmaz: `--split` yalnızca train/valid kabul eder.

Kullanım:
    python -m src.evaluation.grade_benchmark --split valid
    python -m src.evaluation.grade_benchmark --split valid --model models/artifacts/lgbm_unweighted.joblib
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.data.leakage import BENCHMARK_COL, DATE_COL, ID_COL
from src.data.prepare_data import SPLITS
from src.evaluation.metrics import bootstrap_ci, evaluate, ks_statistic, paired_bootstrap_diff, roc_auc
from src.models.preprocessing import PROJECT_ROOT, load_split

REPORTS = PROJECT_ROOT / "reports"
BENCHMARK_PATH = PROJECT_ROOT / "data" / "benchmark" / "grade_benchmark.parquet"

GRADE_ORDER = ["A", "B", "C", "D", "E", "F", "G"]
GRADE_RANK = {g: i + 1 for i, g in enumerate(GRADE_ORDER)}   # A=1 (en düşük risk) ... G=7 (en yüksek)

# evaluate()'in ürettiği, yalnızca kalibre bir OLASILIK için anlamlı olan ölçütler (notta değil).
PROBABILITY_ONLY_METRICS = ["brier", "log_loss", "ece"]
CI_METRICS = {"roc_auc": roc_auc, "ks": ks_statistic}   # baseline/gbm raporlarıyla aynı CI kümesi


def git_commit() -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=PROJECT_ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Not → sıra puanı
# ---------------------------------------------------------------------------
def encode_grade(grade) -> np.ndarray:
    """A–G notunu artan risk sırasına göre 1..7 sayısal puana çevirir.

    Yalnızca sıralamaya dayanan ölçütlerde (ROC-AUC, KS) kullanılmalıdır; bir olasılık değildir.
    """
    s = pd.Series(grade).astype(str).str.strip().str.upper()
    unknown = sorted(set(s) - set(GRADE_RANK))
    if unknown:
        raise ValueError(f"Beklenmeyen not değer(ler)i: {unknown}. Yalnızca A–G kabul edilir.")
    return s.map(GRADE_RANK).to_numpy(dtype=float)


# ---------------------------------------------------------------------------
# Kurum notunun tek başına ölçütleri
# ---------------------------------------------------------------------------
def evaluate_institution_grade(y, grade, n_boot: int = 1000, random_state: int = 42) -> dict:
    """evaluate() + bootstrap_ci() ile kurum notunun ayırt etme gücü (Tunahan'ın notu).

    evaluate()'e verilmeden önce 1..7 sıra puanı [0, 1]'e ölçeklenir: brier_score_loss (scikit-learn
    1.4+) 1'in üstündeki değerlerde hata verir. Bu, tekdüze bir dönüşüm olduğundan ROC-AUC ve KS'yi
    DEĞİŞTİRMEZ; brier/log_loss/ece zaten not_applicable olarak işaretlenir, yalnızca çökmeyi önler.
    """
    rank = encode_grade(grade)
    score = (rank - 1) / (len(GRADE_ORDER) - 1)
    point = evaluate(y, score)
    ci = bootstrap_ci(y, score, CI_METRICS, n_boot=n_boot, random_state=random_state)
    return {
        "point": point,
        "not_applicable": {
            "metrics": PROBABILITY_ONLY_METRICS,
            "reason": "Kurum notu kalibre bir olasılık değildir; yalnızca sıralı bir göstergedir.",
        },
        "bootstrap_ci": ci,
    }


# ---------------------------------------------------------------------------
# Model ile kurum notu arasındaki fark (aynı yeniden örneklemlerle)
# ---------------------------------------------------------------------------
def compare_model_vs_grade(y, model_score, grade, n_boot: int = 1000, random_state: int = 42) -> dict:
    """paired_bootstrap_diff(model, kurum notu): diff > 0 → model notu geçiyor (H4 yönü)."""
    grade_score = encode_grade(grade)
    return paired_bootstrap_diff(y, model_score, grade_score, CI_METRICS,
                                 n_boot=n_boot, random_state=random_state)


# ---------------------------------------------------------------------------
# Veri yükleme (benchmark dosyası, zamana göre süzülmüş)
# ---------------------------------------------------------------------------
def load_grade_benchmark(split: str, root: Path | None = None) -> pd.DataFrame:
    """grade_benchmark.parquet'i okur, yalnızca istenen zaman dilimine süzer.

    `split` yalnızca 'train' ve 'valid' kabul eder; test kümesi (2015) bu yoldan asla okunmaz.
    """
    if split not in ("train", "valid"):
        raise ValueError(f"Yalnızca 'train' ya da 'valid' okunabilir, 'test' kilitlidir: {split!r}")
    path = (root or PROJECT_ROOT) / "data" / "benchmark" / "grade_benchmark.parquet"
    df = pd.read_parquet(path)
    lo, hi = SPLITS[split]
    year = pd.to_datetime(df[DATE_COL]).dt.year
    return df[year.between(lo, hi)].reset_index(drop=True)


# ---------------------------------------------------------------------------
# Ana akış
# ---------------------------------------------------------------------------
def main(split: str, model_path: str | None, n_boot: int) -> None:
    REPORTS.mkdir(parents=True, exist_ok=True)
    bench = load_grade_benchmark(split)

    report = {
        "task": "T3.2 kurum notu (A–G) sıralı puan ölçümü (Dila'nın kısmı)",
        "git_commit": git_commit(),
        "split": split,
        "n": int(len(bench)),
        "default_rate": float(bench["target"].mean()),
        "grade_distribution": bench[BENCHMARK_COL].value_counts().reindex(GRADE_ORDER).fillna(0)
                                                   .astype(int).to_dict(),
        "institution_grade": evaluate_institution_grade(bench["target"], bench[BENCHMARK_COL],
                                                         n_boot=n_boot),
        "warnings": [],
    }

    if model_path:
        model = joblib.load(model_path)
        X, y = load_split(split)
        merged = bench[[ID_COL, BENCHMARK_COL]].merge(
            X.assign(_y=y.to_numpy()), on=ID_COL, how="inner")
        missing = len(X) - len(merged)
        if missing:
            report["warnings"].append(
                f"{missing} kayıt için kurum notu bulunamadı (grade_benchmark ile eşleşmedi); "
                f"karşılaştırma yalnızca eşleşen {len(merged)} kayıtta yapıldı.")
        p = model.predict_proba(merged[list(X.columns)])[:, 1]
        report["model"] = {"path": str(model_path), "n_compared": int(len(merged))}
        report["model_vs_institution"] = compare_model_vs_grade(
            merged["_y"].to_numpy(), p, merged[BENCHMARK_COL], n_boot=n_boot)
    else:
        report["warnings"].append(
            "Model skoru verilmedi (--model). Yalnızca kurum notunun tek başına ölçütleri hesaplandı; "
            "model ile paired_bootstrap_diff karşılaştırması için --model models/artifacts/<...>.joblib "
            "ile yeniden çalıştırın (Tunahan'ın notu: ana aday lgbm_unweighted.joblib)."
        )

    out_path = REPORTS / "grade_benchmark_metrics.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Kurum notu — {split}: n={report['n']}, batık oranı {report['default_rate']:.4f}")
    gi = report["institution_grade"]["point"]
    print(f"  ROC-AUC {gi['roc_auc']:.4f}  Gini {gi['gini']:.4f}  KS {gi['ks']:.4f}")
    for k, v in report["institution_grade"]["bootstrap_ci"].items():
        print(f"  %95 aralık {k}: [{v['ci_low']:.4f}, {v['ci_high']:.4f}] (n_boot={v['n_boot']})")
    if "model_vs_institution" in report:
        for k, v in report["model_vs_institution"].items():
            print(f"  Model - kurum notu ({k}): {v['diff']:+.4f}  "
                  f"[{v['ci_low']:+.4f}, {v['ci_high']:+.4f}]  share_diff_le_0={v['share_diff_le_0']:.3f}")
    for w in report["warnings"]:
        print(f"  UYARI: {w}")
    print(f"Yazıldı: {out_path.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="KrediLens — kurum notu (A–G) ölçümü ve model karşılaştırması")
    ap.add_argument("--split", choices=["train", "valid"], default="valid")
    ap.add_argument("--model", default=None, help="Karşılaştırma için eğitilmiş model dosyası (.joblib)")
    ap.add_argument("--n-boot", type=int, default=1000)
    args = ap.parse_args()
    main(args.split, args.model, args.n_boot)
