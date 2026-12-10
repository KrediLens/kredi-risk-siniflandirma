# KrediLens — Final raporu: sonuçlar ve tartışma (kalıp)

<!-- Bu dosya KALIPTIR: sayılar yer tutucudur ve elle yazılmaz. Doldurulmuş hâli docs/final_rapor_sonuclar.md:
     python -m src.reporting.placeholders --render docs/final_rapor_sonuclar_kalip.md --out docs/final_rapor_sonuclar.md --source test
     Bölüm 5.1–5.11 iskeletten (docs/final_rapor_iskelet.md, Bölüm 3) aynen alınmıştır. -->

## 5. Sonuçlar

Değerlendirme kümesi: {{results.evaluation_set|ham}} ({{results.n_eval|int}} kredi); çeyrekler:
{{results.quarters_set|ham}}. Bütün sayılar `reports/test/` çıktısından betikle doldurulmuştur.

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
| Ç1 | {{t07_quarters[quarter=Ç1].n|int}} | {{t07_quarters[quarter=Ç1].roc_auc|4}} | {{t07_quarters[quarter=Ç1].default_rate|%1}} | {{t07_quarters[quarter=Ç1].share_Yüksek|%1}} | {{t07_quarters[quarter=Ç1].score_psi|4}} |
| Ç2 | {{t07_quarters[quarter=Ç2].n|int}} | {{t07_quarters[quarter=Ç2].roc_auc|4}} | {{t07_quarters[quarter=Ç2].default_rate|%1}} | {{t07_quarters[quarter=Ç2].share_Yüksek|%1}} | {{t07_quarters[quarter=Ç2].score_psi|4}} |
| Ç3 | {{t07_quarters[quarter=Ç3].n|int}} | {{t07_quarters[quarter=Ç3].roc_auc|4}} | {{t07_quarters[quarter=Ç3].default_rate|%1}} | {{t07_quarters[quarter=Ç3].share_Yüksek|%1}} | {{t07_quarters[quarter=Ç3].score_psi|4}} |
| Ç4 | {{t07_quarters[quarter=Ç4].n|int}} | {{t07_quarters[quarter=Ç4].roc_auc|4}} | {{t07_quarters[quarter=Ç4].default_rate|%1}} | {{t07_quarters[quarter=Ç4].share_Yüksek|%1}} | {{t07_quarters[quarter=Ç4].score_psi|4}} |

Skor PSI'ının referansı 2014'ün ilk çeyreğidir (T7.2 kutuları).

### 5.10 H6 ve H7  *(Dila, Furkan — bu iskeletin yer tutucu düzeni dışında; kendi ölçüm dosyalarından)*

### 5.11 Hedeflerin özeti
`reports/final/test/tables/t00_hypotheses.csv` (make_figures, test kipi) tablosu olduğu gibi alınır.

### 5.12 Bulguların yorumu

**H2 — Kollar.** Ana modelin %95 aralığının alt ucu ({{t01_model_arms[model=main].roc_auc_ci_low|4}}), 13 girdili
LightGBM kolunun üst ucunun ({{t01_model_arms[model=lgbm_unweighted].roc_auc_ci_high|4}}) üstündedir. Aynı 13 girdiyle
ise ağaç modeli lojistik regresyondan belirgin biçimde ayrılmaz: iki kolun aralıkları örtüşür
([{{t01_model_arms[model=lr].roc_auc_ci_low|4}}; {{t01_model_arms[model=lr].roc_auc_ci_high|4}}] ve
[{{t01_model_arms[model=lgbm_unweighted].roc_auc_ci_low|4}}; {{t01_model_arms[model=lgbm_unweighted].roc_auc_ci_high|4}}];
kollar arasında eşli fark hesaplanmamıştır). Ayırt etme gücündeki kazancın büyük bölümü model türünden değil, 20 büro
alanından gelmektedir. Doğrulamada da aynı tablo görülmüştü (Bölüm 4.3).

**H3 — Hedef karşılanmadı.** Ana modelin test ROC-AUC'si {{results.hypotheses.H3.roc_auc|4}}; aralığın üst ucu
({{results.hypotheses.H3.ci.1|4}}) da 0,70'in altındadır. Hedef geriye dönük değiştirilmez. Test değeri doğrulama B'deki
provadan ({{prova:t01_model_arms[model=main].roc_auc|4}}) düşük değildir; yani hedefin kaçırılması 2015'te bir bozulmadan
kaynaklanmıyor. Karşılaştırma için Lending Club'ın kendi notu aynı kredilerde {{t04_grade_compare[metric=roc_auc].grade|4}}
ROC-AUC vermiştir. Başvuru anındaki bilgilerle 0,70'e ulaşmak bu veride kurumun kendi notu için de mümkün olmamıştır
(Bölüm 7.2).

