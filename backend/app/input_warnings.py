"""KrediLens arka uç — girdi uyarıları (eğitim verisinin olağan aralığı dışındaki değerler).

Kaynak: Tunahan'ın T7.4 tablosu reports/input_ranges.json (src/data/input_ranges.py). Tablo eğitim kümesinin
%0,1–%99,9 dilimlerinden "uyarı aralığı" verir. Kural tablonun kendi tanımıdır (method.rule):

    x < warn_below ya da x > warn_above  ->  uyarı (istek KABUL EDİLİR, tahmin üretilir)

- Boş bırakılan alan uyarı sayılmaz (method.missing).
- Kategorik alanlarda eğitimde görülmemiş ya da modelde "infrequent" sayılan seviye uyarıdır.
- Türetilmiş alanlar arka uçta hesaplanıp denetlenir: credit_age_months (earliest_cr_line ile başvuru tarihi
  arasındaki ay; modeldeki hesapla aynı), fico_mean, loan_to_income.
- Katı (422) sınırları bu tablo belirlemez; onlar schemas.py'de kalır.

Arka uç tablodaki sayıları DEĞİŞTİRMEZ ve kendi aralığını hesaplamaz. Dosya yoksa ya da okunamazsa API çalışmaya
devam eder; yanıtta input_warnings_checked=false döner ve durum günlüğe yazılır.
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Optional

log = logging.getLogger("kredilens.input_warnings")

# Tablodaki türetilmiş alanlar: şemada doğrudan alan olarak yoklar, girdiden hesaplanır.
DERIVED_FIELDS = ("credit_age_months", "fico_mean", "loan_to_income")


def credit_age_months(earliest_cr_line: date, application_date: date) -> int:
    """(yıl farkı)*12 + (ay farkı); input_ranges.json notes_for_backend ve modeldeki hesapla aynı."""
    return (application_date.year - earliest_cr_line.year) * 12 + (application_date.month - earliest_cr_line.month)


def _fmt_number(x: float) -> str:
    """Türkçe sayı gösterimi: binlik nokta, ondalık virgül (1'den küçüklerde en çok 4, diğerlerinde 2 ondalık;
    sondaki sıfırlar atılır)."""
    if float(x).is_integer():
        s = f"{int(x):,}"
        return s.replace(",", ".")
    digits = 4 if abs(x) < 1 else 2
    s = f"{x:,.{digits}f}".rstrip("0").rstrip(".")
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def _short(label: str) -> str:
    """Mesaj içinde etiketin açıklama parantezi atılır: 'Tutar/gelir (türetilmiş)' -> 'Tutar/gelir'."""
    return label.split(" (")[0]


def _fmt_with_unit(x: float, unit: Optional[str]) -> str:
    n = _fmt_number(x)
    if unit == "$":
        return f"{n} $"
    if unit == "%":
        return f"%{n}"
    if unit in (None, "", "oran"):
        return n
    return f"{n} {unit}"


@dataclass(frozen=True)
class NumericRange:
    field: str
    label: str
    unit: Optional[str]
    group: Optional[str]
    warn_below: float
    warn_above: float


@dataclass(frozen=True)
class CategoricalLevels:
    field: str
    label: str
    group: Optional[str]
    levels: frozenset[str]
    infrequent: frozenset[str]


class InputRanges:
    """reports/input_ranges.json'un arka uçta kullanılan kısmı."""

    def __init__(self, numeric: dict[str, NumericRange], categorical: dict[str, CategoricalLevels], source: str):
        self.numeric = numeric
        self.categorical = categorical
        self.source = source

    @classmethod
    def from_dict(cls, d: dict[str, Any], source: str = "") -> "InputRanges":
        numeric = {}
        for name, spec in d["numeric"].items():
            numeric[name] = NumericRange(
                field=name, label=spec.get("label", name), unit=spec.get("unit"), group=spec.get("group"),
                warn_below=float(spec["warn_below"]), warn_above=float(spec["warn_above"]),
            )
        categorical = {}
        for name, spec in d.get("categorical", {}).items():
            categorical[name] = CategoricalLevels(
                field=name, label=spec.get("label", name), group=spec.get("group"),
                levels=frozenset(spec["levels"]), infrequent=frozenset(spec.get("infrequent", [])),
            )
        return cls(numeric, categorical, source)

    @classmethod
    def load(cls, path: Path) -> "InputRanges | None":
        """Dosya yoksa ya da biçimi bozuksa None (API uyarısız çalışır)."""
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            ranges = cls.from_dict(data, source=path.name)
        except FileNotFoundError:
            log.warning("Girdi aralıkları dosyası yok (%s); girdi uyarıları KAPALI.", path)
            return None
        except (OSError, ValueError, KeyError, TypeError):
            log.exception("Girdi aralıkları dosyası okunamadı (%s); girdi uyarıları KAPALI.", path)
            return None
        log.info("Girdi aralıkları yüklendi: %s (%d sayısal, %d kategorik alan)",
                 path, len(ranges.numeric), len(ranges.categorical))
        return ranges

    # ------------------------------------------------------------------
    def _values(self, app: Any, application_date: date) -> dict[str, Any]:
        """Denetlenecek değerler: şemadaki alanlar + türetilmiş alanlar (boş olanlar None)."""
        values: dict[str, Any] = {}
        for name in self.numeric:
            if name not in DERIVED_FIELDS:
                values[name] = getattr(app, name, None)
        values["credit_age_months"] = credit_age_months(app.earliest_cr_line, application_date)
        values["fico_mean"] = (app.fico_range_low + app.fico_range_high) / 2
        values["loan_to_income"] = app.loan_amnt / app.annual_inc if app.annual_inc else None
        for name in self.categorical:
            v = getattr(app, name, None)
            values[name] = getattr(v, "value", v)          # Enum ya da düz metin
        return values

    def check(self, app: Any, application_date: date) -> list[dict[str, Any]]:
        """Başvurudaki uyarıları tablo sırasıyla döndürür (InputWarning şemasındaki alanlar)."""
        values = self._values(app, application_date)
        out: list[dict[str, Any]] = []
        for name, r in self.numeric.items():
            x = values.get(name)
            if x is None:
                continue                                     # boş alan uyarı değildir
            x = float(x)
            if x < r.warn_below:
                kind = "below"
            elif x > r.warn_above:
                kind = "above"
            else:
                continue
            side = "altında" if kind == "below" else "üstünde"
            out.append({
                "field": name, "label": r.label, "group": r.group, "kind": kind, "value": x, "unit": r.unit,
                "warn_below": r.warn_below, "warn_above": r.warn_above,
                "message": (f"{_short(r.label)} ({_fmt_with_unit(x, r.unit)}) eğitim verisindeki olağan aralığın {side} "
                            f"({_fmt_with_unit(r.warn_below, r.unit)} – {_fmt_with_unit(r.warn_above, r.unit)}). "
                            "Tahmin üretildi; bu değer için daha az güvenilir olabilir."),
            })
        for name, c in self.categorical.items():
            v = values.get(name)
            if v is None:
                continue
            if v in c.levels and v not in c.infrequent:
                continue
            reason = "eğitim verisinde hiç görülmedi" if v not in c.levels else "eğitim verisinde çok az görüldü"
            out.append({
                "field": name, "label": c.label, "group": c.group, "kind": "rare_category", "value": str(v),
                "unit": None, "warn_below": None, "warn_above": None,
                "message": (f"{_short(c.label)} '{v}' {reason}; model bu seviyeyi ayrı öğrenemedi. "
                            "Tahmin üretildi; bu değer için daha az güvenilir olabilir."),
            })
        return out
