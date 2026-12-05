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
| Risk eşikleri | **Henüz yok** — T5.3'te net kâr eğrisinden seçilecek |
| Test kümesi | Açılmadı |

## 2. Amaç ve kapsam
Lending Club 36 aylık kredi başvurularında, yalnızca başvuru anında bilinen bilgilerle batık (Charged Off)
olasılığı üretir. Çıktı kalibre olasılıktır; Düşük / Orta / Yüksek risk grupları T5.3'te belirlenecek eşiklerle
bu olasılıktan türetilecektir. Ders projesidir; gerçek kredi kararında kullanılmak üzere doğrulanmamıştır.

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
- Eşikler bu sürümde yoktur; arka uç model kartında eşik bulamazsa geçici eşiklerle çalışır.
- ECE farkının yeniden örnekleme aralığı yaklaşıktır: ECE kutulamaya dayalı, yanlı bir ölçüttür.
- Seçilen kalibratörün hama göre Brier kazancı istatistiksel olarak anlamlıdır ancak büyüklüğü çok küçüktür (-0,000049; ham Brier 0,11529).

## 7. Yazılım sürümleri
Model bu sürümlerle kaydedildi; joblib dosyası sürüme duyarlıdır, arka uçta aynı sürümler kullanılmalıdır:
scikit-learn 1.9.1, LightGBM 4.7.0, XGBoost 3.4.1, pandas 3.1.2,
NumPy 2.5.5, joblib 1.6.0.
