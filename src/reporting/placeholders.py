"""T8.3 — Final raporundaki sayı yer tutucuları: denetim ve (T9.4'te) doldurma.

Rapor taslaklarındaki her sonuç sayısı elle yazılmaz; `final_test.py` çıktısındaki tek bir alana bağlanan bir yer
tutucu olarak durur:

    {{t01_model_arms[model=main].roc_auc|4}}        tablo satırı (sütun=değer) ve sütun, biçim
    {{t10_monetary_diffs[comparison=model_minus_grade,lgd_basis=assumed].diff_per_1000|+2}}  birden çok anahtar
    {{t02_calibration.ece|4}}                       tek satırlı tablo
    {{results.hypotheses.H3.met|karar}}             sonuç JSON'unda nokta yolu (liste için sayı: ci.0)
    {{prova:t01_model_arms[model=main].roc_auc|4}}  her zaman doğrulama provasından (test ile karşılaştırma için)

Kaynak klasör: test kipinde `reports/test/` (`test_results.json`), prova için `reports/final_test_dryrun/`
(`dryrun_results.json`); ikisi aynı sütun ve anahtarlarla yazılır (T8.2 sözleşmesi).

Biçimler: `4` (4 ondalık), `+4` (işaretli), `%1` (yüzde), `pp1` (yüzde puan, işaretli), `int` (binlik nokta),
`sci` (bilimsel), `karar` (sağlandı / sağlanmadı), `destek` (desteklendi / desteklenmedi), `ham`.

Kullanım:
    python -m src.reporting.placeholders --check docs/final_rapor_iskelet.md [--source dryrun|test]
    python -m src.reporting.placeholders --render GİRDİ.md --out ÇIKTI.md --source test     # T9.4
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import pandas as pd

from src.models.preprocessing import PROJECT_ROOT

PATTERN = re.compile(r"\{\{\s*([^{}|]+?)\s*(?:\|\s*([^{}]+?)\s*)?\}\}")
ROW_EXPR = re.compile(r"^(t\d{2}_[a-z0-9_]+)(?:\[([^\]]+)\])?\.([A-Za-zÇĞİÖŞÜçğıöşü0-9_]+)$")
SOURCES = {
    "dryrun": (PROJECT_ROOT / "reports" / "final_test_dryrun", "dryrun_results.json"),
    "test": (PROJECT_ROOT / "reports" / "test", "test_results.json"),
}
FORMATS = {"ham", "int", "sci", "karar", "destek"}
FMT_RE = re.compile(r"^(\+)?(%|pp)?(\d)$")


# ---------------------------------------------------------------------------
# Biçimlendirme (Türkçe)
# ---------------------------------------------------------------------------
def _num(v: float, nd: int, signed: bool = False) -> str:
    s = f"{v:+.{nd}f}" if signed else f"{v:.{nd}f}"
    return s.replace(".", ",").replace("-", "−")


def fmt(value, spec: str | None) -> str:
    if spec is None or spec == "ham":
        return str(value)
    if spec in ("karar", "destek"):
        if not isinstance(value, (bool,)) and str(value) not in ("True", "False"):
            raise ValueError(f"'{spec}' biçimi mantıksal değer ister: {value!r}")
        ok = value is True or str(value) == "True"
        return {"karar": ("sağlandı", "sağlanmadı"), "destek": ("desteklendi", "desteklenmedi")}[spec][0 if ok else 1]
    v = float(value)
    if math.isnan(v):
        raise ValueError("değer boş (NaN)")
    if spec == "int":
        return f"{int(round(v)):,}".replace(",", ".")
    if spec == "sci":
        if v == 0:
            return "0"
        exp = int(math.floor(math.log10(abs(v))))
        sup = str(exp).translate(str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹"))
        return f"{_num(v / 10 ** exp, 1)} × 10{sup}"
    m = FMT_RE.match(spec)
    if not m:
        raise ValueError(f"bilinmeyen biçim: {spec}")
    signed, kind, nd = bool(m.group(1)), m.group(2), int(m.group(3))
    if kind == "%":
        return "%" + _num(100 * v, nd, signed)
    if kind == "pp":
        return _num(100 * v, nd, True) + " puan"
    return _num(v, nd, signed)


def valid_spec(spec: str | None) -> bool:
    return spec is None or spec in FORMATS or bool(FMT_RE.match(spec))


# ---------------------------------------------------------------------------
# Çözümleme
# ---------------------------------------------------------------------------
class Resolver:
    def __init__(self, folder: Path, results_name: str):
        self.folder = Path(folder)
        self.results_path = self.folder / results_name
        self._tables: dict[str, pd.DataFrame] = {}
        self._results = None

    def table(self, name: str) -> pd.DataFrame:
        if name not in self._tables:
            path = self.folder / f"{name}.csv"
            if not path.exists():
                raise KeyError(f"tablo yok: {path.name}")
            self._tables[name] = pd.read_csv(path)
        return self._tables[name]

    def results(self) -> dict:
        if self._results is None:
            if not self.results_path.exists():
                raise KeyError(f"sonuç dosyası yok: {self.results_path.name}")
            self._results = json.loads(self.results_path.read_text(encoding="utf-8"))
        return self._results

    def value(self, expr: str):
        if expr.startswith("results."):
            cur = self.results()
            for part in expr.split(".")[1:]:
                if isinstance(cur, list):
                    cur = cur[int(part)]
                elif isinstance(cur, dict) and part in cur:
                    cur = cur[part]
                else:
                    raise KeyError(f"anahtar yok: {expr}")
            if isinstance(cur, (dict, list)):
                raise KeyError(f"yaprak değer değil: {expr}")
            return cur
        m = ROW_EXPR.match(expr)
        if not m:
            raise KeyError(f"ifade çözümlenemedi: {expr}")
        name, selector, col = m.groups()
        tab = self.table(name)
        if col not in tab.columns:
            raise KeyError(f"{name}: sütun yok: {col}")
        if selector is None:
            if len(tab) != 1:
                raise KeyError(f"{name}: {len(tab)} satır var; satır seçici gerekli")
            return tab[col].iloc[0]
        mask = pd.Series(True, index=tab.index)
        for pair in selector.split(","):
            key, sep, val = pair.partition("=")
            key, val = key.strip(), val.strip()
            if not sep or key not in tab.columns:
                raise KeyError(f"{name}: geçersiz seçici: {pair}")
            mask &= tab[key].astype(str) == val
        if int(mask.sum()) != 1:
            raise KeyError(f"{name}[{selector}]: {int(mask.sum())} satır")
        return tab.loc[mask, col].iloc[0]


class Sources:
    """Ana kaynak (test ya da prova) + `prova:` önekli ifadeler için her zaman doğrulama provası."""

    PREFIX = "prova:"

    def __init__(self, main: Resolver, prova: Resolver | None = None):
        self.main = main
        self.prova = prova or Resolver(*SOURCES["dryrun"])

    def value(self, expr: str):
        if expr.startswith(self.PREFIX):
            return self.prova.value(expr[len(self.PREFIX):])
        return self.main.value(expr)


def find(text: str) -> list[tuple[str, str | None]]:
    return [(m.group(1), m.group(2)) for m in PATTERN.finditer(text)]


def check(paths: list[Path], resolver: Resolver) -> list[str]:
    problems = []
    for path in paths:
        for expr, spec in find(Path(path).read_text(encoding="utf-8")):
            where = f"{Path(path).name}: {{{{{expr}{'|' + spec if spec else ''}}}}}"
            if not valid_spec(spec):
                problems.append(f"{where}: bilinmeyen biçim")
                continue
            try:
                fmt(resolver.value(expr), spec)
            except (KeyError, ValueError, IndexError) as e:
                problems.append(f"{where}: {e}")
    return problems


def render(text: str, resolver: Resolver) -> str:
    """Bütün yer tutucuları doldurur; biri çözülemezse hiçbir şey yazılmadan hata verir."""
    return PATTERN.sub(lambda m: fmt(resolver.value(m.group(1)), m.group(2)), text)


def main() -> int:
    ap = argparse.ArgumentParser(description="KrediLens final raporu yer tutucuları")
    ap.add_argument("--check", nargs="+", type=Path)
    ap.add_argument("--render", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--source", choices=sorted(SOURCES), default="dryrun")
    a = ap.parse_args()
    folder, name = SOURCES[a.source]
    res = Sources(Resolver(folder, name))
    if a.check:
        problems = check(a.check, res)
        n = sum(len(find(p.read_text(encoding="utf-8"))) for p in a.check)
        if problems:
            print(f"{len(problems)} sorun ({n} yer tutucu):")
            for p in problems:
                print("  - " + p)
            return 1
        print(f"{n} yer tutucunun hepsi '{a.source}' çıktısında çözülüyor.")
    if a.render:
        if not a.out:
            ap.error("--render için --out gerekli")
        a.out.write_text(render(a.render.read_text(encoding="utf-8"), res), encoding="utf-8")
        print(f"yazıldı: {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
