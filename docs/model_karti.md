# KrediLens model kartı

> Bu dosya `python -m src.models.calibrate` tarafından üretilir; elle düzenlemeyin. Tüm sayıların kaynağı
> `reports/calibration_metrics.json` ve `reports/gbm_metrics.json` dosyalarıdır.
> Son üretim: 2026-12-05 · git commit `c2f73b6943ffcfb3c6bc13e245134d72f5e27861`

## 1. Özet
| Alan | Değer |
|---|---|
| Model sürümü (dosya adı) | `lgbm_unweighted_platt` |
| Model dosyası | `models/artifacts/lgbm_unweighted_platt.joblib` (git'e girmez) |
| SHA-256 | `f3fda60894e6190f0e1b9ea5304c2e9296da4c9c9c749d2c734987d6d96b9573` |
| Temel model | `lgbm_unweighted` (T4.1) |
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

Girdiler (`src/data/leakage.py` FEATURE_COLS): `loan_amnt`, `annual_inc`, `dti`, `emp_length`, `home_ownership`, `purpose`, `fico_range_low`, `fico_range_high`, `open_acc`, `delinq_2yrs`, `revol_util`, `inq_last_6mths`, `earliest_cr_line`.
`grade`, `sub_grade`, `int_rate`, `installment` ve kredi sonrası sütunlar modele girmez.

## 4. Model
- Ön işleme: T3.1 hattı (`src/models/preprocessing.py`), ölçekleme kapalı; parametreler yalnızca eğitimden.
- Sınıflandırıcı: `lgbm_unweighted`, sabit parametreler (learning_rate=0.05, num_leaves=31, min_child_samples=100, subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0); ağaç sayısı 211 (A'da erken durdurma).
- Temel model, T4.1'de dört ağaç modeli arasından **doğrulama B ROC-AUC'sine göre** aday seçilmiştir; B bu
  açıdan seçime bir kez girmiştir.
- T5.1 Optuna araması (model başına 10 deneme; `reports/tuning/tuning_summary.json`) koşuldu. B ROC-AUC farkları: `xgb_tuned` − T4.1 karşılığı -0,0003 [-0,0013; 0,0008]; `lgbm_tuned` − T4.1 karşılığı 0,0001 [-0,0009; 0,0011]. Kural (ayarlı model ancak %95 alt uç > 0 ise geçer) sonucu ana model: `lgbm_unweighted` (değişmedi). Kaynak: `reports/tuned_metrics.json`.

## 5. Kalibrasyon sonuçları (doğrulama B, 90.615 kayıt)
| Olasılık | ROC-AUC | KS | Brier | Log kayıp | ECE (eşit genişlik) | ECE (eşit sayı) | Ort. tahmin |
|---|---|---|---|---|---|---|---|
| Ham (kalibrasyonsuz) | 0,6582 | 0,2295 | 0,11680 | 0,38830 | 0,0096 | 0,0096 | 0,1317 |
| Platt (A'da uydurulmuş) | 0,6582 | 0,2295 | 0,11677 | 0,38814 | 0,0075 | 0,0082 | 0,1338 |
| İzotonik (A'da uydurulmuş) | 0,6578 | 0,2284 | 0,11679 | 0,38920 | 0,0075 | 0,0077 | 0,1338 |

Gözlenen batık oranı (B): %14,13.

Eşli yeniden örnekleme (1000 örneklem) ile B'de farklar, fark [%95 aralık]:
- Brier, Platt − ham: -0,000028 [-0,000045; -0,000012]
- Brier, izotonik − ham: -0,000003 [-0,000051; 0,000043]
- Brier, Platt − izotonik: -0,000025 [-0,000063; 0,000016]
- Log kayıp, Platt − ham: -0,000160 [-0,000242; -0,000077]
- ECE (eşit genişlik), Platt − ham: -0,0022 [-0,0025; -0,0010]

Seçim kuralı: B'de Brier'i en düşük kalibratör (eşitlikte log kayıp) → **Platt (A'da uydurulmuş)**.
Güvenilirlik eğrisi: `reports/figures/reliability.png`.

## 6. Sınırlamalar ve notlar
- Kalibratör yalnızca doğrulama A'da uydurulmuştur; B, eşik seçimi (T5.3) ve kararlılık (T7.1) için dış veri olarak kalır.
- Zaman kayması: batık oranı A'da %13,22, B'de %14,13. A'da uydurulan kalibratörün B'deki ortalama tahmini 0,1338; gözlenen orana oranı 0,947. 2015 test kümesinde benzer bir kayma beklenmelidir.
- Platt dönüşümü tekdüze olduğundan ROC-AUC ve KS'yi değiştirmez; izotonik basamaklı olduğundan bağlar nedeniyle ROC-AUC'de çok küçük sapma olabilir.
- Ağırlıksız model olasılıkları zaten gerçek batık oranına yakın ürettiği için kalibrasyonun etkisi küçüktür; farkların güven aralıkları Bölüm 5'tedir.
- Gerekçeler (SHAP) arka uçta kalibratörün içindeki ham ağaç modelinden, log-oran ölçeğinde hesaplanır.
- Eşikler bu sürümde yoktur; arka uç model kartında eşik bulamazsa geçici eşiklerle çalışır.
- ECE farkının yeniden örnekleme aralığı yaklaşıktır: ECE kutulamaya dayalı, yanlı bir ölçüttür.
- Platt (A'da uydurulmuş) ile İzotonik (A'da uydurulmuş) arasındaki Brier farkının %95 aralığı sıfırı içerir; iki yöntem B'de istatistiksel olarak ayırt edilemez. Seçim önceden konan kurala (en düşük Brier) göre yapılmıştır.
- Seçilen kalibratörün hama göre Brier kazancı istatistiksel olarak anlamlıdır ancak büyüklüğü çok küçüktür (-0,000028; ham Brier 0,11680).

## 7. Yazılım sürümleri
Model bu sürümlerle kaydedildi; joblib dosyası sürüme duyarlıdır, arka uçta aynı sürümler kullanılmalıdır:
scikit-learn 1.9.1, LightGBM 4.7.0, XGBoost 3.4.1, pandas 3.1.2,
NumPy 2.5.5, joblib 1.6.0.
