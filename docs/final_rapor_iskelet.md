# KrediLens — Final raporu iskeleti (T8.3)

> Hazırlayan: Tunahan ÖZDİL · 10 Aralık 2026 · Durum: **test kümesi kapalı**, sonuçlar yer tutucu
>
> Final raporu haftalık raporların art arda eklenmesiyle değil, baştan yazılan tek bir metin olarak kurulur.
> Bu dosya bölümleri, sorumluları, şekil/tablo yerleşimini ve sonuç cümlelerinin kalıbını sabitler.

## 0. Bu iskeletin kuralları

1. **Sonuç sayıları elle yazılmaz.** Sonuçlar bölümündeki her sayı bir yer tutucudur ve `final_test.py`'nin
   yazdığı tek bir alana bağlanır (`docs/test_acilis_plani.md` Bölüm 2.1):
   - `{{t01_model_arms[model=main].roc_auc|4}}`: `reports/test/t01_model_arms.csv`, `model = main` satırı,
     `roc_auc` sütunu, 4 ondalık.
   - `{{results.hypotheses.H3.met|karar}}`: `reports/test/test_results.json` içindeki alan; "sağlandı" ya da
     "sağlanmadı" olarak yazılır.
   - Biçimler: `4` ondalık sayı, `+4` işaretli, `%1` yüzde, `pp1` yüzde puan, `int` binlik, `sci` bilimsel,
     `karar` / `destek` evet-hayır cümlesi (`src/reporting/placeholders.py`).
2. **Denetim:** `python -m src.reporting.placeholders --check docs/final_rapor_iskelet.md` her yer tutucunun
   doğrulama provasında (`reports/final_test_dryrun/`) çözüldüğünü denetler (test: `tests/test_placeholders.py`).
   Test açıldıktan sonra T9.4'te aynı modül `--source test --render` ile doldurur; doldurulmuş metin elle
   düzeltilmez.
3. **Yorum cümleleri sonuca göre yazılmaz.** "Sağlandı / sağlanmadı" ve "desteklendi / desteklenmedi" sözcükleri de
   yer tutucudur. Karar kuralları test açılmadan önce yazılmıştır (plan Bölüm 4); tartışma bölümü sonucu
   gördükten sonra yazılır ama kurallar değişmez.
4. **Kaynak:** her şekil ve tablo `python -m src.reporting.make_figures --source test` çıktısından
   (`reports/final/test/`) alınır. Yalnızca doğrulamada üretilen şekiller (eşik duyarlılığı, değişken PSI'ı, alt
   gruplar) "doğrulamada ölçüldü" diye etiketlenir.

## 1. Bölümler ve sorumlular

| No | Bölüm | Sorumlu | Kaynak / durum |
|---|---|---|---|
| 1 | Giriş ve araştırma sorusu | Tüm ekip (kaptan yazar) | Hafta 1 raporu (hedefler H1–H8) |
| 2 | İlgili çalışmalar | Tüm ekip | Hafta 1–8 kaynakçaları |
| 3 | Veri | **Tunahan** | `docs/final_rapor_yontem_taslak.md` Bölüm 1–3 |
| 4 | Yöntem | **Tunahan** (4.1–4.9); Dila (açıklanabilirlik, 4.10) | `docs/final_rapor_yontem_taslak.md` |
| 5 | Sonuçlar | **Tunahan** (5.1–5.9); Dila (H6, H7 süre); Furkan (H7 sayfalar) | bu dosya, Bölüm 5 kalıbı |
| 6 | Web uygulaması | Dila (arka uç), Furkan (ön yüz, Docker) | — |
| 7 | Tartışma ve sınırlılıklar | **Tunahan** (model); Dila ve Furkan (sistem) | model kartı Bölüm 10 |
| 8 | Sonuç ve gelecek çalışmalar | Tüm ekip | — |
| Ek | Model kartı, açılış planı ve sapmalar, yeniden üretim komutları, doğrulama provası | **Tunahan** | `docs/model_karti.md`, `docs/test_acilis_plani.md` |

