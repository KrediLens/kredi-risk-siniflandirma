"""KrediLens — final şekillerinin ortak stili (T7.5).

Renkler dataviz rehberinin doğrulanmış referans paletinden alınmıştır (açık zemin):
  - kategorik yuvaların ilk üçü (mavi, turuncu, su yeşili) her çiftte renk körlüğü denetimini geçer;
    varlık rengi sabittir: ana model hep mavi, kurum notu hep turuncu, "tümünü kabul" hep nötr gri.
  - Düşük / Orta / Yüksek risk grupları sıralı olduğu için tek tonlu mavi rampadan (adım 250 / 450 / 700).
Kesikli çizgi, çift eksen ve her noktaya sayı yazmak kullanılmaz; ızgara ince ve geri planda.
Önceki görevlerin şekil stilleri (train_gbm.py vb.) değiştirilmedi; bu modül yalnızca final şekilleri içindir.
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

DPI = 150
SURFACE, INK, INK2, GRID, AXIS = "#ffffff", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
NEUTRAL = "#9a9a9a"                       # "tümünü kabul", ikincil model kolları, başvuru çizgileri
MODEL, GRADE, THIRD = "#257de0", "#f47230", "#00b894"
RISK = {"Düşük": "#84b9f3", "Orta": "#257de0", "Yüksek": "#0e3d7e"}
RISK_ORDER = ["Düşük", "Orta", "Yüksek"]

RC = {
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
    "font.family": ["Segoe UI", "DejaVu Sans", "sans-serif"], "font.size": 9.5,
    "text.color": INK, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": AXIS, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
    "axes.axisbelow": True, "xtick.color": AXIS, "ytick.color": AXIS,
    "xtick.labelcolor": INK2, "ytick.labelcolor": INK2, "legend.frameon": False,
    "lines.linewidth": 2.0, "lines.markersize": 7, "savefig.dpi": DPI,
    "text.parse_math": False,             # "$ / 1.000 $" matematik kipine girmesin
}
_SUP = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")


def apply() -> None:
    plt.rcParams.update(RC)


def num(v: float, nd: int = 3) -> str:
    """Türkçe ondalık virgül; eksi işareti için tipografik eksi."""
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def pct(v: float, nd: int = 1) -> str:
    return "%" + num(100 * v, nd)


def thousands(v: float) -> str:
    """Binlik ayırıcı nokta: 1000 -> 1.000."""
    return f"{int(round(v)):,}".replace(",", ".")


def sci(v: float) -> str:
    """Çok küçük p değerleri: 2,2 × 10⁻²⁴."""
    if v == 0:
        return "0"
    m, e = f"{v:.1e}".split("e")
    return f"{m.replace('.', ',')} × 10{str(int(e)).translate(_SUP)}"


AXIS_NUM = plt.FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−"))
AXIS_PCT = plt.FuncFormatter(lambda v, _: "%" + f"{100 * v:g}".replace(".", ","))


def finish(fig, path, subtitle: str | None = None, source: str | None = None) -> None:
    """Alt bilgi (veri kümesi + kaynak tablo) ekler ve 150 dpi kaydeder."""
    foot = " · ".join(s for s in [subtitle, f"Kaynak: {source}" if source else None] if s)
    if foot:
        fig.text(0.01, 0.01, foot, ha="left", va="bottom", fontsize=8, color=INK2)
    fig.tight_layout(rect=(0, 0.04 if foot else 0, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