**H4 — Hipotez desteklendi.** Önceden yazılmış kuralın üç koşulu da sağlanmıştır: ROC-AUC farkının alt ucu
{{t04_grade_compare[metric=roc_auc].ci_low|+4}}, net kâr farkının alt ucu {{t04_grade_compare[metric=net_profit].ci_low|+2}} $
ve DeLong tek yönlü p = {{t04_grade_compare[metric=roc_auc].delong_p_one_sided|sci}}. Yeniden örnekleme ve DeLong
aralıkları birbirine çok yakındır. Farklar doğrulama B provasından küçüktür (ROC-AUC
{{prova:t04_grade_compare[metric=roc_auc].diff|+4}}, net kâr {{prova:t04_grade_compare[metric=net_profit].diff|+2}} $).
Eşikler B'de seçildiği için bu beklenen bir durumdur. KS farkının aralığı
([{{t04_grade_compare[metric=ks].ci_low|+4}}; {{t04_grade_compare[metric=ks].ci_high|+4}}]) sıfırı içerir. KS karara
girmez ama kurum notuyla en büyük ayrımın aynı düzeyde olduğunu gösterir. Modelin üstünlüğü bütün skor aralığındaki
sıralamadan ve red kararındaki kârdan gelmektedir.

**H5 — Sağlandı, ancak Düşük grup sınırı aşıldı.** Yüksek / Düşük oranı {{results.hypotheses.H5.ratio|2}} ve aralığın alt
ucu ({{results.hypotheses.H5.ci.0|2}}) 3'ün üstündedir. Buna karşılık Düşük grubun batık oranı
({{t06_risk_groups[group=Düşük].observed_default_rate|%2}}), eşik seçilirken konan %7 sınırının üstündedir (B provasında
{{prova:t06_risk_groups[group=Düşük].observed_default_rate|%2}}). Dört çeyreğin hepsinde de sınırın üstündedir
({{t07_quarters[quarter=Ç1].default_rate_Düşük|%2}}, {{t07_quarters[quarter=Ç2].default_rate_Düşük|%2}},
{{t07_quarters[quarter=Ç3].default_rate_Düşük|%2}}, {{t07_quarters[quarter=Ç4].default_rate_Düşük|%2}}). Bu, model
kartındaki 6. sınırlılığın (doğrulama Ç4'te görülen aşım) testte doğrulanmasıdır. Eşik değiştirilmemiştir.

**Kalibrasyon — model riski düşük tahmin ediyor.** Test, kalibratör için tamamen dış veridir. 2015'in gözlenen batık oranı
({{t02_calibration.positive_rate|%2}}) ortalama tahminin ({{t02_calibration.mean_pred|%2}}) üstündedir; fark
{{results.hypotheses.calibration.mean_pred_minus_observed|pp2}}. Fark her çeyrekte aynı yöndedir
({{t07_quarters[quarter=Ç1].calibration_gap|pp1}}, {{t07_quarters[quarter=Ç2].calibration_gap|pp1}},
{{t07_quarters[quarter=Ç3].calibration_gap|pp1}}, {{t07_quarters[quarter=Ç4].calibration_gap|pp1}}). ECE
{{t02_calibration.ece|4}} ile B provasının ({{prova:t02_calibration.ece|4}}) üstündedir. Batık oranının 2014'ten 2015'e
yükselmesi beklenen kaymadır (model kartı, sınırlılık 4). Sıralama ve gruplar bundan etkilenmez, ancak gösterilen
olasılıklar ortalamada iyimserdir.

**H8 — Red politikası testte kâr getirdi.** Model politikası tümünü kabul etmeye göre 1.000 $ başına
{{t10_monetary_diffs[comparison=model_minus_accept_all,lgd_basis=assumed].diff_per_1000|+2}} $ kazandırmıştır
(gerçekleşen kayıpla {{t10_monetary_diffs[comparison=model_minus_accept_all,lgd_basis=realized].diff_per_1000|+2}} $).
İki aralık da sıfırın üstündedir. Doğrulama A'da (eşik seçimine girmeyen yarı) bu fark sıfırdan ayırt edilemiyordu
(model kartı, sınırlılık 5); testte ise açıkça pozitiftir. Aynı red oranında kurum notuna göre fark
{{t10_monetary_diffs[comparison=model_minus_grade,lgd_basis=assumed].diff_per_1000|+2}} $ / 1.000 $ olmuştur. Bu tutarlar fonlama
maliyeti, işletme gideri ve paranın zaman değeri olmadan hesaplanmıştır.

**Yüksek grup duyarlılığı.** Yüksek gruba düşen batık kredilerin payı
{{results.hypotheses.reported_metrics.high_recall|%1}} olmuştur. Red oranı {{t09_monetary_policies[policy=model].reject_rate|%1}} ile sınırlı tutulduğu için batıkların çoğu
Orta ve Düşük gruplarda kalır. Model bir sıralama ve önceliklendirme aracıdır; batıkların çoğunu tek başına ayıklamaz.

**Çeyrekler.** 2015 çeyreklerinde ROC-AUC sırasıyla {{t07_quarters[quarter=Ç1].roc_auc|4}}, {{t07_quarters[quarter=Ç2].roc_auc|4}},
{{t07_quarters[quarter=Ç3].roc_auc|4}} ve {{t07_quarters[quarter=Ç4].roc_auc|4}} olmuş; zaman içinde düşüş görülmemiştir. Skor
PSI'ı her çeyrekte 0,10 uyarı sınırının çok altındadır (en çok Ç1'de {{t07_quarters[quarter=Ç1].score_psi|4}}). Skor
dağılımı kaymamış, kayan şey temel batık oranıdır (yukarıdaki kalibrasyon farkı).