## 2. Bölüm ayrıntıları

### 1. Giriş ve araştırma sorusu
- 1.1 Problem: yanlış onay → zarar, yanlış red → gelir kaybı; puan kartları ve topluluk yöntemleri.
- 1.2 Araştırma sorusu: model risk grupları, Lending Club'ın A–G notundan daha iyi ayırt ediyor mu ve bu fark aynı
  red oranında ne kadarlık parasal etki yaratır?
- 1.3 Hedefler: H1–H8 tablosu (Hafta 1'deki ölçütler aynen). Her hedefin kanıtının raporda nerede olduğu:

  | Hedef | Ölçüt (Hafta 1) | Kanıt |
  |---|---|---|
  | H1 Sızıntısız veri | 36 ay, 2007–2015, sonuçlanmış krediler; kredi sonrası sütunlar çıkarılmış | Bölüm 3, Yöntem 2 |
  | H2 İki model kolu | LR ile gradyan artırma aynı test verisinde | Bölüm 5.2, Şekil 1, Tablo 2 |
  | H3 Ayırt etme gücü | test ROC-AUC ≥ 0,70 | Bölüm 5.3, Şekil 1 |
  | H4 Kurum notuyla karşılaştırma (hipotez) | aynı red oranında ROC-AUC ve net kâr farkı, %95 aralık, DeLong | Bölüm 5.4, Şekil 3, Tablo 3 |
  | H5 Anlamlı risk grupları | Yüksek / Düşük batık oranı ≥ 3 | Bölüm 5.5, Şekil 4, Tablo 4 |
  | H6 Açıklanabilirlik | her başvuruda 3 Türkçe gerekçe | Bölüm 5.10 (Dila) |
  | H7 Web uygulaması | 7 sayfa; tahmin < 1 sn | Bölüm 5.10 ve 6 (Dila, Furkan) |
  | H8 Parasal etki | önlenen zarar, kaçırılan gelir, net etki (test) | Bölüm 5.7, Şekil 6–7, Tablo 5 |

### 2. İlgili çalışmalar
- Kredi puanlamasında istatistiksel sınıflandırma (Hand ve Henley, 1997; Siddiqi, 2017).
- Algoritma karşılaştırmaları (Lessmann vd., 2015); ağaç tabanlı modeller ve tablo verisi (Grinsztajn vd., 2022).
- Lending Club üzerinde çalışmalar (Malekipirbazari ve Aksakalli, 2015; Serrano-Cinca vd., 2015).
- Kalibrasyon (Platt, 1999; Zadrozny ve Elkan, 2002; Niculescu-Mizil ve Caruana, 2005).
- Karşılaştırma istatistiği (DeLong vd., 1988; Efron ve Tibshirani, 1993); model kartları (Mitchell vd., 2019).

### 3. Veri  *(Tunahan — yöntem taslağı Bölüm 1–3'ten)*
- 3.1 Kaynak ve süzme adımları (kayıt sayıları `reports/eda_summary.json`; test kümesinin sayısı yalnızca hazırlama
  özetinden).
- 3.2 Zamana göre bölme ve doğrulamanın A/B yarıları; test kümesinin kilitlenmesi.
- 3.3 Sızıntı kuralı ve beyaz liste.
- 3.4 Keşifsel bulgular (yalnızca eğitim + doğrulama): `reports/figures/eda_*.png`, `reports/eda_summary.json`.

### 4. Yöntem  *(Tunahan — `docs/final_rapor_yontem_taslak.md`)*
- 4.1 Değişkenler ve ön işleme · 4.2 Modeller · 4.3 Değişken kümesinin genişletilmesi · 4.4 Kalibrasyon ·
  4.5 Risk grupları ve eşik seçimi · 4.6 Değerlendirme ölçütleri · 4.7 Kurum notuyla karşılaştırma protokolü ·
  4.8 Parasal etki · 4.9 Dondurma ve test açılışı · 4.10 Açıklanabilirlik (Dila) · 4.11 Doğrulamadaki ek ölçümler.

### 5. Sonuçlar  *(kalıp; aşağıdaki Bölüm 3)*

### 6. Web uygulaması  *(Dila, Furkan)*
- Mimari (FastAPI, PostgreSQL, Next.js, Docker Compose), yedi sayfa, girdi uyarıları (T7.4 tablosu), gerekçe
  servisi, sınamalar, yük sınaması. Tunahan'ın katkısı yalnızca şu cümle: arka uç dondurulmuş
  `lgbm_bureau20_platt` modelini ve model kartındaki eşikleri kullanır.

### 7. Tartışma ve sınırlılıklar
- 7.1 Hedeflerin değerlendirmesi: karşılanmayan hedefler ve nedenleri. H3'ün hedefi geriye dönük değiştirilmez.
- 7.2 Model sınırlılıkları (Tunahan): `docs/model_karti.md` Bölüm 10'daki dokuz madde. Bunlar doğrulamada
  ölçülmüştür: alt gruplar (Şekil 8–9), aşınma, kayıp oranı duyarlılığı (Şekil 10), alt eşik kuralı, adalet,
  girdi aralığı, doğrulamanın iyimserliği.
- 7.3 Doğrulama provası ile test arasındaki fark (test, kalibratör ve eşikler için tamamen dış veridir).
- 7.4 Sistem sınırlılıkları (Dila, Furkan).

### 8. Sonuç ve gelecek çalışmalar
- Gelecek çalışmalar yalnızca öneridir (sonuca göre modeli değiştirme yasağı, plan Bölüm 5): red çıkarımı, düzenli
  yeniden eğitim ve PSI izleme, alt gruba özgü kalibrasyonun ayrı bir dış kümede denenmesi, kayıp oranının kredi
  bazında modellenmesi, adalet ölçümü için uygun veri.

## 3. Sonuçlar bölümünün kalıbı (Bölüm 5)

> Bütün sayılar yer tutucudur. Cümle yapısı sabittir; yönü sonuç belirler (işaretli biçim `+4` farkın yönünü
> gösterir). Değerlendirme kümesi: {{results.evaluation_set|ham}} ({{results.n_eval|int}} kredi); çeyrekler:
> {{results.quarters_set|ham}}.

### 5.1 Test açılışının kaydı
Test kümesi {{results.run_at|ham}} tarihinde tek seferde açıldı. Çalıştırmadan önce dondurma denetimi
uyuştu ({{results.freeze_verify.matches|karar}}); dondurma manifestosunun SHA-256 değeri
`{{results.frozen.manifest_sha256|ham}}`, model dosyasınınki `{{results.model.sha256|ham}}`. Eşikler
{{results.frozen.thresholds.low|4}} / {{results.frozen.thresholds.high|4}}, kayıp oranı
{{results.frozen.lgd.frozen|4}}; hiçbiri testte yeniden seçilmedi. Sapmalar: plan Bölüm 8.

### 5.2 H2 — Model kolları  *(Şekil 1, Tablo 2)*
Lojistik regresyon (13 girdi) ROC-AUC {{t01_model_arms[model=lr].roc_auc|4}}
[{{t01_model_arms[model=lr].roc_auc_ci_low|4}}; {{t01_model_arms[model=lr].roc_auc_ci_high|4}}], LightGBM (13 girdi)
{{t01_model_arms[model=lgbm_unweighted].roc_auc|4}} [{{t01_model_arms[model=lgbm_unweighted].roc_auc_ci_low|4}};
{{t01_model_arms[model=lgbm_unweighted].roc_auc_ci_high|4}}], ana model (LightGBM, 33 girdi, Platt)
{{t01_model_arms[model=main].roc_auc|4}} [{{t01_model_arms[model=main].roc_auc_ci_low|4}};
{{t01_model_arms[model=main].roc_auc_ci_high|4}}]. KS sırasıyla {{t01_model_arms[model=lr].ks|3}},
{{t01_model_arms[model=lgbm_unweighted].ks|3}}, {{t01_model_arms[model=main].ks|3}}. Kollar arasındaki fark girdi
sayısını da içerir (13 / 13 / 33). LR olasılıkları sınıf ağırlıklı eğitim nedeniyle kalibre değildir
(ECE {{t01_model_arms[model=lr].ece|3}}); bu kolda yalnızca sıralama ölçütleri karşılaştırılır.

### 5.3 H3 — Ayırt etme gücü  *(Şekil 1)*
Ana modelin test ROC-AUC'si {{results.hypotheses.H3.roc_auc|4}} [{{results.hypotheses.H3.ci.0|4}};
{{results.hypotheses.H3.ci.1|4}}]; 0,70 hedefi {{results.hypotheses.H3.met|karar}}.

