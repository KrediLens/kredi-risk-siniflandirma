#!/usr/bin/env python3
"""Final raporunun bölüm dosyalarını tek belgede birleştirir: docs/final_rapor.md.

Bölüm dosyaları kaynaktır ve bu betik onları değiştirmez; çıktı her çalıştırmada baştan üretilir, elle
düzenlenmez. Bir bölümü değiştirmek için kendi dosyası düzenlenir ve betik yeniden çalıştırılır:

    python3 scripts/rapor_birlestir.py            # docs/final_rapor.md dosyasını yazar
    python3 scripts/rapor_birlestir.py --check    # yazmadan denetler; çıktı güncel değilse 1 ile çıkar

Yalnızca standart kitaplığı kullanır. Beklenen bir başlık ya da satır bulunamazsa sessizce atlamaz, durur.
"""

from __future__ import annotations

import csv
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
OUT = DOCS / "final_rapor.md"

# Bölümün sonuna eklenecek şekiller: (başlık öneki, dosya (docs/ klasörüne göre), alt yazı).
FIGURES = [
    ("### 5.2 ", "../reports/final/test/figures/fig01_model_arms.png",
     "Model kollarının test ROC-AUC değerleri, %95 güven aralıkları ve 0,70 hedefi."),
    ("### 5.4 ", "../reports/final/test/figures/fig03_grade_compare.png",
     "Model ile kurum notu arasındaki eşli farkların dağılımı (aynı red oranı)."),
    ("### 5.5 ", "../reports/final/test/figures/fig04_risk_groups.png",
     "Risk gruplarının payları ve gözlenen batık oranları."),
    ("### 5.6 ", "../reports/final/test/figures/fig02_reliability.png",
     "Güvenilirlik eğrisi: tahmin edilen olasılık ile gözlenen batık oranı."),
    ("### 5.7 ", "../reports/final/test/figures/fig06_profit_curve.png",
     "Red eşiğine göre net kâr eğrisi ve dondurulmuş eşik."),
    ("### 5.7 ", "../reports/final/test/figures/fig07_monetary.png",
     "Parasal etki: tümünü kabul, model ve kurum notu politikaları."),
    ("### 5.9 ", "../reports/final/test/figures/fig05_quarters.png",
     "2015 çeyreklerinde ayırt etme gücü ve grup payları."),
    ("### 7.3 ", "../reports/figures/subgroup_roc_auc.png",
     "Alt gruplarda ROC-AUC (doğrulamada ölçüldü)."),
    ("### 7.3 ", "../reports/figures/subgroup_calibration.png",
     "Alt gruplarda ortalama tahmin ve gözlenen batık oranı (doğrulamada ölçüldü)."),
]

HEADING = re.compile(r"^(#{1,6}) ")


def read(name: str) -> list[str]:
    return (DOCS / name).read_text(encoding="utf-8").splitlines()


def fail(message: str) -> None:
    sys.exit(f"rapor_birlestir: {message}")


def cut(lines: list[str], start: str, stop: str | None, source: str) -> list[str]:
    """`start` ile başlayan satırdan `stop` ile başlayan satıra (hariç) kadar olan parça."""
    begin = next((i for i, line in enumerate(lines) if line.startswith(start)), None)
    if begin is None:
        fail(f"{source}: '{start}' ile başlayan satır yok")
    if stop is None:
        return lines[begin:]
    end = next((i for i in range(begin + 1, len(lines)) if lines[i].startswith(stop)), None)
    if end is None:
        fail(f"{source}: '{stop}' ile başlayan satır yok")
    return lines[begin:end]


def marked(lines: list[str], key: str) -> list[str]:
    """Furkan'ın dosyasındaki `<!-- bolum: key -->` ayırıcısından bir sonrakine kadar olan parça."""
    tag = f"<!-- bolum: {key} -->"
    if tag not in lines:
        fail(f"final_rapor_1_2_8.md: {tag} yok")
    begin = lines.index(tag) + 1
    end = next((i for i in range(begin, len(lines)) if lines[i].startswith("<!-- bolum:")), len(lines))
    return lines[begin:end]


def clean(lines: list[str]) -> list[str]:
    """Taslak notlarını atar: alıntı blokları, HTML yorumları, başlıklardaki *(sorumlu)* ekleri."""
    out: list[str] = []
    in_comment = False
    for line in lines:
        if in_comment:
            in_comment = "-->" not in line
            continue
        if line.lstrip().startswith("<!--"):
            in_comment = "-->" not in line
            continue
        if line.startswith(">"):
            continue
        if HEADING.match(line):
            line = re.sub(r"\s*\*\([^)]*\)\*\s*$", "", line)
        out.append(line)
    return out


