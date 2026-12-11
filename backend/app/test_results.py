"""KrediLens arka uç — test kümesi sonuçları (GET /models/test-results).

Kaynak: Tunahan'ın son değerlendirme betiğinin (src/evaluation/final_test.py, T9.1) test kümesi 2015 açılışında
tek seferde yazdığı dosyalar:
  - reports/test/test_results.json: hipotezler (H2, H3, H4, H5, H8), kalibrasyon, raporlanan ölçütler,
    dondurulmuş eşikler, veri ve dondurma denetimleri;
  - aynı klasördeki tablolar: t04_grade_compare.csv (H4 eşli örneklem aralıkları), t06_risk_groups.csv
    (risk grupları), t07_quarters.csv (2015 çeyrekleri).
Arka uç bu sayıları DEĞİŞTİRMEDEN sunar; kendi hesabını yapmaz. Yalnızca alan adlarını düzenler (ör. aralıklar
her yerde ci_low / ci_high). Dosya değişirse yeniden başlatmadan yeni hâli okunur.

/models/metrics doğrulama sonuçlarını sunar ve test sonucu içeren dosyayı reddeder; test sonuçları yalnızca bu uç
noktadan gelir. Dosya test kipinde (mode = "test", test_set_opened = true) değilse sunulmaz (503): kuru çalıştırma
(doğrulama provası) çıktısı test sonucu gibi gösterilmez.
"""
from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from .metrics import MetricsStore, MetricsUnavailable

TABLE_H4 = "t04_grade_compare.csv"
TABLE_GROUPS = "t06_risk_groups.csv"
TABLE_QUARTERS = "t07_quarters.csv"
GROUP_ORDER = ("Düşük", "Orta", "Yüksek")
QUARTER_KEYS = ["quarter", "n", "default_rate", "mean_pred", "calibration_gap", "roc_auc", "roc_auc_ci_low",
                "roc_auc_ci_high", "ks", "ece", "h5_ratio_info", "score_psi"]


class TestResultsUnavailable(MetricsUnavailable):
    """Test sonuçları dosyası yok, okunamıyor ya da test kipinde değil."""

    __test__ = False  # pytest bu sınıfı test sınıfı sanmasın


def _num(v: str) -> Any:
    """CSV hücresi: boş -> None, tamsayı -> int, sayı -> float, değilse metin."""
    if v is None or v == "":
        return None
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        return v


def _read_csv(path: Path) -> list[dict[str, Any]] | None:
    if not path.is_file():
        return None
    try:
        with path.open(encoding="utf-8", newline="") as f:
            return [{k: _num(v) for k, v in row.items()} for row in csv.DictReader(f)]
    except (OSError, ValueError, csv.Error):
        return None


def _ci(pair) -> dict[str, Any]:
    """[alt, üst] listesini {ci_low, ci_high} yapar."""
    if isinstance(pair, (list, tuple)) and len(pair) == 2:
        return {"ci_low": pair[0], "ci_high": pair[1]}
    return {"ci_low": None, "ci_high": None}