### 5.4 H4 — Kurum notuyla karşılaştırma  *(Şekil 3, Tablo 3)*
Aynı red oranında ({{t04_grade_compare[metric=roc_auc].reject_rate|%1}}) model − kurum notu farkları, 1.000 eşli
yeniden örneklemeyle:
- ROC-AUC: {{t04_grade_compare[metric=roc_auc].model|4}} − {{t04_grade_compare[metric=roc_auc].grade|4}} =
  {{t04_grade_compare[metric=roc_auc].diff|+4}} [{{t04_grade_compare[metric=roc_auc].ci_low|+4}};
  {{t04_grade_compare[metric=roc_auc].ci_high|+4}}]; DeLong aralığı
  [{{t04_grade_compare[metric=roc_auc].delong_ci_low|+4}}; {{t04_grade_compare[metric=roc_auc].delong_ci_high|+4}}],
  tek yönlü p = {{t04_grade_compare[metric=roc_auc].delong_p_one_sided|sci}}.
- Net kâr (1.000 $ başına): {{t04_grade_compare[metric=net_profit].diff|+2}} $
  [{{t04_grade_compare[metric=net_profit].ci_low|+2}}; {{t04_grade_compare[metric=net_profit].ci_high|+2}}].
- KS (karara girmez): {{t04_grade_compare[metric=ks].diff|+4}} [{{t04_grade_compare[metric=ks].ci_low|+4}};
  {{t04_grade_compare[metric=ks].ci_high|+4}}].

