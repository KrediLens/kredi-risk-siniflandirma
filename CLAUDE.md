# CLAUDE.md — KrediLens (Tunahan ÖZDİL'in çalışma alanı)

Bu dosya Claude Code içindir. Her oturumun başında tamamını oku ve buradaki kurallara uy.

---

## 0. EN ÖNEMLİ KURAL: Yalnızca Tunahan ÖZDİL'in işleri

Bu depo üç kişilik bir takım projesidir. Seni kullanan kişi **Tunahan ÖZDİL**'dir (veri ve model sorumlusu).
**Yalnızca Bölüm 4'teki görev listesinde Tunahan'a ait işleri yap.**

- Takım arkadaşlarının işlerine **dokunma**:
  - **Dila ALPAY:** arka uç (FastAPI, PostgreSQL, uç noktalar, SHAP gerekçe servisi, API sınamaları, hata günlüğü, kullanım kılavuzu), kurum notu karşılaştırmasının arka uç kısmı
  - **Furkan COŞKUN:** ön yüz (Next.js, 7 sayfa), Docker / Docker Compose, web imajı, tek komut betiği, uçtan uca sınamalar, kullanıcı denemesi
- `backend/`, `frontend/`, `docker-compose.yml`, `Dockerfile*` dosyalarını **oluşturma, değiştirme, silme**.
- Ortak görevlerde (ör. "Tunahan, Dila") **yalnızca Bölüm 4'te Tunahan'a yazılan kısmı** yap; kalanını "Dila'ya / Furkan'a kalan" diye not et ve dur.
- Bir iş kimin olduğu belli değilse ya da Tunahan'ın işi başkasının dosyasını değiştirmeyi gerektiriyorsa **yapma, sor.**

## 1. Çalışma kuralları

1. **Onay almadan dosya oluşturma, değiştirme veya komut çalıştırma.** Önce kısa bir plan göster (hangi dosyalar, ne yapılacak), onay bekle.
2. **Bir seferde tek görev.** Görev bitince sonucu özetle, Bölüm 4'te durumunu güncelle ve dur. "Sıradakine geç" denmeden sonrakine başlama.
3. **Git:** commit ve push'u yalnızca Tunahan istediğinde yap. Her görev ayrı dalda: `feature/tunahan-<kısa-ad>`.
4. **Raporlardaki sayıları hedef alma.** `docs/raporlar/` altındaki haftalık raporlarda yazan sayılar (ROC-AUC 0,673, eşikler 0,09/0,18, net kâr değerleri, grup payları vb.) **gerçek çalıştırmadan gelmemiştir.** Hafta 8–9 raporlarındaki alt grup sonuçları, yük sınaması değerleri ve **test kümesi sonuçları (ör. ROC-AUC 0,668, net etki 52,6 milyon $) da gerçek değildir; test kümesi henüz açılmadı.** Raporlardaki model ayrıntıları da güncel değildir (XGBoost, 18 değişken, eşikler 0,09/0,18): geçerli olan `models/artifacts/model_card.json` ve `reports/freeze/freeze_manifest.json`. Raporlardan yalnızca **yöntemi** al. Kodu, sayıları tutturacak biçimde ayarlama; ne çıkıyorsa onu raporla. Eşikler ve parametreler veriden seçilir.
5. Sonuçları her görevde `reports/` altına dosya olarak yaz (tablo: CSV/JSON, şekil: PNG, 150 dpi). Rapora geçecek her sayının kaynağı depodaki bir dosya olmalı.
6. Rastgelelik içeren her şeyde `random_state=42`.
7. Açıklamaları ve kod yorumlarını Türkçe yaz; kod tanımlayıcıları İngilizce olabilir.

## 2. Veri kuralları (asla çiğnenmez)

- Veri: `data/raw/accepted_2007_to_2018Q4.csv` (Kaggle, Lending Club). `python -m src.data.prepare_data --raw data/raw/accepted_2007_to_2018Q4.csv --out data` ile hazırlanır. Hazır çıktılar:
  - `data/processed/train_2007_2013.parquet` (172.988 kayıt, batık %12,43)
  - `data/processed/valid_2014.parquet` (162.570 kayıt, batık %13,73)
  - `data/locked/test_2015.parquet` (283.026 kayıt) — **KİLİTLİ**
  - `data/benchmark/grade_benchmark.parquet` (id, issue_d, grade, target) — yalnızca karşılaştırma
