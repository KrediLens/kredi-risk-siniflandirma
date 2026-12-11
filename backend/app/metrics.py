"""KrediLens arka uç — model ölçütleri (GET /models/metrics).

Kaynak: Tunahan'ın eğitim betiklerinin ürettiği ölçüt dosyası (varsayılan reports/bureau_metrics.json,
T5.2). Önceki dosyalar da (gbm_metrics.json T4.1, tuned_metrics.json T5.1) okunur. T5.1 sonrasında ana model
"main_model_candidate" yerine "main_model" (current / selected) altında durur ve mevcut ana modele göre
eşli fark ayrıca verilir. Arka uç bu dosyadaki sayıları DEĞİŞTİRMEDEN sunar; kendi hesabını yapmaz. Dosya her istekte
değişiklik zamanına göre yeniden okunur, böylece Tunahan dosyayı yenileyince sunucuyu yeniden başlatmak
gerekmez.

Karşılaştırmanın ana kümesi doğrulama B'dir (Tem–Ara 2014): ağaç sayısı A'da seçildiği için doğrulamanın
tamamı ve A parçası hafif iyimserdir (gbm_metrics.json notları).
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from .config import PROJECT_ROOT

EVALUATION_SET = "valid_B"
METRIC_KEYS = ["n", "positive_rate", "mean_pred", "roc_auc", "gini", "ks", "ks_threshold",
               "brier", "log_loss", "ece"]


class MetricsUnavailable(Exception):
    """Ölçüt dosyası yok ya da okunamıyor."""


class MetricsStore:
    def __init__(self, path: Path):
        self.path = path
        self._lock = threading.Lock()
        self._mtime: float | None = None
        self._data: dict | None = None

    def _load(self) -> dict:
        try:
            mtime = self.path.stat().st_mtime
        except FileNotFoundError as e:
            raise MetricsUnavailable(f"Ölçüt dosyası bulunamadı: {self._rel(self.path)}") from e
        with self._lock:
            if self._data is None or mtime != self._mtime:
                try:
                    self._data = json.loads(self.path.read_text(encoding="utf-8"))
                except (OSError, ValueError) as e:
                    raise MetricsUnavailable(f"Ölçüt dosyası okunamadı: {self._rel(self.path)}") from e
                self._mtime = mtime
            return self._data

    @staticmethod
    def _rel(p: Path) -> str:
        try:
            return p.resolve().relative_to(PROJECT_ROOT).as_posix()
        except ValueError:
            return p.name

    @staticmethod
    def _active_name(names, version: str | None) -> str | None:
        """Yüklü model sürümünün ölçüt dosyasındaki karşılığı.

        Kalibre sürüm temel modelin adına ek alır (lgbm_bureau20 -> lgbm_bureau20_platt); bu yüzden tam eşleşme
        yoksa sürümün "<ad>_" ile başladığı en uzun ad seçilir.
        """
        if not version:
            return None
        if version in names:
            return version
        prefixed = [n for n in names if version.startswith(n + "_")]
        return max(prefixed, key=len) if prefixed else None

    @staticmethod
    def _main_model(d: dict) -> dict[str, Any] | None:
        mm = d.get("main_model")
        if not isinstance(mm, dict) or not mm.get("selected"):
            return None
        return {"name": mm["selected"], "previous": mm.get("current"), "changed": mm.get("changed"),
                "rule": mm.get("rule"), "reason": mm.get("reason")}

    def summary(self, active_model_version: str | None = None) -> dict[str, Any]:
        d = self._load()
        if (d.get("data", {}).get("test_set_opened") or d.get("test_set_opened")
                or d.get("mode") == "test"):
            # Test kümesi sonuçları (T9.1, final_test.py: alanlar üst düzeyde) GET /models/test-results'tan sunulur;
            # bu uç nokta yalnızca doğrulama sonuçlarını sunar.
            raise MetricsUnavailable("Ölçüt dosyası test kümesi sonuçları içeriyor; bu uç noktada sunulmaz")

        metrics = d.get("metrics", {})
        cis = d.get("valid_B_bootstrap_ci", {})
        diffs = d.get("valid_B_paired_diff_vs_lr", {})
        diffs_main = d.get("valid_B_paired_diff_vs_current_main", {})
        infos = d.get("models", {})
        active = self._active_name(metrics.keys(), active_model_version)

        models = []
        for name, per_set in metrics.items():
            info = infos.get(name, {})
            models.append({
                "name": name,
                "family": info.get("model", name),
                "weighting": info.get("weighting"),
                "n_trees": info.get("n_trees"),
                "params": info.get("params"),
                "metrics": {s: {k: m.get(k) for k in METRIC_KEYS if k in m} for s, m in per_set.items()},
                "ci": cis.get(name),
                "diff_vs_lr": diffs.get(name),
                "diff_vs_main": diffs_main.get(name),
                "source_task": info.get("source"),
                "n_input_columns": info.get("n_input_columns"),
                "is_active": name == active,
            })
        models.sort(key=lambda m: (m["metrics"].get(EVALUATION_SET, {}).get("roc_auc") or 0), reverse=True)

        return {
            "source": self._rel(self.path),
            "task": d.get("task"),
            "git_commit": d.get("git_commit"),
            "evaluation_set": EVALUATION_SET,
            "evaluation_set_description": d.get("data", {}).get("valid_B"),
            "test_set_opened": bool(d.get("data", {}).get("test_set_opened", False)),
            "main_model_candidate": d.get("main_model_candidate"),
            "main_model": self._main_model(d),
            "active_model_version": active_model_version,
            "models": models,
            "notes": d.get("notes", []),
        }