Önceden yazılmış kurala göre (iki alt uç > 0 ve DeLong p < 0,05) H4 {{results.hypotheses.H4.supported|destek}}.

### 5.5 H5 — Risk grupları  *(Şekil 4, Tablo 4)*
| Grup | Pay | Gözlenen batık oranı | Ortalama tahmin |
|---|---|---|---|
| Düşük | {{t06_risk_groups[group=Düşük].share|%1}} | {{t06_risk_groups[group=Düşük].observed_default_rate|%2}} | {{t06_risk_groups[group=Düşük].mean_pred|%2}} |
| Orta | {{t06_risk_groups[group=Orta].share|%1}} | {{t06_risk_groups[group=Orta].observed_default_rate|%2}} | {{t06_risk_groups[group=Orta].mean_pred|%2}} |
| Yüksek | {{t06_risk_groups[group=Yüksek].share|%1}} | {{t06_risk_groups[group=Yüksek].observed_default_rate|%2}} | {{t06_risk_groups[group=Yüksek].mean_pred|%2}} |

Yüksek / Düşük oranı {{results.hypotheses.H5.ratio|2}} [{{results.hypotheses.H5.ci.0|2}};
{{results.hypotheses.H5.ci.1|2}}]; 3 kat ölçütü {{results.hypotheses.H5.met|karar}}. Düşük grubun batık oranı
eşik seçimindeki %7 sınırıyla karşılaştırılır (sınırlılık 6).

### 5.6 Kalibrasyon  *(Şekil 2)*
Test kalibratör için tamamen dış veridir. ECE {{t02_calibration.ece|4}}, Brier {{t02_calibration.brier|4}};
ortalama tahmin {{t02_calibration.mean_pred|%2}}, gözlenen oran {{t02_calibration.positive_rate|%2}}
(fark {{results.hypotheses.calibration.mean_pred_minus_observed|pp2}}).