- **Test kümesi:** `data/locked/` altındaki hiçbir dosyayı okuyan, açan veya yükleyen kod yazma/çalıştırma. Tek istisna: Tunahan açıkça **"TEST KÜMESİNİ AÇ"** yazarsa (dönem sonu, Hafta 6'daki açılış planına göre).
- **Sızıntı:** modele yalnızca `src/data/leakage.py` içindeki `FEATURE_COLS` (ve bunlardan türetilen sütunlar) girer. Her eğitimden önce `assert_no_leakage()` çağrılır.
  - `grade, sub_grade, int_rate, installment` asla model girdisi değildir.
  - Kredi sonrası sütunlar (`total_pymnt*`, `total_rec_*`, `recoveries`, `last_fico_*`, `last_pymnt_*`, `out_prncp*`, `hardship*`, `settlement*` vb.) asla model girdisi değildir.
  - Parasal etki hesabı `int_rate`, `funded_amnt`, `total_pymnt`, `recoveries` gibi sütunlara ihtiyaç duyarsa bunlar **yalnızca** `data/benchmark/` altındaki ayrı bir değerlendirme dosyasına alınır, model kümelerine asla eklenmez. Bunun için `prepare_data.py`'yi değiştirmeden önce onay al.
  - Yeni değişken eklemek: önce `FEATURE_COLS`'a gerekçesiyle ekle, iki kontrol yap: (a) veri sözlüğüne göre başvuru anında biliniyor mu, (b) eğitim kümesinde tek başına ROC-AUC < 0,80 mi (`single_feature_auc_check`).
- **Ön işleme parametreleri** (doldurma, kırpma, seyrek kategori eşikleri, ölçekleme) **yalnızca eğitim kümesinden** öğrenilir.
- **Seçimler** (hiperparametre, eşik, kalibrasyon yöntemi, değişken kümesi) **yalnızca doğrulama kümesinde (2014)** yapılır.
- Doğrulama içi bölme gerektiğinde zamana göre: **A = Ocak–Haziran 2014**, **B = Temmuz–Aralık 2014**.

## 3. Proje özeti

Kredi başvurularını başvuru anındaki bilgilerle Düşük / Orta / Yüksek risk grubuna ayıran sistem.
- Hedef: `target` (Fully Paid = 0, Charged Off = 1)
- Modeller: Lojistik Regresyon (temel çizgi), XGBoost ve LightGBM (ana model)
- Ölçütler: ROC-AUC, KS, Yüksek risk duyarlılığı (recall), Brier, ECE; fark güven aralıkları 1.000 yeniden örneklemeyle
- Dönem hedefleri: **H3:** test ROC-AUC ≥ 0,70 · **H4 (hipotez):** model, aynı red oranında kurum A–G notundan daha yüksek ayırt etme gücü ve net kâr sağlar · **H5:** Yüksek grubun batık oranı Düşük grubunkinin en az 3 katı
- Kütüphaneler: pandas, pyarrow, scikit-learn, xgboost, lightgbm, optuna, shap, matplotlib

### Değişken dönüşümleri (Hafta 2 raporu, Bölüm 2.3)
| Değişken | Sütun | Dönüşüm |
|---|---|---|
| Kredi tutarı | loan_amnt | doğrudan |
| Yıllık gelir | annual_inc | log; %99 üstü kırpılır (eşik eğitimden) |
| Borç/gelir | dti | doğrudan |
| Çalışma süresi | emp_length | "< 1 year"→0, "10+ years"→10, eksik → ayrı gösterge |
| Ev sahipliği | home_ownership | NONE/ANY → OTHER; one-hot |
| Kredi amacı | purpose | eğitimde seyrek seviyeler → other; one-hot |
| FICO | fico_range_low/high | ortalama |
| Açık hesap | open_acc | doğrudan |
| Son 2 yıl gecikme | delinq_2yrs | doğrudan |
| Döner kullanım | revol_util | metinse % kaldırılıp sayıya; sayısalsa doğrudan |
| Son 6 ay sorgu | inq_last_6mths | doğrudan |
| Hesap yaşı | earliest_cr_line | issue_d ile fark (ay); sonra issue_d düşürülür |
| Tutar/gelir (türetilmiş) | loan_amnt / annual_inc | oran |
Sayısal eksikler eğitim medyanıyla, kategorik eksikler "bilinmiyor" seviyesiyle doldurulur.

## 4. Tunahan'ın görev listesi

Durum işaretleri: `[ ]` yapılmadı · `[~]` devam ediyor · `[x]` bitti. Görev bitince işareti güncelle.

### Hafta 2 — İP 2 Veri hazırlama
- [x] **T2.1** Süzme (36 ay, 2007–2015, Fully Paid / Charged Off) → `src/data/prepare_data.py`
- [x] **T2.2** Sızıntı listesi ve beyaz liste → `src/data/leakage.py`, `tests/test_leakage.py`
- [x] **T2.3** Zamana göre bölme, test kümesini kilitleme
- [x] **T2.4** Keşifsel analiz defteri → `notebooks/01_kesifsel_analiz.ipynb` *(ortak: Furkan'la; Tunahan'ın kısmı: tamamı veri tarafı olduğu için defterin tamamı)*
  - Yalnızca train + valid. Eksik değer oranları (özellikle emp_length, revol_util), sınıf dengesi, batık oranının yıl / FICO aralığı / kredi amacı / dti dilimine göre değişimi, sayısal dağılımlar ve uç değerler (annual_inc %99 dilimi ve en büyük değer), 2007–2008 kredilerinin payı ve batık oranı.
  - Çıktı: `reports/figures/eda_*.png`, `reports/eda_summary.json` (rapordaki `%__` boşlukları için)

### Hafta 3 — İP 3 Modelleme (1. yarı)
- [x] **T3.1** Ön işleme hattı → `src/models/preprocessing.py` (scikit-learn `Pipeline` + `ColumnTransformer`, Bölüm 3'teki tablo; özel dönüştürücüler eğitimde `fit`, diğer kümelerde yalnızca `transform`). Birim testleri: `tests/test_preprocessing.py` (eğitimden öğrenme, sızıntı yok, eksikle çalışma).
- [x] **T3.2** Lojistik regresyon temel çizgisi → `src/models/train_baseline.py` *(ortak: Dila'yla; Tunahan'ın kısmı: eğitim + ölçütler + eğriler)*
  - Sınıf ağırlığı `balanced`; doğrulamada ROC-AUC, KS, Brier; ROC ve KS eğrileri; katsayı tablosu.
  - Ortak değerlendirme fonksiyonları → `src/evaluation/metrics.py` (roc_auc, ks, brier, ece, bootstrap_ci).
  - Kurum notunun sıralı puan olarak ölçülmesi **Dila'nın** işidir; yapma.

### Hafta 4 — İP 3 Modelleme (2. yarı)
- [x] **T4.1** XGBoost ve LightGBM → `src/models/train_gbm.py` *(ortak: Dila'yla; Tunahan'ın kısmı: eğitim, karşılaştırma tablosu, grafikler)*
  - Aynı ön işleme hattı; erken durdurmayla ağaç sayısı (doğrulama A parçası); LR ile karşılaştırma tablosu; ROC ve özellik önemi grafikleri. Sınıf ağırlıklı / ağırlıksız ikisini de dene, kalibrasyona etkisini not et.
- [x] **T4.2** Optuna arama betiği → `src/models/tune.py` (TPE, amaç: doğrulama ROC-AUC, her denemede erken durdurma, sonuçları `reports/tuning/` altına günlükle).
  - Karar: erken durdurma ve Optuna amacı doğrulama **A**'da; B hiçbir seçime girmez. Testler: `tests/test_tune.py`. Yalnızca duman testi yapıldı (geçici klasöre); asıl arama koşusu **T5.1**'de.
- [x] **T4.3** Kalibrasyon → `src/models/calibrate.py`: Platt ve izotonik, **A'da uydur, B'de değerlendir**; ROC-AUC, Brier, log kayıp, ECE, güvenilirlik eğrisi (`reports/figures/reliability.png`). Seçilen kalibratör model dosyasına eklenir. Model kartı → `docs/model_karti.md`.
  - Karar: dosyaya konan kalibratör yalnızca A'da uydurulan (2014 tamamında yeniden uydurulmaz). Seçilen: Platt → `models/artifacts/lgbm_unweighted_platt.joblib` + `models/artifacts/model_card.json` (eşiksiz; eşikler T5.3). Testler: `tests/test_calibrate.py`.

### Hafta 5 — İP 3 kapanış, İP 4 başlangıç
- [x] **T5.1** Hafif Optuna araması: model başına 10 deneme, 4 çekirdek, en çok 1.500 ağaç; en iyi parametrelerle yeniden eğit.
  - `src/models/train_tuned.py`, `reports/tuning/`, `reports/tuned_metrics.json`. Sonuç: ayarlı modeller B'de T4.1'den anlamlı farklı değil; kural gereği ana model `lgbm_unweighted` (+ Platt) kaldı, yeniden kalibrasyon gerekmedi.
- [x] **T5.2** Ek değişkenler: başvuru anında bilinen büro alanlarından aday seç (öneri: `total_acc`, `revol_bal`, `pub_rec`, `mths_since_last_record`; `open_acc` ve `revol_util` zaten temel kümede). Her aday için Bölüm 2'deki iki kontrol; `last_credit_pull_d` gibi kredi sonrası güncellenen alanlar elenir. Bileşimleri doğrulamada karşılaştır; ana modeli ve kalibrasyonu yenile.
  - 1. aşama (analiz) bitti: `src/data/candidates.py`, `src/models/feature_selection.py`, `reports/features/`. Karar (Tunahan): en önemli 20 büro alanı (`reports/features/feature_decision.json`); eyalet dışarıda.
  - 2. aşama bitti (Tunahan onayıyla): `FEATURE_COLS` = `BASE_FEATURE_COLS` (13) + `BUREAU_FEATURE_COLS` (20); ön işlemede `extra_cols` (eğitim medyanı + eksiklik göstergesi; eski model dosyaları aynen çalışır). `prepare_data.py` yeniden çalıştırıldı (kayıt sayıları ve temel sütunlar değişmedi; test dosyası yeniden yazıldı, okunmadı). Yeni ana model `lgbm_bureau20` (`src/models/train_bureau.py`, `reports/bureau_metrics.json`) + Platt → `models/artifacts/lgbm_bureau20_platt.joblib`; model kartı yenilendi.
  - Dila'ya kalan: arka uçta 33 girdi sütunu (şema, `model_service.py` sütun listesi, `explain.py` etiketleri), sonra `MODEL_PATH` yeni dosyaya. Furkan'a kalan: formda 20 yeni (boş bırakılabilir) alan.
- [x] **T5.3** Net kâr eğrisi ve eşikler → `src/evaluation/profit.py` *(ortak: Dila'yla; Tunahan'ın kısmı: eğri, eşik seçimi, grup tablosu, model kartı güncellemesi)*
  - Net kâr = kabul edilen sağlam kredilerin faiz geliri − kabul edilen batık kredilerin kaybı (1.000 $ anapara başına). Kayıp oranı varsayımı veriden ölçülür (batık kredilerde gerçekleşen kayıp; yalnızca değerlendirme dosyasından).
  - **Yüksek eşiği:** doğrulamada net kârı en yüksek yapan değer. **Düşük eşiği:** Düşük grubun batık oranını %7'nin altında tutan en yüksek değer.
  - Grup payları, gözlenen batık oranları, ortalama kalibre olasılık; H5 kontrolü; kurum notuyla aynı red oranında karşılaştırma.
  - Kararlar (Tunahan): parasal sütunlar ayrı betikle (`src/data/eval_columns.py` → `data/benchmark/monetary_{train,valid}.parquet`; `prepare_data.py`'ye dokunulmadı, test okunmadı); eşikler doğrulama **B**'de seçilir; LGD **eğitimden**, **anapara kaybı** tanımıyla (batık kredinin ödediği faiz gelir sayılmaz); kurum notu karşılaştırmasını (nokta tahmini) Tunahan yaptı, güven aralıkları T6.1'de.
  - Sonuç (B): LGD 0,5212; düşük 0,1075, yüksek 0,2643 (red %7,4); H5 oranı 4,47. Kâr eğrisi tepe çevresinde düz (en iyiye 1 $ yakın eşikler 0,2266–0,4120). Kaynak: `reports/profit_metrics.json`, `reports/tables/profit_curve_B.csv`, `risk_groups.csv`, `grade_same_reject.csv`. Eşikler `models/artifacts/model_card.json` (`thresholds`) ve `docs/model_karti.md` Bölüm 8'de. Testler: `tests/test_profit.py`.
  - Dila'ya kalan: arka uçta `MODEL_PATH` varsayılanı hâlâ `lgbm_unweighted.joblib`; `lgbm_bureau20_platt.joblib` yapılmalı. Aksi hâlde kartta eşik bulununca bu eşikler kalibre edilmemiş eski modelin olasılıklarına uygulanır.

### Hafta 6 — İP 4 tamamlama
- [x] **T6.1** Karşılaştırma protokolü → `src/evaluation/compare.py`: model ile kurum notu, **aynı red oranında**; 1.000 **eşli** yeniden örnekleme ile ROC-AUC, KS ve net kâr farkının %95 aralığı; ROC-AUC için DeLong sınamasıyla denetim. Doğrulamada prova et.
  - Protokol: eşikler ve LGD model kartından (dondurulmuş; LGD eğitimden yeniden hesaplanıp denetlenir); not tarafının red oranı her örneklemde modelinkine eşitlenir (sınır sınıfta orantılı pay); DeLong = Sun & Xu hızlı algoritması (bağlar orta sıra). Karar kuralı (test için önceden yazıldı): ROC-AUC ve net kâr farkının %95 alt ucu > 0 ve DeLong tek yönlü p < 0,05 → H4 desteklenir; KS raporlanır, karara girmez.
  - Prova (B; eşikler B'de seçildiği için kâr farkı iyimser): ROC-AUC +0,0227 [+0,0182; +0,0272] (DeLong [+0,0183; +0,0271]), KS +0,0133 [+0,0040; +0,0237], net kâr +2,81 $ [+2,03; +3,58]. A'da (eşik seçimine girmedi) da üçü pozitif. Kaynak: `reports/compare_metrics.json`, `reports/tables/compare_summary.csv`, `compare_bootstrap_{A,B}.csv`, `reports/figures/compare_bootstrap_{A,B}.png`. Testler: `tests/test_compare.py`.
- [x] **T6.2** Parasal etki betiği → `src/evaluation/monetary.py`; modeli ve eşikleri dondur (dosya karmasını model kartına yaz, git etiketi önerisi), test açılış planı → `docs/test_acilis_plani.md` *(ortak: Dila'yla; Tunahan'ın kısmı: betik, dondurma, plan)*
  - Parasal etki: tümünü kabul / model / kurum notu (aynı red oranı); kaçınılan kayıp, vazgeçilen gelir; 1.000 eşli örneklem. Sonuç (1.000 $ başına): model − kurum notu A'da +2,44 [+1,77; +3,20], B'de +2,81 [+2,03; +3,58]; **model − tümünü kabul A'da −0,50 [−1,15; +0,12]** (eşik seçimine girmeyen kümede red politikası tümünü kabulden iyi değil), B'de +1,20 [+0,49; +1,88] (iyimser). Kaynak: `reports/monetary_metrics.json`, `reports/tables/monetary_policies.csv`, `reports/figures/monetary_impact_{A,B}.png`.
  - Dondurma: `src/evaluation/freeze.py` → `reports/freeze/freeze_manifest.json` (model + temel model SHA-256, eşikler, LGD, 10 protokol kodu dosyası (LF normalleştirilmiş), 5 veri dosyası; kilitli test dosyası açılmadan yalnızca boyut/değişiklik zamanı). Manifesto SHA-256'sı model kartında (`frozen`) ve `docs/model_karti.md` Bölüm 9'da. Denetim: `python -m src.evaluation.freeze --verify`; değişiklik gerekirse `--refreeze "<gerekçe>"`. Önerilen etiket: `model-v1-frozen`.
  - Test açılış planı: `docs/test_acilis_plani.md` (ön koşullar, T8.1'de yalnızca yeni dosya eklenir, karar kuralları, beklentiler). Testler: `tests/test_monetary.py`, `tests/test_freeze.py`.
  - Dila'ya kalan: `MODEL_PATH` (bkz. T5.3) ve planın 7. bölümündeki önerilen paylaşımın teyidi.

### Hafta 7 — İP 4 ek ölçümler
- [x] **T7.1** Dondurulmuş modeli 2014'ün dört çeyreğinde değerlendir (ROC-AUC + %95 aralık, KS, grup payları, grup batık oranları) → `src/evaluation/stability.py`
  - Model ve eşikler karttan (SHA denetimli), hiçbir şey seçilmez. Ç1–Ç2 = A (kalibratör), Ç3–Ç4 = B (eşikler); hiçbir çeyrek tamamen dış veri değil. Dondurulmuş kod dosyalarına dokunulmadı (`freeze --verify` uyuşuyor).
  - Sonuç: ROC-AUC Ç1 0,6741 · Ç2 0,6788 · Ç3 0,6824 · Ç4 0,6791 (yayılım 0,008; dört %95 aralığın ortak bölgesi var); KS 0,260–0,264. Yüksek grubun payı %5,6 → %8,2'ye çıkıyor (batık oranı da %12,9 → %14,5); Düşük grubun batık oranı Ç4'te %7,12 (%7 sınırının hemen üstünde; denetimi T7.3'te). Ç3+Ç4 birleşimi `risk_groups.csv` (B) ile birebir aynı. Kaynak: `reports/stability_metrics.json`, `reports/tables/stability_{quarters,groups}.csv`, `reports/figures/stability_quarters.png`. Testler: `tests/test_stability.py`.
- [x] **T7.2** PSI: skor için referans 2014 Ç1; değişkenler için referans eğitim kümesi; 0,10 uyarı sınırı.
  - `src/evaluation/psi.py`. Kutular yalnızca referanstan (10'luk dilimler; ≤ 10 farklı değerde değer başına; kategorik seviyeler; görülmemiş ve eksik ayrı kutu; boş kutu payı en az 1e-4). Değişkenler modelin gördüğü biçimde (`FeatureDeriver` çıktısı + 20 büro alanı, doldurma/ölçekleme öncesi; 34 sütun). Skor referansının (Ç1) kutu sınırları JSON'da; **T9.3'te 2015 skor PSI'ı aynı fonksiyon ve sınırlarla** ölçülür.
  - Sonuç: skor PSI'ı Ç2 0,0015 · Ç3 0,0032 · Ç4 0,0148 (uyarı yok; Ç4'te en riskli kutunun payı %10 → %13,5). Değişkenlerde eksik kutusu dahil 17 büro alanı 0,10'u aşıyor (0,28–2,52); nedeni yalnızca eksiklik: bu alanlar eğitimde %20–33 eksik, 2014'te ~%0. Ek bilgi olarak eksikler dışarıda bırakılınca (`psi_observed_*`) hiçbir değişken 0,10'u aşmıyor; en yüksekler `purpose` 0,076 (çeyrek en çok 0,097) ve FICO ortalaması 0,073 (Ç4'te 0,099). Kaynak: `reports/psi_metrics.json`, `reports/tables/psi_{score,score_bins,features}.csv`, `reports/figures/psi_{score,features}.png`. Testler: `tests/test_psi.py`. Dondurulmuş dosyalara dokunulmadı (`freeze --verify` uyuşuyor).
- [x] **T7.3** Eşik duyarlılığı: kayıp oranı %40 / %50 / %60 / %70 için en kârlı üst eşik, red oranı, net kâr, seçili eşikteki fark; alt eşik kuralını çeyrek bazında denetle.
  - `src/evaluation/sensitivity.py`. B'de T5.3 ile aynı ızgara ve kural (dondurulmuş LGD 0,5212'de eşik yine 0,2643 çıkıyor; denetlenir); A yalnızca bilgi. Eşik değişmedi.
  - Sonuç (B; 1.000 $ başına; fark = en kârlı − dondurulmuş eşik): LGD 0,40 → en kârlı eşik 0,3876 (red %0,7), fark 1,63 $, dondurulmuş eşik tümünü kabulden 1,48 $ kötü · 0,50 → 0,3203 (red %2,8), fark 0,12 $ · 0,60 → 0,2212 (red %14,6), fark 0,19 $ · 0,70 → 0,1879 (red %22,9), fark 2,06 $. Hiçbir LGD'de en iyi seçenek "hiç red yok" değil, ama LGD 0,40 ve 0,50'de en iyiye 1 $ yakın aralık 1,0'a (red yok) kadar uzanıyor. A'da dondurulmuş eşik − tümünü kabul: LGD 0,40 −2,34 · 0,50 −0,82 · 0,5212 −0,50 · 0,60 +0,70 · 0,70 +2,22 $ (red politikası ancak LGD ≳ 0,55'te kâr getiriyor).
  - Alt eşik kuralı (düşük 0,1075, Düşük grup batık oranı < %7): Ç1 %6,71 · Ç2 %6,89 · Ç3 %6,86 sağlanıyor; **Ç4 %7,12 [%6,77; %7,46] sağlanmıyor** (aralık %7'yi içeriyor; kesin aşım değil). Kural çeyrekte ayrı uygulansaydı düşük eşik 0,1059–0,1132. Model kartında sınırlılık olarak yazılacak (T8.2). Kaynak: `reports/sensitivity_metrics.json`, `reports/tables/threshold_sensitivity.csv`, `low_rule_quarters.csv`, `reports/figures/threshold_sensitivity.png`. Testler: `tests/test_sensitivity.py`.
- [x] **T7.4** Girdi sınırları: eğitim verisinden her girdi için makul aralık ve uyarı aralığı tablosu → `reports/input_ranges.json` *(ortak: Dila'yla; Tunahan'ın kısmı yalnızca bu tablo; arka uca uygulamak Dila'nın işi)*
  - `src/data/input_ranges.py`. Makul aralık = eğitimin %0,1–%99,9 dilimleri (Hafta 7 raporunun yöntemi; sayıları değil); dışındaki değer → uyarı (istek kabul edilir). Tamsayı alanlarda sınırlar dışa yuvarlanır; eksikler dilime girmez, boş alan uyarı değildir. Alanlar API biriminde, şemadaki adlarla: 13 temel (earliest_cr_line → `credit_age_months`, emp_length yıl) + 20 büro + 2 türetilmiş (FICO ortalaması, tutar/gelir). Kategorik: eğitimde görülmemiş ya da < 200 kayıtlı (modelde infrequent) seviye → uyarı (`home_ownership` OTHER, `purpose` renewable_energy). Katı (422) sınırlar tabloda belirlenmez; min/max yalnızca karşılaştırma için. Doğrulama hiçbir seçime girmedi, yalnızca uyarı payı ölçüldü. Model yüklenmedi; `freeze --verify` uyuşuyor.
  - Sonuç: en az bir uyarı alan kayıt payı (13 temel alan) eğitimde %1,06, doğrulamada %3,12 (5.078); 33 alanın tümünde %2,18 / %5,27 (8.565). Doğrulamadaki artışın ana kaynağı `dti`: eğitimde üst sınır 34,8, 2014'te kayıtların %1,54'ü üstünde (kredi politikası 2014'te dti > 35'e izin veriyor). `annual_inc` uyarı aralığı 10.000–500.000 $ (model 228.000 $'da kırpar), FICO alt 660–825, `loan_amnt` 1.000–35.000. Kaynak: `reports/input_ranges.json`, `reports/tables/input_ranges.csv`. Testler: `tests/test_input_ranges.py`.
  - Dila'ya kalan: `schemas.py`'de uyarı aralıklarının uygulanması ve yanıtta uyarı listesi, katı sınırların gözden geçirilmesi, arka uç sınamaları. Furkan'a kalan: uyarının sonuç sayfasında gösterilmesi.
- [x] **T7.5** Final şekil ve tablo betiği → `src/reporting/make_figures.py`: ölçüt dosyalarını ve günlükleri okuyup tüm şekilleri aynı stil ve çözünürlükte, tabloları ayrı dosyalarda üretir; test açıldığında aynı betik yeniden çalışabilir *(ortak: Dila'yla; Tunahan'ın kısmı: bu betik; kullanım kılavuzu Dila'nın)*
  - `src/reporting/make_figures.py --source valid|test` + `src/reporting/style.py` (dataviz referans paleti: ana model mavi, kurum notu turuncu, tümünü kabul gri; risk grupları tek tonlu mavi rampa; 150 dpi; ondalık virgül). Betik yalnızca `reports/` altındaki dosyaları okur; model/veri/kilitli dosya yüklemez. Önce 13 düzenli tablo (`t01`–`t13`) + hipotez özeti (`t00_hypotheses`) kurulur, şekiller yalnızca bunlardan çizilir. Çıktı: `reports/final/<kaynak>/{figures,tables}/` + `manifest.json` (her çıktının kaynak dosyaları ve SHA-256'ları, dondurulmuş eşikler).
  - Şekiller: model kolları ROC-AUC + %95 aralık ve 0,70 hedefi (H2/H3), güvenilirlik eğrisi, kurum notuyla eşli fark dağılımları + DeLong (H4), risk grupları (H5), çeyrek kararlılığı, net kâr eğrisi + dondurulmuş red eşiği, parasal etki (H8); yalnızca doğrulamada: eşik duyarlılığı, değişken PSI'ı. ROC eğrisi çizilmedi (ölçüt dosyalarında eğri noktaları yok). Tuning günlükleri final kümeye alınmadı. H6 (SHAP) Dila'nın.
  - Test kipi sözleşmesi (T8.2 için): `final_test.py`, `TABLES` içindeki valid_only olmayan 10 tabloyu (`t01`–`t10`) aynı sütunlarla `reports/test/<ad>.csv` olarak yazar. Eksik tablo ya da sütun olursa betik hepsini sayıp durur, doğrulamaya geri dönmez; eşik duyarlılığı ve değişken PSI'ı test kipinde atlanır.
  - Doğrulama hipotez özeti (B; prova): H3 ROC-AUC 0,6808 [0,6761; 0,6852], **0,70 hedefinin altında**; H4 ROC-AUC farkı +0,0227 [+0,0182; +0,0272] ve net kâr farkı +2,81 $ [+2,03; +3,58], DeLong p ≈ 2×10⁻²⁴ → kural sağlanıyor; H5 4,47; H8 model − tümünü kabul +1,20 $ [+0,49; +1,88] (B iyimser; A'da −0,50, bkz. T6.2); ECE 0,0051. Sayılar kaynak dosyalarla testte karşılaştırılıyor. Testler: `tests/test_make_figures.py`. `freeze --verify` uyuşuyor.
  - Dila'ya kalan: yok (kullanım kılavuzu Dila'da tamamlandı, `9fee2bd`).

### Hafta 8 — İP 4 son ek ölçümler, final raporu hazırlığı (test kümesi hâlâ kapalı)
> Kaynak: `docs/raporlar/Hafta8_Rapor_KrediLens.pdf`. Rapordaki model ayrıntıları ve sayılar güncel değildir (bkz. Bölüm 1, kural 4). Geçerli model ve eşikler: `models/artifacts/model_card.json` ve `reports/freeze/freeze_manifest.json` (`lgbm_bureau20_platt`, 33 girdi, eşikler 0,1075 / 0,2643, LGD 0,5212). Bu haftada model yeniden eğitilmez, eşik ve kalibratör değişmez, dondurulmuş dosyalara dokunulmaz (`freeze --verify` her görevin sonunda uyuşmalı).
- [x] **T8.1** Alt grup analizi → `src/evaluation/subgroup.py` (yalnızca doğrulama 2014; dondurulmuş model, SHA denetimli)
  - Sonuç (yapıldı): eğitim üçte birlik sınırları gelir 48.000 / 75.000 $ (ham değerle aynı), tutar 8.000 / 14.000 $ (ham 13.600; en yakın 1.000 $'a yuvarlama), aralıklar [alt, üst). "diğer" satırı: house, renewable_energy, wedding (621 kayıt; Lending Club'ın "other" amacı ayrı satır; educational 2014'te yok). 17 alt grup; her boyut 162.570 kaydın tamamını kapsıyor, genel ROC-AUC T7.1 ile birebir aynı (0,6793).
  - Ayırt etme: ROC-AUC 0,597–0,699. En zayıf **small_business 0,597 [0,565; 0,629]**, medical 0,635, other 0,651; düşük gelir dilimi (< 48.000 $) 0,648 ve düşük tutar (< 8.000 $) 0,667. Bu 7 alt grubun %95 aralığı (debt_consolidation ve orta gelir dahil) 2014 genelinin altında (bilgi; aynı kayıtları paylaştıkları için bağımsız sınama değil).
  - Kalibrasyon (ortalama tahmin gözlenen oranın %95 aralığı dışında): 6 alt grupta anlamlı fark. Büyükleri **moving −5,6 puan** (tahmin %15,6, gözlenen %21,3), medical −1,8, other +1,4; debt_consolidation −0,3, gelir ≥ 75.000 $ −0,6, tutar ≥ 14.000 $ −0,5 puan (anlamlı ama pratikte küçük; büyük n). Not: Ocak–Haziran 2014 kalibratörün uydurulduğu kısım; genel düzey iyimser.
  - H5 alt gruplarda: 17'nin 16'sında Yüksek/Düşük ≥ 3; **small_business 2,32 [1,59; 3,99] sağlanmıyor** (Düşük grubun batık oranı %12,8). major_purchase, medical, diğer ve small_business'ta oranın %95 alt ucu 3'ün altında (küçük Yüksek grupları: 61–497 kayıt).
  - Zayıflıklar düzeltilmedi; sınırlılık olarak T8.2'de model kartına yazılacak. Kaynak: `reports/subgroup_metrics.json`, `reports/tables/subgroup.csv`, `reports/figures/subgroup_calibration.png`, `subgroup_roc_auc.png` (final stil). Testler: `tests/test_subgroup.py`. `freeze --verify` uyuşuyor.
  - Gruplar: kredi amacı (doğrulamada 1.000'den az kaydı olan amaçlar "diğer" satırında toplanır), yıllık gelir dilimi, kredi tutarı dilimi. Gelir ve tutar sınırları **eğitim kümesinin üçte birlik dilimlerinden** hesaplanıp yuvarlanır ve doğrulamaya bakılmadan sabitlenir (rapordaki 45.000 / 75.000 $ ve 8.000 / 16.000 $ değerlerini kopyalama; veriden gelen değeri kullan).
  - Her grupta: kayıt sayısı, ROC-AUC + %95 aralık (1.000 yeniden örnekleme, `random_state=42`), ortalama kalibre tahmin, gözlenen batık oranı + %95 aralık (tahmin aralığın dışındaysa "anlamlı fark"), Düşük/Orta/Yüksek grup batık oranları ve Yüksek/Düşük oranı (H5 her alt grupta).
  - Bulunan zayıflık **düzeltilmez** (gruba özel kalibrasyon vb. yok); yalnızca raporlanır.
  - Çıktı: `reports/subgroup_metrics.json`, `reports/tables/subgroup.csv`, `reports/figures/subgroup_calibration.png`. Testler: `tests/test_subgroup.py`.
- [x] **T8.2** Model kartı sınırlılıkları + son değerlendirme betiğinin hazırlanması
  - Sonuç (yapıldı): **Son değerlendirme betiği** `src/evaluation/final_test.py`: `--dry-run` yalnızca doğrulama (ana tablolar B, çeyrekler 2014); `--open-test --confirm "TEST KÜMESİNİ AÇ"` üç kilitli (tam onay metni, `freeze --verify`, `reports/test/test_results.json` varsa ikinci çalıştırma yok; kilitler test dosyası okunmadan önce). Testte okuma sonrası denetimler: 283.026 kayıt, hepsi 2015, yinelenen/ortak `id` yok (tam sayı). `make_figures` sözleşmesindeki `t01`–`t10` + H2/H3/H4/H5/H8, kalibrasyon ve planın raporlanan ölçütleri (KS, Brier, ECE, **Yüksek grup duyarlılığı** — planda vardı, betiğe eklendi; karara girmez). Kuru çalıştırma 12 denetimde önceki ölçüt dosyalarıyla birebir aynı (en büyük fark 0): H2 kolları B'de LR 0,6530 · LightGBM-13 0,6582 · ana model 0,6808 [0,6761; 0,6852]; Yüksek grup duyarlılığı %16,5 [%15,9; %17,1]. Çıktı: `reports/final_test_dryrun/`. `make_figures` test kipi bu çıktılarla doğrulama hipotez özetini aynen üretiyor (testli).
  - **Model kartı sürüm 2:** `src/evaluation/model_card_limits.py` → `docs/model_karti.md` Bölüm 10 (işaretleyiciler arası) + `model_card.json` (`intended_use`, `out_of_scope`, `limitations`, `card_version`, `card_history`). 9 sınırlılık, her sayı ölçüt dosyasından (madde başına kaynak): veri kapsamı/seçilim, ayırt etme (H3 altı), T8.1 alt grupları, T7.1/T7.2 aşınma, T7.3/T6.2 kayıp oranı duyarlılığı (A'da red politikası − tümünü kabul −0,50 $ [−1,15; +0,12]), Ç4 alt eşik kuralı %7,12, adalet ölçümü yok, T7.4 aralık dışı girdiler, doğrulamanın dış veri olmaması. "Risk değerlendirmesi, karar değil" yazıldı. Model dosyası, eşikler, kalibratör değişmedi (kartta yalnızca yeni alanlar).
  - **Yeniden dondurma (1. kez):** `freeze.py`'ye `H2_ARMS` (manifestoda `h2_arms`) ve `final_test.py`, `stability.py`, `psi.py` eklendi (kod 13 dosya); gerekçe manifestoda. Yeni manifesto SHA-256 `66c24bba…`. `freeze --verify` uyuşuyor. Plan: `docs/test_acilis_plani.md` Bölüm 2.1 "açılış öncesi güncelleme" (açılışta kod eklenmez; ön koşul 1'e T8.2; çökme kuralı); plandaki "T8.1" adımı T9.1 olarak düzeltildi. Testler: `tests/test_final_test.py`, `tests/test_model_card_limits.py`, `tests/test_freeze.py` (kol değişikliği yakalanıyor); toplam 214 test geçiyor.
  - Dila'ya kalan: `final_test.py` PR incelemesi (plan Bölüm 7). Etiket: bkz. T8.3 son maddesi.
  - `docs/model_karti.md` ve `models/artifacts/model_card.json`: amaçlanan kullanım, kullanım dışı durumlar ve sınırlılıklar bölümü (yalnızca onaylanmış krediler; yalnızca 36 ay; 2007–2015 ABD verisi; T8.1'de gerçekten bulunan alt grup zayıflıkları; T7.1'deki zamanla aşınma; T7.3'teki kayıp oranı varsayımına duyarlılık; korunan gruplar için adalet ölçümü yapılamaması). Model kararı değil risk değerlendirmesi olduğu yazılır. Model dosyası değişmez; yalnızca kartın sürümü artar. `model_card.json` dondurma manifestosunda izleniyorsa önce `freeze --verify` ile kontrol et; manifesto bozulacaksa **dur ve Tunahan'a sor** (gerekirse `--refreeze "<gerekçe>"`).
  - Son değerlendirme betiği: `docs/test_acilis_plani.md`'deki `src/evaluation/final_test.py`. H2, H3, H4, H5, H8 tabloları + çeyrek bazında kararlılık tablosu (T7.1 ile aynı yöntem). **Kuru çalıştırma yalnızca doğrulama kümesinde** (`--dry-run` ya da eşdeğeri); test dosyasını okuyan yol bir kilit bayrağı ve "TEST KÜMESİNİ AÇ" onayı olmadan çalışamaz. Kuru çalıştırmanın ürettiği doğrulama sayıları önceki görevlerin ölçüt dosyalarıyla uyuşmalı. Bu betiğin açılıştan önce yazılması planla çelişiyorsa (plan dosyayı açılışta eklemeyi söylüyor) **önce Tunahan'a sor**.
  - **Kararlar (Tunahan, 10 Aralık 2026):** (a) H2 kolları mevcut dosyalarla: LR (13 girdi, `baseline_logreg.joblib`), LightGBM (13 girdi, `lgbm_unweighted.joblib`), ana model (33 girdi); yeniden eğitim yok, bu dosyaların SHA'ları açılıştan önce `--refreeze` ile manifestoya eklenir; kollar arası farkın girdi sayısını da içerdiği raporda yazılır. (b) H4'te kurum notu `grade` (A–G), dondurulmuş protokol değişmez. (c) Test parasal dosyası açılış oturumunda `eval_columns.extract` ile (yalnızca test kimlikleri), `final_test.py` içinde kilitli adım. (d) `final_test.py` şimdi yazılır; kuru çalıştırma yalnızca doğrulamada; test yolu kilit bayrağı + "TEST KÜMESİNİ AÇ" onayı olmadan çalışmaz; plan "açılış öncesi güncelleme" notuyla düzeltilir.
  - **Açılış öncesi karar bekleyen noktalar (Tunahan'a sor, kendin seçme):** (a) H2 tablosunda hangi model kolları olacak (LR ve diğer kollar 33 girdiyle mi, mevcut dosyalarıyla mı) ve bunlar da dondurulacak mı; (b) H4'te kurum notu olarak `grade` (A–G, şu anki dondurulmuş protokol) mı `sub_grade` (A1–G5) mı kullanılacak — değişecekse açılıştan önce yeniden dondurma gerekir; (c) test kümesinin parasal değerlendirme dosyasının (`eval_columns.py` test karşılığı) açılışta nasıl üretileceği.
- [x] **T8.3** Final raporu iskeleti ve yöntem bölümü taslağı → `docs/final_rapor_iskelet.md`, `docs/final_rapor_yontem_taslak.md` *(ortak: Dila'yla; Tunahan'ın kısmı: iskelet + yöntemin veri/sızıntı, bölme, değişkenler, modeller, kalibrasyon, eşik seçimi, karşılaştırma protokolü bölümleri; arka uç/uygulama anlatımı Dila ve Furkan'ın)*
  - Yöntem metni yalnızca depodaki gerçek koddan ve kararlardan yazılır (bu dosyadaki "Kararlar" notları, model kartı, plan). Sonuçlar bölümündeki her sayı **yer tutucu** (`{{...}}`) olarak bırakılır; test açılınca T7.5/`final_test.py` çıktısından doldurulur.
  - Sonuç (yapıldı): `docs/final_rapor_iskelet.md`: 8 bölüm + ekler, bölüm sorumluları, H1–H8 kanıt tablosu (Hafta 1 ölçütleri), 11 şekil + 8 tablo yerleşimi, sonuçlar bölümü kalıbı (5.1–5.11). `docs/final_rapor_yontem_taslak.md`: veri (süzme, bölme, sızıntı, keşifsel) ve yöntem 4.1–4.11 (ön işleme, modeller, değişken kümesi, kalibrasyon, eşikler, ölçütler, H4 protokolü, H8, dondurma/açılış, doğrulamadaki ek ölçümler) + kaynakça; her paragrafta kaynak dosya. Yalnızca tasarım parametreleri ve doğrulama seçimleri var, test sonucu yok.
  - Yer tutucular: `{{tablo[sütun=değer].sütun|biçim}}` / `{{results.yol|biçim}}`; `src/reporting/placeholders.py` (`--check`, T9.4'te `--render --source test`). İskelette 103 yer tutucu; hepsi kuru çalıştırmada çözülüyor; sonuçlar kalıbında elle yazılmış sonuç sayısı yok (testli). Ç1 skor PSI'ı provada tanımsız olduğu için T9.3'te eklenecek. Testler: `tests/test_placeholders.py`; 243 test geçiyor, `freeze --verify` uyuşuyor.
  - Dila'ya kalan: yöntem 4.10 (SHAP), sonuçlar 5.10 (H6, H7 süre), Bölüm 6 arka uç, 7.4. Furkan'a kalan: H7 sayfalar, Bölüm 6 ön yüz/Docker. Tüm ekip: Bölüm 1, 2, 8.
  - Etiket (Tunahan onayıyla, 10 Aralık 2026): `model-v1.1-frozen` → `567ea6f` (T8.2 yeniden dondurması + T8.3; `freeze --verify` uyuşuyor). Eski `model-v1-frozen` (`2db9b10`, T6.2) taşınmadı, kayıt olarak kaldı. Plan ön koşul 1 ve Bölüm 2 tablosu güncellendi.
- Hafta 8'de Tunahan'ın işi **olmayanlar** (yapma): yük sınaması, bağlantı havuzu, önbellek, GitHub Actions, yedekleme/geri yükleme (Dila; Furkan), ön yüz bulguları, yazdırma görünümü, durum ekranları, sonuç sayfasındaki küçük işletme notu, sunum akışı (Furkan).

### Hafta 9 — Test kümesinin açılması ve son değerlendirme (yalnızca Tunahan "TEST KÜMESİNİ AÇ" derse)
> Kaynak: `docs/raporlar/Hafta9_Rapor_KrediLens.pdf`. **Bu rapordaki test sonuçları gerçek değildir.** Test kümesi 10 Aralık 2026'da `final_test.py` ile tek seferde açıldı; geçerli test sonuçları yalnızca `reports/test/`. Not: `docs/test_acilis_plani.md` içindeki "T8.1" adımı bu listedeki **T9.1**'e karşılık gelir.
- [x] **T9.1** Test kümesini `docs/test_acilis_plani.md`'deki ön koşullar ve adımlarla **tek seferde** aç *(ortak: tüm ekip toplantıda; Tunahan çalıştırır)*
  - Ön koşulların hepsi sağlanmadan başlama. Açılıştan önce ayrıca: test dosyasındaki kayıt sayısı = 283.026, bütün krediler 2015, eğitim/doğrulama ile ortak `id` yok (sayı karşılaştırmasında biçimlendirilmiş metin değil tam sayı kullan).
  - Tek çalıştırma; çıktı tabloları, ölçüt dosyası ve çalıştırma günlüğü **düzenlenmeden** `reports/test/` altına yazılır. Sonuç ne çıkarsa çıksın yeniden çalıştırma, model/eşik/kalibratör/yöntem değişikliği **yok**. Sonuç beğenilmezse öneriler yalnızca "gelecek çalışma" olarak yazılır.
  - Sonuç (yapıldı, 10 Aralık 2026): `python -m src.evaluation.final_test --open-test --confirm "TEST KÜMESİNİ AÇ"`, tek çalıştırma (912 sn, çıkış 0, kod `b272f75`, dondurulmuş hâl `model-v1.1-frozen`); `freeze --verify` önce ve sonra uyuştu. Veri denetimleri geçti (283.026 kayıt, hepsi 2015, ortak/yinelenen `id` yok). Test parasal dosyası açılışta `eval_columns.extract` ile (`data/benchmark/monetary_test.parquet`, git dışı). Çıktılar düzenlenmedi: `reports/test/` (`t01`–`t10`, `test_results.json`, `run_log.txt`, `verify_log.txt`). Plan Bölüm 8: sapma yok. **Test kümesi bir daha açılmaz; `test_results.json` varken betik ikinci kez çalışmaz.**
- [x] **T9.2** H2, H3, H4 tablolarının yorumu (model kolları; ana modelin ROC-AUC'si ve %95 aralığı ile 0,70 hedefi; kurum notuyla fark: eşli 1.000 örneklem + DeLong, T6.1'de önceden yazılmış karar kuralıyla). H3 karşılanmadıysa açıkça "karşılanmadı" yazılır; hedef geriye dönük değiştirilmez.
  - Sonuç (test 2015, `reports/test/t01_model_arms.csv`, `t04_grade_compare.csv`): H2 kolları LR 0,6531 · LightGBM-13 0,6575 · ana model 0,6842 (farkta girdi sayısı da var). **H3 karşılanmadı:** 0,6842 [0,6816; 0,6869], aralığın üst ucu 0,70'in altında. **H4 desteklendi** (önceden yazılmış kural): aynı red oranında (%7,43) kurum notuna göre ROC-AUC +0,0167 [+0,0144; +0,0192], DeLong tek yönlü p ≈ 1,9×10⁻⁴², net kâr +2,33 $ [+1,94; +2,68] / 1.000 $; KS farkı +0,0041 [−0,0003; +0,0099] (karara girmez, anlamlı değil).
- [x] **T9.3** H5, H8, kalibrasyon ve 2015 çeyreklik kararlılık *(ortak: Dila'yla; Tunahan'ın kısmı: hesap ve yorum)* — dondurulmuş eşiklerle grup payları ve batık oranları, Yüksek/Düşük oranı + %95 aralık; dondurulmuş parasal protokolle (LGD tanımı manifestoda) model ve aynı red oranında kurum notu; ortalama tahmin − gözlenen oran ve ECE (kalibratör için test tamamen dış veri); 2015'in dört çeyreğinde ROC-AUC, KS, grup payları, skor PSI'ı (referans 2014 Ç1).
  - Sonuç (test 2015): **H5 sağlandı** 4,38 [4,26; 4,51]; grup payları Düşük %43,8 · Orta %48,7 · Yüksek %7,4, batık oranları %7,48 · %18,82 · %32,77 — Düşük grup %7 kuralını testte sağlamadı (çeyreklerde %7,33–%7,76). Kalibrasyon: ortalama tahmin − gözlenen −1,36 puan (model 2015'te riski ortalamada düşük tahmin ediyor), ECE 0,0139. **H8:** model − tümünü kabul +2,74 $ [+2,32; +3,11] / 1.000 $ (varsayılan LGD; A provasındaki −0,50'nin aksine testte pozitif). Çeyrekler: ROC-AUC 0,679–0,688, skor PSI'ı en çok 0,0103 (uyarı yok). Yüksek grup duyarlılığı %16,3. Kaynak: `reports/test/test_results.json`, `t06`, `t07`, `t09`, `t10`. Dila'ya kalan: yok (bu görevde Dila'nın ayrı bir hesap kısmı kalmadı).
- [x] **T9.4** Final raporunun sonuçlar ve tartışma bölümleri → `docs/final_rapor_*.md` *(ortak: tüm ekip; Tunahan'ın kısmı bu iki bölüm)* — T7.5 betiğini test sonuçlarıyla yeniden çalıştır; T8.3'teki yer tutucuları yalnızca betik çıktısından doldur, elle sayı yazma. Tartışma: karşılanmayan hedefler ve nedenleri, sınırlılıklar (T8.2), gelecek çalışmalar.
  - Sonuç (yapıldı): `python -m src.reporting.make_figures --source test` → `reports/final/test/` (7 şekil, `t00`–`t10`, `manifest.json`). Kalıp `docs/final_rapor_sonuclar_kalip.md` (5. Sonuçlar 5.1–5.12, 7. Tartışma 7.1–7.4; prova sayıları `{{prova:...}}` önekiyle) → `python -m src.reporting.placeholders --render docs/final_rapor_sonuclar_kalip.md --out docs/final_rapor_sonuclar.md --source test`; elle sayı yok, çıktı kalıbın doldurulmuş hâliyle birebir aynı (testli). İskeletteki Ç1 skor PSI'ı eklendi; iskelet + kalıp test çıktısında tamamen çözülüyor. Model kartı sürüm 3 (`model_card_limits.py`: test H3, kalibrasyon ve Düşük grup oranı sınırlılıklara; `test_set_opened` true; model/eşik/kalibratör değişmedi, `freeze --verify` uyuşuyor).
  - Dila'ya kalan: sonuçlar 5.10 (H6 SHAP, H7 süre), yöntem 4.10, Bölüm 6 arka uç, 7.4'e kendi gelecek çalışma maddeleri. Furkan'a kalan: H7 sayfalar, Bölüm 6 ön yüz/Docker. Tüm ekip: Bölüm 1, 2, 8 ve rapor birleştirme.
- Hafta 9'da Tunahan'ın işi **olmayanlar** (yapma): sürüm etiketi (v1.0.0), temiz bilgisayarda kurulum, README son hâli, ölçüt uç noktası (Dila); model karşılaştırma sayfası, canlı gösterim kaydı, sunum, kapanış tablosu (Furkan).

## 5. Klasör düzeni (Tunahan'ın alanı)
```
src/data/        veri hazırlama, sızıntı
src/models/      ön işleme, LR, GBM, ayarlama, kalibrasyon
src/evaluation/  ölçütler, kâr, karşılaştırma, kararlılık
src/reporting/   final şekil/tablo betiği
notebooks/       keşifsel analiz
reports/         ölçüt dosyaları, şekiller (git'e girer; büyük dosyalar hariç)
models/artifacts/ eğitilmiş modeller (git'e girmez)
docs/            model kartı, test açılış planı, raporlar
tests/           birim testleri
```