class TestResultsStore(MetricsStore):
    __test__ = False

    def _load(self) -> dict:
        try:
            return super()._load()
        except TestResultsUnavailable:
            raise
        except MetricsUnavailable as e:
            raise TestResultsUnavailable(str(e).replace("Ölçüt dosyası", "Test sonuçları dosyası")) from e

    def _h4(self, h4: dict, rows: list[dict] | None) -> dict[str, Any]:
        delong = h4.get("delong") or {}
        by_metric = {r.get("metric"): r for r in rows or []}

        def diff(metric: str) -> dict[str, Any] | None:
            r = by_metric.get(metric)
            if r is None:
                return None
            return {"model": r.get("model"), "grade": r.get("grade"), "diff": r.get("diff"),
                    "ci_low": r.get("ci_low"), "ci_high": r.get("ci_high"),
                    "share_diff_le_0": r.get("share_diff_le_0"), "n_boot": r.get("n_boot")}

        return {
            "supported": h4.get("supported"),
            "reject_rate": h4.get("reject_rate"),
            "roc_auc_diff": diff("roc_auc"),
            "net_profit_diff_per_1000": diff("net_profit"),
            "ks_diff": diff("ks"),
            "delong": {"diff": delong.get("diff"), "ci_low": delong.get("ci_low"), "ci_high": delong.get("ci_high"),
                       "z": delong.get("z"), "p_one_sided": delong.get("p_one_sided_greater")} if delong else None,
            "decision": h4.get("decision"),
        }

    @staticmethod
    def _h8(h8: dict) -> dict[str, Any]:
        boot = h8.get("bootstrap") or {}

        def comp(key: str, point_key: str | None) -> dict[str, Any]:
            b = boot.get(key) or {}
            return {"diff": h8.get(point_key) if point_key else None, "ci_low": b.get("ci_low"),
                    "ci_high": b.get("ci_high"), "share_le_0": b.get("share_le_0"), "n_boot": b.get("n_boot")}

        return {
            "unit": "1.000 $ anapara başına net kâr farkı ($)",
            "lgd_basis": "assumed",
            "model_minus_accept_all": comp("model_minus_accept_all_assumed", "model_minus_accept_all_assumed_per_1000"),
            "model_minus_grade": comp("model_minus_grade_assumed", "model_minus_grade_assumed_per_1000"),
            # Gerçekleşen kayıpla (realized) yalnızca aralıklar json'da; nokta değerleri t10 tablosunda
            "realized": {"model_minus_accept_all": comp("model_minus_accept_all_realized", None),
                         "model_minus_grade": comp("model_minus_grade_realized", None)},
        }

    def summary(self, active_model_version: str | None = None) -> dict[str, Any]:
        d = self._load()
        if d.get("mode") != "test" or not d.get("test_set_opened"):
            raise TestResultsUnavailable("Test sonuçları dosyası test kipinde değil (test kümesi açılmamış ya da "
                                         "kuru çalıştırma çıktısı); sunulmaz")

        folder = self.path.parent
        h = d.get("hypotheses") or {}
        h3, h5 = h.get("H3") or {}, h.get("H5") or {}
        model = d.get("model") or {}
        frozen = d.get("frozen") or {}
        lgd = frozen.get("lgd")

        groups = _read_csv(folder / TABLE_GROUPS)
        if groups is not None:
            groups.sort(key=lambda r: GROUP_ORDER.index(r["group"]) if r.get("group") in GROUP_ORDER else 99)
        quarters = _read_csv(folder / TABLE_QUARTERS)
        if quarters is not None:
            quarters = [{k: q.get(k) for k in QUARTER_KEYS} for q in quarters]
        tables_used = [t for t in (TABLE_H4, TABLE_GROUPS, TABLE_QUARTERS) if (folder / t).is_file()]

        version = model.get("version")
        return {
            "source": self._rel(self.path),
            "tables": [self._rel(folder / t) for t in tables_used],
            "task": d.get("task"),
            "run_at": d.get("run_at"),
            "evaluation_set": d.get("evaluation_set"),
            "n": d.get("n_eval") or (d.get("data_checks") or {}).get("n"),
            "model": {"version": version, "sha256": model.get("sha256")},
            "active_model_version": active_model_version,
            "model_matches_active": (version == active_model_version) if active_model_version and version else None,
            "frozen": {"thresholds": frozen.get("thresholds"),
                       "lgd": lgd.get("frozen") if isinstance(lgd, dict) else lgd,
                       "manifest_sha256": frozen.get("manifest_sha256")},
            "freeze_verified": (d.get("freeze_verify") or {}).get("matches"),
            "protocol": d.get("protocol"),
            "hypotheses": {
                "H2": h.get("H2"),
                "H3": {"roc_auc": h3.get("roc_auc"), **_ci(h3.get("ci")), "target": h3.get("target"),
                       "met": h3.get("met")},
                "H4": self._h4(h.get("H4") or {}, _read_csv(folder / TABLE_H4)),
                "H5": {"ratio": h5.get("ratio"), **_ci(h5.get("ci")), "required": h5.get("required"),
                       "met": h5.get("met")},
                "H8": self._h8(h.get("H8") or {}),
            },
            "calibration": h.get("calibration"),
            "reported_metrics": h.get("reported_metrics"),
            "risk_groups": groups,
            "quarters": quarters,
        }