### 5.7 H8 — Parasal etki  *(Şekil 6–7, Tablo 5)*
1.000 $ anapara başına net kâr (dondurulmuş kayıp oranıyla): tümünü kabul
{{t09_monetary_policies[policy=accept_all].net_profit_assumed_per_1000|2}} $, model
{{t09_monetary_policies[policy=model].net_profit_assumed_per_1000|2}} $ (red
{{t09_monetary_policies[policy=model].reject_rate|%1}}), aynı red oranında kurum notu
{{t09_monetary_policies[policy=grade].net_profit_assumed_per_1000|2}} $. Modelin red politikası 1.000 $ başına
{{t09_monetary_policies[policy=model].avoided_loss_assumed_per_1000|2}} $ kaybı önledi,
{{t09_monetary_policies[policy=model].foregone_income_per_1000|2}} $ geliri kaçırdı.
- Model − tümünü kabul: {{t10_monetary_diffs[comparison=model_minus_accept_all,lgd_basis=assumed].diff_per_1000|+2}} $
  [{{t10_monetary_diffs[comparison=model_minus_accept_all,lgd_basis=assumed].ci_low|+2}};
  {{t10_monetary_diffs[comparison=model_minus_accept_all,lgd_basis=assumed].ci_high|+2}}]; gerçekleşen kayıpla
  {{t10_monetary_diffs[comparison=model_minus_accept_all,lgd_basis=realized].diff_per_1000|+2}} $.
- Model − kurum notu: {{t10_monetary_diffs[comparison=model_minus_grade,lgd_basis=assumed].diff_per_1000|+2}} $
  [{{t10_monetary_diffs[comparison=model_minus_grade,lgd_basis=assumed].ci_low|+2}};
  {{t10_monetary_diffs[comparison=model_minus_grade,lgd_basis=assumed].ci_high|+2}}]; gerçekleşen kayıpla
  {{t10_monetary_diffs[comparison=model_minus_grade,lgd_basis=realized].diff_per_1000|+2}} $.

Şekil 6, eşiğin tüm değerleri için net kâr eğrisini ve dondurulmuş red eşiğini gösterir; eşik testte seçilmez.

### 5.8 Raporlanan ek ölçütler (karara girmez)
KS {{results.hypotheses.reported_metrics.ks|3}} [{{results.hypotheses.reported_metrics.ks_ci.0|3}};
{{results.hypotheses.reported_metrics.ks_ci.1|3}}], Brier {{results.hypotheses.reported_metrics.brier|4}}, Yüksek grup
duyarlılığı (batıkların Yüksek gruba düşen payı) {{results.hypotheses.reported_metrics.high_recall|%1}}
[{{results.hypotheses.reported_metrics.high_recall_ci.0|%1}}; {{results.hypotheses.reported_metrics.high_recall_ci.1|%1}}].

### 5.9 Çeyrek bazında kararlılık  *(Şekil 5)*
| Çeyrek | Kayıt | ROC-AUC | Batık oranı | Yüksek payı | Skor PSI (ref. 2014 Ç1) |
|---|---|---|---|---|---|
| Ç1 | {{t07_quarters[quarter=Ç1].n|int}} | {{t07_quarters[quarter=Ç1].roc_auc|4}} | {{t07_quarters[quarter=Ç1].default_rate|%1}} | {{t07_quarters[quarter=Ç1].share_Yüksek|%1}} | *(T9.3)* |
| Ç2 | {{t07_quarters[quarter=Ç2].n|int}} | {{t07_quarters[quarter=Ç2].roc_auc|4}} | {{t07_quarters[quarter=Ç2].default_rate|%1}} | {{t07_quarters[quarter=Ç2].share_Yüksek|%1}} | {{t07_quarters[quarter=Ç2].score_psi|4}} |
| Ç3 | {{t07_quarters[quarter=Ç3].n|int}} | {{t07_quarters[quarter=Ç3].roc_auc|4}} | {{t07_quarters[quarter=Ç3].default_rate|%1}} | {{t07_quarters[quarter=Ç3].share_Yüksek|%1}} | {{t07_quarters[quarter=Ç3].score_psi|4}} |
| Ç4 | {{t07_quarters[quarter=Ç4].n|int}} | {{t07_quarters[quarter=Ç4].roc_auc|4}} | {{t07_quarters[quarter=Ç4].default_rate|%1}} | {{t07_quarters[quarter=Ç4].share_Yüksek|%1}} | {{t07_quarters[quarter=Ç4].score_psi|4}} |

