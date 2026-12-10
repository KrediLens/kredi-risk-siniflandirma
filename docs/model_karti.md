# KrediLens model kartı

> Bu dosya `python -m src.models.calibrate` tarafından üretilir; elle düzenlemeyin. Tüm sayıların kaynağı
> `reports/calibration_metrics.json` ve temel modelin ölçüt dosyasıdır (`reports/bureau_metrics.json`).
> Son üretim: 2026-12-05 · git commit `b72876cf23145415692643ea8a2871549bb89ae5`

## 1. Özet
| Alan | Değer |
|---|---|
| Model sürümü (dosya adı) | `lgbm_bureau20_platt` |
| Model dosyası | `models/artifacts/lgbm_bureau20_platt.joblib` (git'e girmez) |
| SHA-256 | `1ee6396a42f9c56f71077a1dac080e9d2f5de9343a3de3beb7ad1a469139eb8c` |
| Temel model | `lgbm_bureau20` (T5.2) |
| Kalibrasyon | Platt (A'da uydurulmuş); uydurma kümesi: doğrulama A (Oca–Haz 2014) |
| Risk eşikleri | Düşük < 0,1075 ≤ Orta < 0,2643 ≤ Yüksek (T5.3, Bölüm 8) |
| Test kümesi | Açıldı (2026-12-10, tek çalıştırma, 283.026 kayıt); sonuçlar `reports/test/`, yorum `docs/final_rapor_sonuclar.md` |
| Kart sürümü | 3 (T8.2: amaçlanan kullanım ve sınırlılıklar; T9: test sonuçları eklendi, Bölüm 10) |

## 2. Amaç ve kapsam
Lending Club 36 aylık kredi başvurularında, yalnızca başvuru anında bilinen bilgilerle batık (Charged Off)
olasılığı üretir. Çıktı kalibre olasılıktır; Düşük / Orta / Yüksek risk grupları T5.3'te seçilen eşiklerle
bu olasılıktan türetilir (Bölüm 8). Çıktı bir risk değerlendirmesidir, karar değildir; kullanım sınırları Bölüm 10'dadır. Ders projesidir; gerçek kredi kararında kullanılmak üzere doğrulanmamıştır.

## 3. Veri
| Küme | Dönem | Kayıt | Batık oranı | Kullanım |
|---|---|---|---|---|
| Eğitim | 2007–2013 | 172.988 | %12,43 | ön işleme ve model uydurma |
| Doğrulama A | Oca–Haz 2014 | 71.955 | %13,22 | erken durdurma, kalibratör uydurma |
| Doğrulama B | Tem–Ara 2014 | 90.615 | %14,13 | kalibrasyon değerlendirme ve seçimi |
| Test | 2015 | — | — | kilitli (dönem sonu, T8.1) |

Girdiler (33 ham sütun, modelin ön işleme adımından okunur; ayrıca hesap yaşı için `issue_d`):
`loan_amnt`, `annual_inc`, `dti`, `emp_length`, `home_ownership`, `purpose`, `fico_range_low`, `fico_range_high`, `open_acc`, `delinq_2yrs`, `revol_util`, `inq_last_6mths`, `earliest_cr_line`, `acc_open_past_24mths`, `bc_open_to_buy`, `mths_since_recent_bc`, `total_bc_limit`, `revol_bal`, `bc_util`, `avg_cur_bal`, `mo_sin_old_il_acct`, `tot_hi_cred_lim`, `mths_since_recent_inq`, `mo_sin_old_rev_tl_op`, `num_tl_op_past_12m`, `total_acc`, `num_il_tl`, `mo_sin_rcnt_tl`, `total_rev_hi_lim`, `total_bal_ex_mort`, `total_il_high_credit_limit`, `percent_bc_gt_75`, `mths_since_last_delinq`.
`grade`, `sub_grade`, `int_rate`, `installment` ve kredi sonrası sütunlar modele girmez.

## 4. Model
- Ön işleme: T3.1 hattı (`src/models/preprocessing.py`), ölçekleme kapalı; parametreler yalnızca eğitimden. Büro alanları (20): eğitim medyanıyla doldurma + eksiklik göstergesi; 2012 ortasından önceki eğitim kredilerinde bu alanlar kayıtlı değildir.
- Sınıflandırıcı: `lgbm_bureau20`, T4.1 sabit parametreler (learning_rate=0.05, num_leaves=31, min_child_samples=100, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0); ağaç sayısı 218 (A'da erken durdurma).
- LightGBM ağırlıksız yapı, T4.1'de dört ağaç modeli arasından **doğrulama B ROC-AUC'sine göre** aday
  seçilmiştir; B bu açıdan seçime girmiştir.
- T5.1 Optuna araması (model başına 10 deneme; `reports/tuning/tuning_summary.json`) koşuldu. B ROC-AUC farkları: `xgb_tuned` − T4.1 karşılığı -0,0003 [-0,0013; 0,0008]; `lgbm_tuned` − T4.1 karşılığı 0,0001 [-0,0009; 0,0011]. Kural (ayarlı model ancak %95 alt uç > 0 ise geçer) sonucu ana model: `lgbm_unweighted` (değişmedi). Kaynak: `reports/tuned_metrics.json`.
- T5.2: büro alanları eklenmiş model ile önceki ana model (`lgbm_unweighted`, 13 değişken) B'de eşli yeniden örneklemeyle karşılaştırıldı: ROC-AUC farkı 0,0226 [0,0198; 0,0254]. Kural (%95 alt uç > 0) sonucu ana model: `lgbm_bureau20`. Değişken kümesi A'da seçilip B'de teyit edildi (`reports/features/feature_decision.json`). Kaynak: `reports/bureau_metrics.json`.

## 5. Kalibrasyon sonuçları (doğrulama B, 90.615 kayıt)
| Olasılık | ROC-AUC | KS | Brier | Log kayıp | ECE (eşit genişlik) | ECE (eşit sayı) | Ort. tahmin |
|---|---|---|---|---|---|---|---|
| Ham (kalibrasyonsuz) | 0,6808 | 0,2621 | 0,11529 | 0,38217 | 0,0082 | 0,0084 | 0,1349 |
| Platt (A'da uydurulmuş) | 0,6808 | 0,2621 | 0,11524 | 0,38199 | 0,0051 | 0,0064 | 0,1376 |
| İzotonik (A'da uydurulmuş) | 0,6804 | 0,2608 | 0,11531 | 0,38494 | 0,0041 | 0,0051 | 0,1374 |

Gözlenen batık oranı (B): %14,13.

Eşli yeniden örnekleme (1000 örneklem) ile B'de farklar, fark [%95 aralık]:
- Brier, Platt − ham: -0,000049 [-0,000066; -0,000033]
- Brier, izotonik − ham: 0,000019 [-0,000054; 0,000090]
- Brier, Platt − izotonik: -0,000067 [-0,000131; -0,000002]
- Log kayıp, Platt − ham: -0,000178 [-0,000260; -0,000097]
- ECE (eşit genişlik), Platt − ham: -0,0031 [-0,0034; -0,0011]

Seçim kuralı: B'de Brier'i en düşük kalibratör (eşitlikte log kayıp) → **Platt (A'da uydurulmuş)**.
Güvenilirlik eğrisi: `reports/figures/reliability.png`.

## 6. Sınırlamalar ve notlar
- Kalibratör yalnızca doğrulama A'da uydurulmuştur; B, eşik seçimi (T5.3) ve kararlılık (T7.1) için dış veri olarak kalır.
- Zaman kayması: batık oranı A'da %13,22, B'de %14,13. A'da uydurulan kalibratörün B'deki ortalama tahmini 0,1376; gözlenen orana oranı 0,974. 2015 test kümesinde benzer bir kayma beklenmelidir.
- Platt dönüşümü tekdüze olduğundan ROC-AUC ve KS'yi değiştirmez; izotonik basamaklı olduğundan bağlar nedeniyle ROC-AUC'de çok küçük sapma olabilir.
- Ağırlıksız model olasılıkları zaten gerçek batık oranına yakın ürettiği için kalibrasyonun etkisi küçüktür; farkların güven aralıkları Bölüm 5'tedir.
- Gerekçeler (SHAP) arka uçta kalibratörün içindeki ham ağaç modelinden, log-oran ölçeğinde hesaplanır.
- Eşikler T5.3'te doğrulama B'de seçildi (Bölüm 8); `model_card.json` içindeki `thresholds` anahtarından okunur.
- ECE farkının yeniden örnekleme aralığı yaklaşıktır: ECE kutulamaya dayalı, yanlı bir ölçüttür.
- Seçilen kalibratörün hama göre Brier kazancı istatistiksel olarak anlamlıdır ancak büyüklüğü çok küçüktür (-0,000049; ham Brier 0,11529).

## 7. Yazılım sürümleri
Model bu sürümlerle kaydedildi; joblib dosyası sürüme duyarlıdır, arka uçta aynı sürümler kullanılmalıdır:
scikit-learn 1.9.1, LightGBM 4.7.0, XGBoost 3.4.1, pandas 3.1.2,
NumPy 2.5.5, joblib 1.6.0.

<!-- T5.3 başlangıç -->
## 8. Risk eşikleri ve net kâr (T5.3)
> Bu bölüm `python -m src.evaluation.profit` tarafından eklenir (kaynak: `reports/profit_metrics.json`).
> Kalibrasyon yeniden çalıştırılırsa bu betik de yeniden çalıştırılmalıdır. Son üretim: 2026-12-07.

| Eşik | Değer | Kural (doğrulama B, Tem–Ara 2014) |
|---|---|---|
| Düşük | 0,1075 | Düşük grubun (p < eşik) batık oranı %7'nin altında kalan en büyük değer |
| Yüksek | 0,2643 | Net kârı en yüksek yapan değer (p ≥ eşik → Yüksek, red) |

Net kâr: kabul edilen sağlam kredilerin gerçekleşen geliri (toplam ödeme − anapara) − kabul edilen batık
kredilerin kaybı (kayıp oranı × anapara), 1.000 $ anapara başına. Kayıp oranı, eğitimdeki batık kredilerde
gerçekleşen anapara kaybıdır (geri alınmayan anapara − tahsilat + masraf; batık kredilerin ödediği faiz gelir
sayılmaz): 0,5212 (doğrulama B'de gerçekleşen: 0,5077).
Seçilen eşikte B'de net kâr 59,91 $ (hiç red yapılmazsa
58,71 $); red oranı %7,4.

| Grup | Kredi | Pay | Gözlenen batık oranı | Ort. kalibre olasılık | Anapara payı |
|---|---|---|---|---|---|
| Düşük | 37.918 | %41,8 | %7,00 | 0,0698 | %45,6 |
| Orta | 45.949 | %50,7 | %17,49 | 0,1670 | %47,5 |
| Yüksek | 6.748 | %7,4 | %31,25 | 0,3186 | %6,9 |

- H5 provası (B): Yüksek / Düşük batık oranı = 4,47 (gerekli ≥ 3) →
  sağlandı. Asıl sınama test kümesinde (T8.1).
- Kurum notu, aynı red oranında (%7,4): net kâr model 59,91 $,
  not 57,10 $; kabul edilenlerde batık oranı model %12,75,
  not %13,02. Nokta tahminidir; güven aralıkları T6.1'de.
- Şekiller: `reports/figures/profit_curve.png`, `reports/figures/risk_groups.png`.
<!-- T5.3 bitiş -->

<!-- T6.2 başlangıç -->
## 9. Dondurma (T6.2)
> Bu bölüm `python -m src.evaluation.freeze` tarafından yazılır. Kaynak: `reports/freeze/freeze_manifest.json`.

| Alan | Değer |
|---|---|
| Dondurma zamanı | 2026-12-10T13:59:44+03:00 |
| Manifesto SHA-256 | `66c24bbaf22e31789e992f5d2b208ea3993f015aab500438e06816447f696644` |
| Model dosyası SHA-256 | `1ee6396a42f9c56f71077a1dac080e9d2f5de9343a3de3beb7ad1a469139eb8c` |
| Eşikler | düşük 0,1075, yüksek 0,2643 |
| LGD varsayımı | 0.5212 (eğitim; anapara kaybı) |
| Önerilen git etiketi | `model-v1-frozen` (manifestoyu içeren commit'e) |

- Manifesto; model, protokol kodu (13 dosya) ve veri dosyalarının (5)
  özetlerini tutar. Kilitli test dosyası açılmadı; yalnızca boyutu ve değişiklik zamanı kaydedildi.
- Test açılışından önce `python -m src.evaluation.freeze --verify` uyuşmalıdır (docs/test_acilis_plani.md).
- Yeniden dondurma sayısı: 1 (gerekçeler manifestoda).
<!-- T6.2 bitiş -->

<!-- T8.2 başlangıç -->
## 10. Amaçlanan kullanım, kullanım dışı durumlar ve sınırlılıklar (T8.2)
> Bu bölüm `python -m src.evaluation.model_card_limits` tarafından üretilir (kart sürümü 3,
> 2026-12-10); sayılar maddelerde belirtilen ölçüt dosyalarından okunur. Model dosyası değişmedi.

### 10.1 Amaçlanan kullanım
- Lending Club platformunda 36 ay vadeli bireysel kredi başvurusunun batık (Charged Off) olasılığını yalnızca başvuru anında bilinen 33 girdiyle tahmin eden ve başvuruyu Düşük / Orta / Yüksek risk grubuna ayıran bir risk değerlendirme aracıdır.
- Çıktı bir karar değil, risk değerlendirmesidir: kredi uzmanının kararına girdi olarak kullanılmak üzere tasarlanmıştır; onay ya da red kararını tek başına vermez.
- Ders projesidir; gerçek kredi kararında kullanılmak üzere doğrulanmamış ve denetlenmemiştir.

### 10.2 Kullanım dışı durumlar
- Otomatik onay / red: risk grubu, insan incelemesi olmadan tek başına karar olarak kullanılmamalıdır.
- Reddedilmiş başvurular: model yalnızca onaylanıp sonuçlanmış kredilerden öğrendi; reddedilen başvuru kitlesindeki davranışı bilinmiyor (red çıkarımı yapılmadı).
- 60 ay vadeli krediler, sonuçlanmamış (Current, gecikmede) krediler ve Lending Club dışındaki kurumlar ya da ürünler (ticari kredi, konut kredisi, kredi kartı limiti).
- 2007–2015 dışındaki dönemler ve ABD dışındaki başvurular.
- Faiz ya da fiyat belirleme: model kurum notunu ve faiz oranını girdi olarak kullanmaz; fiyatlama için değerlendirilmedi.
- Korunan gruplar arasında adalet güvencesi gerektiren kullanım: adalet ölçümü yapılamadı (bkz. sınırlılıklar).

### 10.3 Sınırlılıklar
1. **Veri kapsamı ve seçilim yanlılığı.** Model yalnızca Lending Club'ın onayladığı, 36 ay vadeli ve sonucu kesinleşmiş (Fully Paid / Charged Off) kredilerden öğrendi (ham dosyada 2.260.701 kayıt; 36 ay vadeli 1.609.754; 2007–2015 621.169; sonucu kesinleşmiş 618.584). Eğitim 172.988 kayıt (2007–2013), doğrulama 162.570 kayıt (2014). Reddedilen başvurular veride yok; tahminler başvuran kitlenin tamamına genellenemez. Veri yalnızca ABD'dendir. *Kaynak: `reports/eda_summary.json`.*
2. **Ayırt etme gücü sınırlı.** Doğrulama B'de (Tem–Ara 2014) ana modelin ROC-AUC'si 0,6808 [0,6761; 0,6852]; dönem hedefi 0,70 (H3). 2015 test kümesinde ROC-AUC 0,6842 [0,6816; 0,6869]: H3 hedefi karşılanmadı. *Kaynak: `reports/bureau_metrics.json`, `reports/test/test_results.json`.*
3. **Alt gruplarda zayıflık (T8.1, doğrulama 2014).** %95 aralığı 2014 genelinin altında kalan alt gruplar (ROC-AUC): small_business 0,597 [0,565; 0,629]; medical 0,635 [0,603; 0,667]; < 48.000 $ 0,648 [0,641; 0,653]; other 0,651 [0,635; 0,667]; < 8.000 $ 0,667 [0,660; 0,673]; 48.000 $ – 75.000 $ 0,668 [0,661; 0,675]; debt_consolidation 0,674 [0,669; 0,678]. H5 (Yüksek/Düşük ≥ 3) sağlanmayan alt grup: small_business: Yüksek/Düşük 2,32 [1,59; 3,99], Düşük grubun batık oranı %12,8. Ortalama tahminin gözlenen oranın %95 aralığı dışında kaldığı 6 alt grup var; büyükleri (tahmin − gözlenen): moving −5,6 puan (tahmin %15,6, gözlenen %21,3); medical −1,8 puan (tahmin %15,2, gözlenen %17,0); other +1,4 puan (tahmin %16,7, gözlenen %15,3); küçükleri: ≥ 75.000 $ −0,6 puan, ≥ 14.000 $ −0,5 puan, debt_consolidation −0,3 puan (büyük örneklemde anlamlı, pratikte küçük). Zayıflıklar düzeltilmedi (gruba özel kalibrasyon yok). Alt gruplar aynı kayıtları paylaştığı için aralık karşılaştırması bağımsız sınama değildir; Ocak–Haziran 2014 kalibratörün uydurulduğu kısımdır. *Kaynak: `reports/tables/subgroup.csv`.*
4. **Zamanla aşınma (T7.1, T7.2).** 2014 çeyreklerinde ROC-AUC 0,6741–0,6824 arasında kaldı, ancak Yüksek grubun payı Ç1'de %5,6 iken Ç4'te %8,2, genel batık oranı %12,9 → %14,5 ve ortalama tahmin − gözlenen +0,3 puan → −0,4 puan. Skor PSI'ı Ç4'te 0,0148 (0,10 sınırının altında). 17 büro alanının eksiklik oranı eğitimde %20–%33 iken 2014'te en çok %9,5; bu alanlarda PSI eksiklik kaymasından 0,10'u aşıyor (eksikler dışarıda bırakılınca en yüksek çeyrek PSI'ı feat_fico_mean 0,099). Kullanımda skor ve değişken PSI'ı izlenmeli, model düzenli yeniden eğitilmelidir. 2015 testinde ortalama tahmin − gözlenen batık oranı −1,36 puan (çeyreklerde −1,6 puan ile −1,0 puan arası), ECE 0,0139; skor PSI'ı en çok 0,0103. Skor dağılımı kaymadı, temel batık oranı yükseldi: olasılıklar 2015'te ortalamada düşük kaldı. *Kaynak: `reports/tables/stability_quarters.csv`, `reports/tables/psi_score.csv`, `reports/tables/psi_features.csv`, `reports/test/test_results.json`, `reports/test/t07_quarters.csv`.*
5. **Kâr ve yüksek eşik kayıp oranı varsayımına duyarlı (T7.3, T6.2).** Yüksek eşik (0,2643) doğrulama B'de, eğitimden ölçülen kayıp oranı 0,5212 varsayımıyla seçildi. Kayıp oranı 0,40 olsaydı en kârlı eşik 0,3876 (red %0,7) olur, dondurulmuş eşik tümünü kabulden 1,48 $ / 1.000 $ kötü kalırdı; 0,70 olsaydı en kârlı eşik 0,1879 (red %22,9), dondurulmuş eşiğin en iyiye uzaklığı 2,06 $ / 1.000 $. Eşik seçimine girmeyen doğrulama A'da dondurulmuş red politikası − tümünü kabul −0,50 $ [−1,15 $; +0,12 $] / 1.000 $: red politikasının kâr getirdiği gösterilemedi. Kâr hesabı 1.000 $ anapara başınadır; sağlam kredide gerçekleşen ödemeye, batık kredide varsayılan kayıp oranına dayanır; fonlama maliyeti, işletme gideri ve paranın zaman değeri hesaba katılmadı. *Kaynak: `reports/tables/threshold_sensitivity.csv`, `reports/monetary_metrics.json`.*
6. **Düşük grup kuralı her çeyrekte sağlanmıyor (T7.3).** Düşük eşik (0,1075) Düşük grubun batık oranını %7'nin altında tutacak biçimde seçildi. Kuralın sağlanmadığı çeyrek: Ç4 %7,12 [%6,77; %7,46] (aralık sınırı içerdiği için kesin aşım değil). Kural her çeyrekte ayrı uygulansaydı düşük eşik 0,1059–0,1132 olurdu. 2015 testinde Düşük grubun batık oranı %7,48; çeyreklerde %7,33–%7,76: kural testte sağlanmadı. *Kaynak: `reports/tables/low_rule_quarters.csv`, `reports/test/t06_risk_groups.csv`, `reports/test/t07_quarters.csv`.*
7. **Korunan gruplar için adalet ölçümü yapılamadı.** Veride ırk, cinsiyet, yaş, medeni durum gibi korunan özellikler yok; bu nedenle gruplar arası adalet ölçütleri (ör. eşit fırsat, demografik denklik) hesaplanamadı. Gelir, çalışma süresi, ev sahipliği ve kredi geçmişi gibi girdiler korunan özelliklerle ilişkili olabilir (vekil değişken riski); bu ilişki ölçülmedi. Eyalet bilgisi model dışında bırakıldı (T5.2 kararı). Gerçek kullanımda yasal adalet denetimi gerekir.
8. **Eğitim aralığı dışındaki girdiler (T7.4).** Doğrulamada kayıtların %3,1'inde (eğitimde %1,1) 13 temel alandan en az biri eğitim aralığının (%0,1–%99,9 dilimleri) dışında. En büyük kaynak borç/gelir oranı: eğitimde üst sınır 34,8, 2014'te kayıtların %1,54'i üstünde. Ağaç modeli aralık dışında dışdeğerleme yapmaz (en uçtaki değerle aynı skoru verir); bu tahminler daha belirsizdir ve arka uçta uyarıyla gösterilmelidir. *Kaynak: `reports/input_ranges.json`.*
9. **Doğrulama sonuçları dış veri değil.** Doğrulama 2014'ün A yarısı (Oca–Haz) erken durdurma ve kalibratör uydurma, B yarısı (Tem–Ara) eşik seçimi için kullanıldı; bu nedenle doğrulamadaki kalibrasyon ve kâr sonuçları iyimserdir. Tamamen dış veri yalnızca 2015 test kümesidir (tek seferde açıldı; sonuçlar `reports/test/`). H2 kollarının (LR ve LightGBM 13 girdi, ana model 33 girdi) farkı girdi sayısını da içerir. *Kaynak: `reports/calibration_metrics.json`, `reports/bureau_metrics.json`.*
<!-- T8.2 bitiş -->
