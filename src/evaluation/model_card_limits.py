"""T8.2 — Model kartı: amaçlanan kullanım, kullanım dışı durumlar ve sınırlılıklar.

Her sınırlılık cümlesindeki sayı `reports/` altındaki bir ölçüt dosyasından okunur (elle sayı yok) ve
maddenin `sources` alanına o dosyalar yazılır. Model dosyası, eşikler, kalibratör DEĞİŞMEZ; yalnızca kart
belgeleri güncellenir ve kart sürümü artar:
    models/artifacts/model_card.json   intended_use, out_of_scope, limitations, card_version, card_history
    docs/model_karti.md                Bölüm 10 (işaretleyiciler arasında; yeniden çalıştırılabilir)

Dondurma manifestosu kartın yalnızca model/eşik/LGD/sürüm alanlarını izler; burada eklenen alanlar
`freeze --verify` sonucunu değiştirmez (yine de çalıştırmadan sonra denetlenir).

Kullanım:
    python -m src.evaluation.model_card_limits
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import date
from pathlib import Path

import pandas as pd

from src.models.calibrate import MODEL_CARD_JSON
from src.models.preprocessing import PROJECT_ROOT

REPORTS = PROJECT_ROOT / "reports"
MODEL_CARD_MD = PROJECT_ROOT / "docs" / "model_karti.md"
MD_START, MD_END = "<!-- T8.2 başlangıç -->", "<!-- T8.2 bitiş -->"
CARD_VERSION = 3
# Test açıldıktan sonra (T9) eklenen kaynaklar: yoksa kart test öncesi hâliyle üretilir
TEST_RESULTS = "reports/test/test_results.json"
TEST_GROUPS = "reports/test/t06_risk_groups.csv"
TEST_QUARTERS = "reports/test/t07_quarters.csv"
# Kalibrasyon farkı "pratikte önemli" sayılırken kullanılan büyüklük (puan); yalnızca metinde öne çıkarma için
CAL_GAP_NOTE = 0.01


# ---------------------------------------------------------------------------
# Biçimlendirme (Türkçe ondalık virgül)
# ---------------------------------------------------------------------------
def num(v: float, nd: int = 3) -> str:
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−")


def pct(v: float, nd: int = 1) -> str:
    return "%" + num(100 * v, nd)


def pts(v: float, nd: int = 1) -> str:
    """Olasılık farkını yüzde puan olarak, işaretli yazar."""
    s = num(100 * v, nd)
    return (s if s.startswith("−") else "+" + s) + " puan"


def money(v: float, nd: int = 2) -> str:
    s = num(v, nd)
    return (s if s.startswith("−") else "+" + s) + " $"


def thousands(v: float) -> str:
    return f"{int(round(v)):,}".replace(",", ".")


def ci(lo: float, hi: float, f=num, nd: int = 3) -> str:
    return f"[{f(lo, nd)}; {f(hi, nd)}]"


# ---------------------------------------------------------------------------
# Kaynaklar
# ---------------------------------------------------------------------------
SOURCES = {
    "eda": "reports/eda_summary.json",
    "bureau": "reports/bureau_metrics.json",
    "subgroup": "reports/tables/subgroup.csv",
    "quarters": "reports/tables/stability_quarters.csv",
    "psi_score": "reports/tables/psi_score.csv",
    "psi_features": "reports/tables/psi_features.csv",
    "sensitivity": "reports/tables/threshold_sensitivity.csv",
    "low_rule": "reports/tables/low_rule_quarters.csv",
    "monetary": "reports/monetary_metrics.json",
    "input_ranges": "reports/input_ranges.json",
    "calibration": "reports/calibration_metrics.json",
}


def load_sources(root: Path = PROJECT_ROOT) -> dict:
    out = {}
    for k, rel in SOURCES.items():
        p = root / rel
        if not p.exists():
            raise FileNotFoundError(f"Kaynak dosya yok: {rel}")
        out[k] = json.loads(p.read_text(encoding="utf-8")) if p.suffix == ".json" else pd.read_csv(p)
    if (root / TEST_RESULTS).exists():
        out["test"] = {"results": json.loads((root / TEST_RESULTS).read_text(encoding="utf-8")),
                       "groups": pd.read_csv(root / TEST_GROUPS), "quarters": pd.read_csv(root / TEST_QUARTERS)}
    return out


# ---------------------------------------------------------------------------
# İçerik
# ---------------------------------------------------------------------------
INTENDED_USE = [
    "Lending Club platformunda 36 ay vadeli bireysel kredi başvurusunun batık (Charged Off) olasılığını yalnızca "
    "başvuru anında bilinen 33 girdiyle tahmin eden ve başvuruyu Düşük / Orta / Yüksek risk grubuna ayıran bir "
    "risk değerlendirme aracıdır.",
    "Çıktı bir karar değil, risk değerlendirmesidir: kredi uzmanının kararına girdi olarak kullanılmak üzere "
    "tasarlanmıştır; onay ya da red kararını tek başına vermez.",
    "Ders projesidir; gerçek kredi kararında kullanılmak üzere doğrulanmamış ve denetlenmemiştir.",
]

OUT_OF_SCOPE = [
    "Otomatik onay / red: risk grubu, insan incelemesi olmadan tek başına karar olarak kullanılmamalıdır.",
    "Reddedilmiş başvurular: model yalnızca onaylanıp sonuçlanmış kredilerden öğrendi; reddedilen başvuru "
    "kitlesindeki davranışı bilinmiyor (red çıkarımı yapılmadı).",
    "60 ay vadeli krediler, sonuçlanmamış (Current, gecikmede) krediler ve Lending Club dışındaki kurumlar ya da "
    "ürünler (ticari kredi, konut kredisi, kredi kartı limiti).",
    "2007–2015 dışındaki dönemler ve ABD dışındaki başvurular.",
    "Faiz ya da fiyat belirleme: model kurum notunu ve faiz oranını girdi olarak kullanmaz; fiyatlama için "
    "değerlendirilmedi.",
    "Korunan gruplar arasında adalet güvencesi gerektiren kullanım: adalet ölçümü yapılamadı (bkz. sınırlılıklar).",
]


def _sub(df: pd.DataFrame, name: str) -> pd.Series:
    return df.loc[df["subgroup"] == name].iloc[0]


def limitations(s: dict) -> list[dict]:
    items = []

    T = s.get("test")
    SRC = {**SOURCES, "test": TEST_RESULTS, "test_groups": TEST_GROUPS, "test_quarters": TEST_QUARTERS}

    def add(key: str, title: str, text: str, srcs: list[str]):
        items.append({"id": key, "title": title, "text": text, "sources": [SRC[k] for k in srcs]})

    # 1. Veri kapsamı ve seçilim
    c = s["eda"]["prep_summary_counts"]
    add("data_scope", "Veri kapsamı ve seçilim yanlılığı",
        f"Model yalnızca Lending Club'ın onayladığı, 36 ay vadeli ve sonucu kesinleşmiş (Fully Paid / Charged Off) "
        f"kredilerden öğrendi (ham dosyada {thousands(c['raw'])} kayıt; 36 ay vadeli {thousands(c['term_36'])}; "
        f"2007–2015 {thousands(c['year_2007_2015'])}; sonucu kesinleşmiş {thousands(c['final_status'])}). Eğitim "
        f"{thousands(c['n_train'])} kayıt (2007–2013), doğrulama {thousands(c['n_valid'])} kayıt (2014). Reddedilen "
        f"başvurular veride yok; tahminler başvuran kitlenin tamamına genellenemez. Veri yalnızca ABD'dendir.",
        ["eda"])

    # 2. Ayırt etme gücü ve H3
    r = s["bureau"]["valid_B_bootstrap_ci"]["lgbm_bureau20"]["roc_auc"]
    if T is None:
        test_txt, test_src = ("Test kümesi henüz açılmadı; test sonucu ne çıkarsa olduğu gibi raporlanacak.", [])
    else:
        h3 = T["results"]["hypotheses"]["H3"]
        test_txt = (f"2015 test kümesinde ROC-AUC {num(h3['roc_auc'], 4)} {ci(h3['ci'][0], h3['ci'][1], nd=4)}: "
                    f"H3 hedefi {'karşılandı' if h3['met'] else 'karşılanmadı'}.")
        test_src = ["test"]
    add("discrimination", "Ayırt etme gücü sınırlı",
        f"Doğrulama B'de (Tem–Ara 2014) ana modelin ROC-AUC'si {num(r['value'], 4)} "
        f"{ci(r['ci_low'], r['ci_high'], nd=4)}; dönem hedefi 0,70 (H3). " + test_txt,
        ["bureau", *test_src])

    # 3. Alt gruplar (T8.1)
    sg = s["subgroup"]
    weak = sg[sg["auc_ci_below_overall"]].sort_values("roc_auc")
    weak_txt = "; ".join(f"{w['subgroup']} {num(w['roc_auc'], 3)} {ci(w['roc_auc_ci_low'], w['roc_auc_ci_high'])}"
                         for _, w in weak.iterrows())
    h5_fail = sg[~sg["h5_met"]]
    h5_txt = "; ".join(
        f"{f['subgroup']}: Yüksek/Düşük {num(f['h5_ratio'], 2)} {ci(f['h5_ratio_ci_low'], f['h5_ratio_ci_high'], nd=2)}, "
        f"Düşük grubun batık oranı {pct(f['default_rate_Düşük'])}" for _, f in h5_fail.iterrows()) or "yok"
    cal = sg[sg["calibration_significant"]].copy()
    cal["abs_gap"] = cal["calibration_gap"].abs()
    cal = cal.sort_values("abs_gap", ascending=False)
    big = cal[cal["abs_gap"] >= CAL_GAP_NOTE]
    small = cal[cal["abs_gap"] < CAL_GAP_NOTE]
    big_txt = "; ".join(f"{b['subgroup']} {pts(b['calibration_gap'])} (tahmin {pct(b['mean_pred'])}, gözlenen "
                        f"{pct(b['default_rate'])})" for _, b in big.iterrows())
    small_txt = ", ".join(f"{b['subgroup']} {pts(b['calibration_gap'])}" for _, b in small.iterrows())
    add("subgroups", "Alt gruplarda zayıflık (T8.1, doğrulama 2014)",
        f"%95 aralığı 2014 genelinin altında kalan alt gruplar (ROC-AUC): {weak_txt}. "
        f"H5 (Yüksek/Düşük ≥ 3) sağlanmayan alt grup: {h5_txt}. "
        f"Ortalama tahminin gözlenen oranın %95 aralığı dışında kaldığı {len(cal)} alt grup var; büyükleri "
        f"(tahmin − gözlenen): {big_txt}"
        + (f"; küçükleri: {small_txt} (büyük örneklemde anlamlı, pratikte küçük)" if len(small) else "")
        + ". Zayıflıklar düzeltilmedi (gruba özel kalibrasyon yok). Alt gruplar aynı kayıtları paylaştığı için "
          "aralık karşılaştırması bağımsız sınama değildir; Ocak–Haziran 2014 kalibratörün uydurulduğu kısımdır.",
        ["subgroup"])

    # 4. Zamanla aşınma (T7.1, T7.2)
    q = s["quarters"].set_index("quarter")
    ps = s["psi_score"]
    pf = s["psi_features"]
    psi_q4 = float(ps.loc[ps["current"] == "Ç4", "psi"].iloc[0])
    n_warn = int(pf["warn_2014"].sum())
    miss = pf[pf["warn_2014"]]
    obs_max = pf.sort_values("psi_observed_quarter_max", ascending=False).iloc[0]
    add("drift", "Zamanla aşınma (T7.1, T7.2)",
        f"2014 çeyreklerinde ROC-AUC {num(q['roc_auc'].min(), 4)}–{num(q['roc_auc'].max(), 4)} arasında kaldı, "
        f"ancak Yüksek grubun payı Ç1'de {pct(q.loc['Ç1', 'share_Yüksek'])} iken Ç4'te "
        f"{pct(q.loc['Ç4', 'share_Yüksek'])}, genel batık oranı {pct(q.loc['Ç1', 'default_rate'])} → "
        f"{pct(q.loc['Ç4', 'default_rate'])} ve ortalama tahmin − gözlenen {pts(q.loc['Ç1', 'calibration_gap'])} → "
        f"{pts(q.loc['Ç4', 'calibration_gap'])}. Skor PSI'ı Ç4'te {num(psi_q4, 4)} (0,10 sınırının altında). "
        f"{n_warn} büro alanının eksiklik oranı eğitimde {pct(miss['ref_missing_share'].min(), 0)}–"
        f"{pct(miss['ref_missing_share'].max(), 0)} iken 2014'te en çok {pct(miss['cur_missing_share_2014'].max(), 1)}; "
        f"bu alanlarda PSI eksiklik kaymasından 0,10'u aşıyor (eksikler dışarıda bırakılınca en yüksek çeyrek PSI'ı "
        f"{obs_max['feature']} {num(obs_max['psi_observed_quarter_max'], 3)}). "
        + ("2015 test kümesinde daha büyük kayma beklenmelidir; " if T is None else "")
        + "Kullanımda skor ve değişken PSI'ı izlenmeli, model düzenli yeniden eğitilmelidir.",
        ["quarters", "psi_score", "psi_features"])
    if T is not None:
        cal = T["results"]["hypotheses"]["calibration"]
        tq = T["quarters"]
        items[-1]["text"] += (
            f" 2015 testinde ortalama tahmin − gözlenen batık oranı {pts(cal['mean_pred_minus_observed'], 2)} "
            f"(çeyreklerde {pts(tq['calibration_gap'].min())} ile {pts(tq['calibration_gap'].max())} arası), ECE "
            f"{num(cal['ece'], 4)}; skor PSI'ı en çok {num(tq['score_psi'].max(), 4)}. Skor dağılımı kaymadı, temel "
            f"batık oranı yükseldi: olasılıklar 2015'te ortalamada düşük kaldı.")
        items[-1]["sources"] += [TEST_RESULTS, TEST_QUARTERS]

    # 5. Kayıp oranı varsayımı (T7.3, T6.2)
    ts = s["sensitivity"].set_index("lgd")
    fz = ts[ts["is_frozen_lgd"]].iloc[0]
    lo_lgd, hi_lgd = ts.index.min(), ts.index.max()
    lo, hi = ts.loc[lo_lgd], ts.loc[hi_lgd]
    mA = s["monetary"]["results"]["valid_A"]
    dA = mA["impact"]["model_minus_accept_all"]["net_profit_assumed_per_1000"]
    bA = mA["bootstrap_per_1000"]["model_minus_accept_all_assumed"]
    add("lgd_sensitivity", "Kâr ve yüksek eşik kayıp oranı varsayımına duyarlı (T7.3, T6.2)",
        f"Yüksek eşik ({num(fz['frozen_threshold'], 4)}) doğrulama B'de, eğitimden ölçülen kayıp oranı "
        f"{num(fz.name, 4)} varsayımıyla seçildi. Kayıp oranı {num(lo_lgd, 2)} olsaydı en kârlı eşik "
        f"{num(lo['best_threshold'], 4)} (red {pct(lo['best_reject_rate'])}) olur, dondurulmuş eşik tümünü kabulden "
        f"{num(abs(lo['frozen_minus_accept_all']), 2)} $ / 1.000 $ "
        f"{'kötü' if lo['frozen_minus_accept_all'] < 0 else 'iyi'} kalırdı; {num(hi_lgd, 2)} olsaydı en kârlı eşik "
        f"{num(hi['best_threshold'], 4)} (red {pct(hi['best_reject_rate'])}), dondurulmuş eşiğin en iyiye uzaklığı "
        f"{num(hi['gap_best_minus_frozen'], 2)} $ / 1.000 $. Eşik seçimine girmeyen doğrulama A'da dondurulmuş "
        f"red politikası − tümünü kabul {money(dA)} {ci(bA['ci_low'], bA['ci_high'], money, 2)} / 1.000 $: red "
        f"politikasının kâr getirdiği gösterilemedi. Kâr hesabı 1.000 $ anapara başınadır; sağlam kredide gerçekleşen "
        f"ödemeye, batık kredide varsayılan kayıp oranına dayanır; fonlama maliyeti, işletme gideri ve paranın zaman "
        f"değeri hesaba katılmadı.",
        ["sensitivity", "monetary"])

    # 6. Alt eşik kuralı çeyrekte (T7.3)
    lr = s["low_rule"].set_index("quarter")
    bad = lr[~lr["rule_met"]]
    bad_txt = "; ".join(f"{k} {pct(v['low_default_rate'], 2)} {ci(v['low_default_rate_ci_low'], v['low_default_rate_ci_high'], pct, 2)}"
                        for k, v in bad.iterrows()) or "yok"
    add("low_rule", "Düşük grup kuralı her çeyrekte sağlanmıyor (T7.3)",
        f"Düşük eşik ({num(lr['low_threshold_frozen'].iloc[0], 4)}) Düşük grubun batık oranını "
        f"{pct(lr['max_rate'].iloc[0], 0)}'nin altında tutacak biçimde seçildi. Kuralın sağlanmadığı çeyrek: "
        f"{bad_txt} (aralık sınırı içerdiği için kesin aşım değil). Kural her çeyrekte ayrı uygulansaydı düşük eşik "
        f"{num(lr['low_threshold_if_selected_here'].min(), 4)}–{num(lr['low_threshold_if_selected_here'].max(), 4)} "
        f"olurdu.",
        ["low_rule"])
    if T is not None:
        g = T["groups"].set_index("group")
        tq = T["quarters"]
        items[-1]["text"] += (
            f" 2015 testinde Düşük grubun batık oranı {pct(g.loc['Düşük', 'observed_default_rate'], 2)}; çeyreklerde "
            f"{pct(tq['default_rate_Düşük'].min(), 2)}–{pct(tq['default_rate_Düşük'].max(), 2)}: kural testte "
            f"{'sağlandı' if g.loc['Düşük', 'observed_default_rate'] < lr['max_rate'].iloc[0] else 'sağlanmadı'}.")
        items[-1]["sources"] += [TEST_GROUPS, TEST_QUARTERS]

    # 7. Adalet
    add("fairness", "Korunan gruplar için adalet ölçümü yapılamadı",
        "Veride ırk, cinsiyet, yaş, medeni durum gibi korunan özellikler yok; bu nedenle gruplar arası adalet "
        "ölçütleri (ör. eşit fırsat, demografik denklik) hesaplanamadı. Gelir, çalışma süresi, ev sahipliği ve "
        "kredi geçmişi gibi girdiler korunan özelliklerle ilişkili olabilir (vekil değişken riski); bu ilişki "
        "ölçülmedi. Eyalet bilgisi model dışında bırakıldı (T5.2 kararı). Gerçek kullanımda yasal adalet denetimi "
        "gerekir.",
        [])

    # 8. Girdi aralığı (T7.4)
    ir = s["input_ranges"]
    sh = ir["any_warning_share"]["base_13"]
    dti = ir["numeric"]["dti"]
    add("input_range", "Eğitim aralığı dışındaki girdiler (T7.4)",
        f"Doğrulamada kayıtların {pct(sh['valid'])}'inde (eğitimde {pct(sh['train'])}) 13 temel alandan en az biri "
        f"eğitim aralığının (%0,1–%99,9 dilimleri) dışında. En büyük kaynak borç/gelir oranı: eğitimde üst sınır "
        f"{num(dti['warn_above'], 1)}, 2014'te kayıtların {pct(dti['valid_share_outside'], 2)}'i üstünde. Ağaç "
        f"modeli aralık dışında dışdeğerleme yapmaz (en uçtaki değerle aynı skoru verir); bu tahminler daha "
        f"belirsizdir ve arka uçta uyarıyla gösterilmelidir.",
        ["input_ranges"])

    # 9. Doğrulama sayılarının iyimserliği
    add("optimism", "Doğrulama sonuçları dış veri değil",
        "Doğrulama 2014'ün A yarısı (Oca–Haz) erken durdurma ve kalibratör uydurma, B yarısı (Tem–Ara) eşik seçimi "
        "için kullanıldı; bu nedenle doğrulamadaki kalibrasyon ve kâr sonuçları iyimserdir. Tamamen dış veri "
        + ("yalnızca kilitli 2015 test kümesidir. " if T is None else
           "yalnızca 2015 test kümesidir (tek seferde açıldı; sonuçlar `reports/test/`). ")
        + "H2 kollarının (LR ve LightGBM 13 girdi, ana model 33 girdi) farkı "
        "girdi sayısını da içerir.",
        ["calibration", "bureau"])
    return items


# ---------------------------------------------------------------------------
# Yazma
# ---------------------------------------------------------------------------
def test_meta(s: dict) -> dict | None:
    """Test açıldıysa karta yazılacak kısa bilgi (sonuçların kendisi `reports/test/` altında kalır)."""
    if s.get("test") is None:
        return None
    r = s["test"]["results"]
    return {"file": TEST_RESULTS, "run_at": r["run_at"], "n": r["n_eval"],
            "report": "docs/final_rapor_sonuclar.md"}


def update_card_json(card_path: Path, items: list[dict], today: str, test: dict | None = None) -> dict:
    card = json.loads(card_path.read_text(encoding="utf-8"))
    hist = [h for h in card.get("card_history", []) if h.get("version") != CARD_VERSION]
    if not hist:
        hist = [{"version": 1, "note": "T4.3–T6.2: model, kalibrasyon, eşikler, dondurma"}]
    if not any(h.get("version") == 2 for h in hist) and CARD_VERSION > 2:
        hist.append({"version": 2, "date": "2026-12-10",
                     "note": "T8.2: amaçlanan kullanım, kullanım dışı durumlar ve sınırlılıklar; model dosyası değişmedi"})
    hist.append({"version": CARD_VERSION, "date": today,
                 "note": "T9: 2015 test sonuçları sınırlılıklara eklendi; model dosyası, eşikler ve kalibratör değişmedi"})
    card["card_version"] = CARD_VERSION
    card["card_history"] = hist
    card["intended_use"] = INTENDED_USE
    card["out_of_scope"] = OUT_OF_SCOPE
    card["limitations"] = items
    if test is not None:
        card["test_set_opened"] = True
        card["test_results"] = test
    card_path.write_text(json.dumps(card, indent=2, ensure_ascii=False), encoding="utf-8")
    return card


def render_md(items: list[dict], today: str) -> str:
    use = "\n".join(f"- {t}" for t in INTENDED_USE)
    oos = "\n".join(f"- {t}" for t in OUT_OF_SCOPE)
    lim = "\n".join(
        f"{i}. **{it['title']}.** {it['text']}"
        + (f" *Kaynak: {', '.join(f'`{x}`' for x in it['sources'])}.*" if it["sources"] else "")
        for i, it in enumerate(items, 1))
    return f"""{MD_START}