Not: provada Ç1 referans çeyreğinin kendisidir (PSI tanımsız). Testte Ç1'in PSI'ı da hesaplanır; T9.3'te bu hücreye
`t07_quarters` tablosunun Ç1 satırındaki `score_psi` alanı yer tutucu olarak eklenir (provada çözülmediği için şimdi
yazılmadı).

### 5.10 H6 ve H7  *(Dila, Furkan — bu iskeletin yer tutucu düzeni dışında; kendi ölçüm dosyalarından)*

### 5.11 Hedeflerin özeti
`reports/final/test/tables/t00_hypotheses.csv` (make_figures, test kipi) tablosu olduğu gibi alınır.

## 4. Şekil ve tablo listesi

| No | Dosya (`reports/final/test/`) | Bölüm | Hedef | Kaynak tablo |
|---|---|---|---|---|
| Şekil 1 | `figures/fig01_model_arms.png` | 5.2–5.3 | H2, H3 | t01 |
| Şekil 2 | `figures/fig02_reliability.png` | 5.6 | kalibrasyon | t02, t03 |
| Şekil 3 | `figures/fig03_grade_compare.png` | 5.4 | H4 | t04, t05 |
| Şekil 4 | `figures/fig04_risk_groups.png` | 5.5 | H5 | t06 |
| Şekil 5 | `figures/fig05_quarters.png` | 5.9 | kararlılık | t07 |
| Şekil 6 | `figures/fig06_profit_curve.png` | 5.7 | H8 | t08 |
| Şekil 7 | `figures/fig07_monetary.png` | 5.7 | H8 | t09, t10 |
| Şekil 8 | `reports/figures/subgroup_roc_auc.png` *(doğrulama)* | 7.2 | sınırlılık | `reports/tables/subgroup.csv` |
| Şekil 9 | `reports/figures/subgroup_calibration.png` *(doğrulama)* | 7.2 | sınırlılık | `reports/tables/subgroup.csv` |
| Şekil 10 | `reports/final/valid/figures/fig08_threshold_sensitivity.png` *(doğrulama)* | 7.2 | sınırlılık | t11 |
| Şekil 11 | `reports/final/valid/figures/fig09_psi_features.png` *(doğrulama)* | 7.2 | sınırlılık | t13 |
| Tablo 1 | H1–H8 hedef tablosu | 1.3 | — | Hafta 1 |
| Tablo 2 | `tables/t01_model_arms.csv` | 5.2 | H2, H3 | — |
| Tablo 3 | `tables/t04_grade_compare.csv` | 5.4 | H4 | — |
| Tablo 4 | `tables/t06_risk_groups.csv` | 5.5 | H5 | — |
| Tablo 5 | `tables/t09_monetary_policies.csv`, `t10_monetary_diffs.csv` | 5.7 | H8 | — |
| Tablo 6 | `tables/t07_quarters.csv` | 5.9 | kararlılık | — |
| Tablo 7 | `tables/t00_hypotheses.csv` | 5.11 | hepsi | — |
| Tablo 8 | `reports/tables/subgroup.csv` *(doğrulama)* | 7.2 | sınırlılık | — |

Dila ve Furkan'ın şekil/tabloları (gerekçe örnekleri, yük sınaması, sayfa görüntüleri) Bölüm 5.10 ve 6'ya
eklenir; numaralar birleştirmede yeniden verilir.