def replace_line(lines: list[str], prefix: str, new: list[str], source: str) -> list[str]:
    hits = [i for i, line in enumerate(lines) if line.startswith(prefix)]
    if len(hits) != 1:
        fail(f"{source}: '{prefix}' ile başlayan tam bir satır bekleniyordu, {len(hits)} bulundu")
    return lines[: hits[0]] + new + lines[hits[0] + 1 :]


def replace_section(lines: list[str], prefix: str, new: list[str], source: str) -> list[str]:
    """`prefix` ile başlayan başlığı ve gövdesini (aynı ya da üst düzey sonraki başlığa kadar) değiştirir."""
    hits = [i for i, line in enumerate(lines) if line.startswith(prefix)]
    if len(hits) != 1:
        fail(f"{source}: '{prefix}' başlığı tam bir kez bekleniyordu, {len(hits)} bulundu")
    begin = hits[0]
    level = len(HEADING.match(lines[begin]).group(1))
    end = len(lines)
    for i in range(begin + 1, len(lines)):
        m = HEADING.match(lines[i])
        if m and len(m.group(1)) <= level:
            end = i
            break
    return lines[:begin] + new + [""] + lines[end:]


def hypothesis_table(path: Path) -> list[str]:
    """Hipotez özeti (t00): sayılar dört ondalıkla ve ondalık virgülle; değerler dosyadan, elle yazılmaz."""
    with path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if not rows:
        fail(f"{path}: boş")
    num = lambda text: f"{float(text):+.4f}".replace(".", ",").lstrip("+") if text else ""
    verdict = {"True": "sağlandı", "False": "sağlanmadı", "": "—"}
    out = ["| Hedef | Ölçü | Değer | %95 aralık | Ölçüt | Karar |", "|---|---|---|---|---|---|"]
    for row in rows:
        interval = f"[{num(row['ci_low'])}; {num(row['ci_high'])}]" if row["ci_low"] else "—"
        target = row["target"].replace(">=", "≥").replace("0.7", "0,70").replace("3.0", "3")
        out.append(f"| {row['hypothesis']} | {row['measure']} | {num(row['value'])} | {interval} | {target} | "
                   f"{verdict[row['met']]} |")
    return out


def add_figures(lines: list[str]) -> list[str]:
    """Her şekli, ait olduğu bölümün sonuna (sonraki başlıktan hemen önce) ekler ve numaralar."""
    numbered = [(prefix, path, f"**Şekil {n}.** {caption}") for n, (prefix, path, caption) in enumerate(FIGURES, 1)]
    for prefix, path, _ in numbered:
        if not (DOCS / path).resolve().is_file():
            fail(f"şekil dosyası yok: {path}")
        if not any(line.startswith(prefix) for line in lines):
            fail(f"şekil için başlık yok: '{prefix}'")
    out: list[str] = []
    pending: list[tuple[str, str]] = []

    def flush() -> None:
        for path, caption in pending:
            out.extend([f"![{caption.split('** ', 1)[1]}]({path})", "", caption, ""])
        pending.clear()

    for line in lines:
        if HEADING.match(line):
            flush()
            pending.extend((path, caption) for prefix, path, caption in numbered if line.startswith(prefix))
        out.append(line)
    flush()
    return out


def bibliography(*blocks: list[str]) -> list[str]:
    """Madde imli kaynakça parçalarını birleştirir: (ilk yazar, yıl) aynıysa ilk görülen kalır; soyada göre sıralar."""
    entries: dict[tuple[str, str], str] = {}
    for block in blocks:
        current: list[str] = []
        items: list[str] = []
        for line in block:
            if line.startswith("- "):
                if current:
                    items.append(" ".join(current))
                current = [line[2:].strip()]
            elif current and line.startswith("  ") and line.strip():
                current.append(line.strip())
            elif current:
                items.append(" ".join(current))
                current = []
        if current:
            items.append(" ".join(current))
        for item in items:
            year = re.search(r"\((\d{4})\)", item)
            key = (item.split(",")[0].split(".")[0].strip().lower(), year.group(1) if year else "")
            entries.setdefault(key, item)
    fold = lambda text: unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return [f"- {entries[key]}" for key in sorted(entries, key=lambda k: (fold(k[0]), k[1]))]