## 10. Amaçlanan kullanım, kullanım dışı durumlar ve sınırlılıklar (T8.2)
> Bu bölüm `python -m src.evaluation.model_card_limits` tarafından üretilir (kart sürümü {CARD_VERSION},
> {today}); sayılar maddelerde belirtilen ölçüt dosyalarından okunur. Model dosyası değişmedi.

### 10.1 Amaçlanan kullanım
{use}

### 10.2 Kullanım dışı durumlar
{oos}

### 10.3 Sınırlılıklar
{lim}
{MD_END}
"""


def update_card_md(md_path: Path, items: list[dict], today: str, test: dict | None = None) -> None:
    text = md_path.read_text(encoding="utf-8")
    # Bölüm 2'deki eskimiş cümle (eşikler T5.3'te belirlendi)
    text = text.replace(
        "Düşük / Orta / Yüksek risk grupları T5.3'te belirlenecek eşiklerle\nbu olasılıktan türetilecektir.",
        "Düşük / Orta / Yüksek risk grupları T5.3'te seçilen eşiklerle\nbu olasılıktan türetilir (Bölüm 8). "
        "Çıktı bir risk değerlendirmesidir, karar değildir; kullanım sınırları Bölüm 10'dadır.")
    if test is not None:
        text = re.sub(r"^\| Test kümesi \|.*$",
                      lambda _: f"| Test kümesi | Açıldı ({test['run_at'][:10]}, tek çalıştırma, {thousands(test['n'])} "
                                f"kayıt); sonuçlar `reports/test/`, yorum `{test['report']}` |",
                      text, count=1, flags=re.M)
    note = "T8.2: amaçlanan kullanım ve sınırlılıklar" + ("; T9: test sonuçları eklendi" if test else "")
    row = f"| Kart sürümü | {CARD_VERSION} ({note}, Bölüm 10) |"
    text = re.sub(r"^\| Kart sürümü \|.*\n", "", text, flags=re.M)
    text = re.sub(r"^(\| Test kümesi \|.*)$", lambda m: m.group(1) + "\n" + row, text, count=1, flags=re.M)
    section = render_md(items, today)
    if MD_START in text and MD_END in text:
        text = re.sub(re.escape(MD_START) + r".*?" + re.escape(MD_END) + r"\n?", lambda _: section, text, flags=re.S)
    else:
        text = text.rstrip("\n") + "\n\n" + section
    md_path.write_text(text, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser(description="KrediLens T8.2 model kartı sınırlılıkları")
    ap.add_argument("--card", type=Path, default=MODEL_CARD_JSON)
    ap.add_argument("--md", type=Path, default=MODEL_CARD_MD)
    a = ap.parse_args()
    today = date.today().isoformat()
    s = load_sources()
    items = limitations(s)
    test = test_meta(s)
    update_card_json(a.card, items, today, test)
    update_card_md(a.md, items, today, test)
    print(f"Kart sürümü {CARD_VERSION}: {len(items)} sınırlılık, {len(INTENDED_USE)} kullanım, "
          f"{len(OUT_OF_SCOPE)} kullanım dışı madde yazıldı.")


if __name__ == "__main__":
    main()