## 7. Tartışma ve sınırlılıklar *(Tunahan'ın kısmı: model)*

### 7.1 Hedeflerin değerlendirmesi
| Hedef | Sonuç | Kanıt |
|---|---|---|
| H1 Sızıntısız veri | Sağlandı (yöntem): beyaz liste ve her eğitimde sızıntı denetimi | Yöntem 3.3 |
| H2 İki model kolu | Yapıldı: üç kol aynı 2015 verisinde | 5.2, Şekil 1 |
| H3 ROC-AUC ≥ 0,70 | {{results.hypotheses.H3.met|karar}} ({{results.hypotheses.H3.roc_auc|4}}) | 5.3 |
| H4 Kurum notundan üstün (hipotez) | {{results.hypotheses.H4.supported|destek}} | 5.4, Şekil 3 |
| H5 Yüksek / Düşük ≥ 3 | {{results.hypotheses.H5.met|karar}} ({{results.hypotheses.H5.ratio|2}}) | 5.5, Şekil 4 |
| H6 Gerekçeler | *(Dila)* | — |
| H7 Web uygulaması | *(Dila, Furkan)* | — |
| H8 Parasal etki | Hesaplandı: model − tümünü kabul {{t10_monetary_diffs[comparison=model_minus_accept_all,lgd_basis=assumed].diff_per_1000|+2}} $ / 1.000 $ | 5.7, Şekil 6–7 |

### 7.2 Karşılanmayan hedef: H3
0,70 hedefi proje başında, veriye bakılmadan konmuştu. Testte ana modelin ROC-AUC değeri {{results.hypotheses.H3.roc_auc|4}} olmuştur.
Olası nedenler:
- Model yalnızca başvuru anında bilinen bilgileri kullanır. Kurumun kendi notu bile aynı kredilerde
  ROC-AUC = {{t04_grade_compare[metric=roc_auc].grade|4}} düzeyinde kalmıştır.
- Veri yalnızca onaylanmış kredileri içerir. Kurumun eleme sonrası kalan, birbirine daha benzer başvurular arasında
  sıralama yapmak daha zordur.
- Doğrulamada denenen hiperparametre araması anlamlı kazanç getirmemiştir. Ayırt etme gücündeki en büyük artış büro
  alanlarından gelmiş, o da hedefe yetmemiştir (Yöntem 4.2–4.3).
Hedef geriye dönük değiştirilmez; bu sonuç olduğu gibi raporlanır.

### 7.3 Model sınırlılıkları
Model kartının 10. bölümündeki dokuz sınırlılık geçerlidir (`docs/model_karti.md`). Test bunlardan ikisini doğrudan
doğrulamıştır:
- Düşük grup kuralının aşılması (sınırlılık 6). Bkz. 5.12, H5.
- Zaman içinde batık oranının kaymasıyla olasılıkların düşük kalması (sınırlılık 4). Bkz. 5.12, kalibrasyon.

Alt grup zayıflıkları (küçük işletme kredilerinde düşük ayırt etme gücü ve H5'in sağlanmaması; taşınma amaçlı
kredilerde riskin düşük tahmini) yalnızca doğrulamada ölçülmüştür. Test açılış planı alt grup analizini içermediği
için testte yinelenmemiştir. Adalet ölçümü veride korunan özellik olmadığından yapılamamıştır.

### 7.4 Gelecek çalışmalar
Bu öneriler test sonucuna göre modeli değiştirmek için değil, sonraki bir sürüm için yazılmıştır:
- Kalibratörün daha yakın tarihli veriyle düzenli yenilenmesi ve skor ile batık oranının birlikte izlenmesi.
- Düşük grup eşiğinin taban orandaki kaymaya duyarlı bir kuralla seçilmesi.
- Kayıp oranının kredi bazında modellenmesi.
- Red çıkarımı.
- Alt gruplara özgü kalibrasyonun ayrı bir dış kümede denenmesi.
- Korunan özellikleri içeren bir veriyle adalet ölçümü.