def build() -> str:
    mine = read("final_rapor_1_2_8.md")
    method = read("final_rapor_yontem_taslak.md")
    shap = read("final_rapor_4_10_shap.md")
    results = read("final_rapor_sonuclar.md")
    h6h7 = read("final_rapor_5_10_h6_h7.md")
    app = read("final_rapor_6_arka_uc.md")
    future = read("final_rapor_7_4_arka_uc.md")

    # 3–4: veri ve yöntem; 4.10 Dila'nın dosyasından.
    body_34 = clean(cut(method, "## 3. Veri", "## Kaynakça", "yontem_taslak"))
    shap_body = clean(cut(shap, "### 4.10", "**Kaynakça", "4_10_shap"))
    body_34 = replace_section(body_34, "### 4.10", shap_body, "yontem_taslak")

    # 5: sonuçlar; 5.10 kendi dosyasından, 5.11 hipotez tablosundan.
    body_5 = clean(cut(results, "## 5. Sonuçlar", "## 7.", "sonuclar"))
    body_5 = replace_section(body_5, "### 5.10", clean(cut(h6h7, "### 5.10", None, "5_10_h6_h7")), "sonuclar")
    table = hypothesis_table(ROOT / "reports/final/test/tables/t00_hypotheses.csv")
    body_5 = replace_section(
        body_5, "### 5.11",
        ["### 5.11 Hedeflerin özeti", "H6 ve H7 bu tablonun dışındadır; kararları Bölüm 5.10'dadır.", ""] + table
        + ["", "*Kaynak: `reports/final/test/tables/t00_hypotheses.csv`.*"],
        "sonuclar",
    )

    # 6: web uygulaması.
    body_6 = clean(cut(app, "## 6. Web uygulaması", None, "6_arka_uc"))

    # 7: tartışma; H6 ve H7 satırları 5.10'daki kararlarla doldurulur, 7.4'e sistem maddeleri, sonra 7.5.
    for needle in ("**Karar: sağlandı.**", "**Karar (süre): sağlandı.**", "**Karar (sayfalar): sağlandı.**"):
        if not any(needle in line for line in h6h7):
            fail(f"5_10_h6_h7: '{needle}' yok; 7.1 tablosundaki H6/H7 satırları bu kararlara dayanıyor")
    body_7 = clean(cut(results, "## 7.", None, "sonuclar"))
    body_7 = replace_line(body_7, "| H6 Gerekçeler |",
                          ["| H6 Gerekçeler | sağlandı (her başvuruda 3 Türkçe gerekçe) | 5.10.1 |"], "sonuclar")
    body_7 = replace_line(body_7, "| H7 Web uygulaması |",
                          ["| H7 Web uygulaması | sağlandı (7 sayfa; tek kullanıcıda tahmin 1 saniyenin altında) | 5.10.2, 5.10.3, 6 |"],
                          "sonuclar")
    system = clean(cut(future, "### 7.4", "**Kaynakça", "7_4_arka_uc"))[1:]
    body_7 += ["", "**Sistem ve açıklanabilirlik.**"] + system + [""] + marked(mine, "7.5")

    refs = bibliography(
        cut(method, "## Kaynakça", None, "yontem_taslak")[1:],
        cut(shap, "**Kaynakça", None, "4_10_shap")[1:],
        cut(future, "**Kaynakça", None, "7_4_arka_uc")[1:],
        marked(mine, "kaynakca"),
    )

    parts = [
        ["# Kredi Başvurularının Risk Gruplarına Göre Sınıflandırılması", "",
         "**KrediLens — Final Raporu** · Proje No 78", "",
         "Dila ALPAY · Tunahan ÖZDİL · Furkan COŞKUN", "",
         "Fırat Üniversitesi, Bilgisayar Mühendisliği Tasarımı Projesi · Aralık 2026", ""],
        marked(mine, "ozet"), marked(mine, "1"), marked(mine, "2"),
        body_34, body_5, body_6, body_7, marked(mine, "8"),
        ["## Kaynakça", ""] + refs,
    ]
    lines = add_figures([line for part in parts for line in part + [""]])
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"
    if "{{" in text:
        fail("çıktıda doldurulmamış yer tutucu ({{...}}) var")
    return text


def main() -> None:
    text = build()
    if "--check" in sys.argv[1:]:
        if not OUT.is_file() or OUT.read_text(encoding="utf-8") != text:
            sys.exit("docs/final_rapor.md güncel değil: python3 scripts/rapor_birlestir.py")
        print("docs/final_rapor.md güncel.")
        return
    OUT.write_text(text, encoding="utf-8")
    print(f"docs/final_rapor.md yazıldı: {text.count(chr(10))} satır, {len(FIGURES)} şekil.")


if __name__ == "__main__":
    main()
