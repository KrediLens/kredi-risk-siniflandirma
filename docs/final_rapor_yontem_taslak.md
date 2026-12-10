# KrediLens — Final raporu: veri ve yöntem bölümlerinin taslağı (T8.3)

> Hazırlayan: Tunahan ÖZDİL · 10 Aralık 2026 · Durum: **taslak; test kümesi kapalı**
>
> Bu metin yalnızca depodaki koddan, ölçüt dosyalarından ve kayıtlı kararlardan (CLAUDE.md "Kararlar" notları,
> `models/artifacts/model_card.json`, `reports/freeze/freeze_manifest.json`, `docs/test_acilis_plani.md`)
> yazılmıştır. Haftalık raporlardaki model ayrıntıları ve sayılar güncel olmadığından kullanılmamıştır. Burada geçen
> sayılar tasarım parametreleri ve **doğrulamada yapılan seçimlerdir**; test sonucu yoktur. Her paragrafın sonunda
> kaynağı yazılıdır. Bölüm numaraları iskeletteki (`docs/final_rapor_iskelet.md`) Bölüm 3 ve 4'e karşılık gelir.
> Kaynakça yazar–yıl biçimindedir; numaralar birleştirmede verilecektir.

---

## 3. Veri

### 3.1 Kaynak ve süzme
Veri, Lending Club'ın 2007–2018 arasında onayladığı kredileri içeren Kaggle derlemesidir (wordsforthewise,
`accepted_2007_to_2018Q4.csv`). Ham dosyadaki 2.260.701 kayda sırasıyla üç süzgeç uygulanmıştır:
1. **Vade:** yalnızca 36 ay vadeli krediler (1.609.754 kayıt). Proje kapsamı başından beri 36 ay vadedir
   (Hafta 1); 2015'te verilen 36 ay vadeli kredilerin vadesi veri kesim tarihinden (2018 sonu) önce dolmuştur.
2. **Dönem:** veriliş tarihi (`issue_d`) 2007–2015 (621.169 kayıt).
3. **Sonuç:** kredi durumu tam olarak *Fully Paid* (hedef 0) ya da *Charged Off* (hedef 1) olan kayıtlar
   (618.584 kayıt). *Current*, gecikmedeki ve "Does not meet the credit policy. Status: …" önekli kayıtlar tam
   eşleşme kuralıyla dışarıda kalır.

Veri yalnızca onaylanmış kredileri içerir. Reddedilen başvuruların sonucu bilinmez; model ve bütün ölçütler
onaylanmış kredi kitlesine aittir (bkz. Bölüm 7, sınırlılık 1).
*Kaynak: `src/data/prepare_data.py`; sayılar `reports/eda_summary.json` (`prep_summary_counts`).*

### 3.2 Zamana göre bölme ve test kümesinin kilitlenmesi
Kayıtlar veriliş yılına göre üçe bölünmüştür: **eğitim** 2007–2013 (172.988 kredi, batık oranı %12,43),
**doğrulama** 2014 (162.570 kredi, %13,73) ve **test** 2015 (283.026 kredi). Zamana göre bölme, modelin
eğitildiği dönemden sonraki başvurularda sınanmasını sağlar; rastgele bölmeye göre gerçek kullanıma daha yakındır.

Doğrulama kümesi, seçimlerin birbirine karışmaması için zamana göre iki yarıya ayrılmıştır:
- **A (Ocak–Haziran 2014, 71.955 kredi):** gradyan artırma modellerinde erken durdurma, hiperparametre aramasının
  amacı, değişken kümesinin seçimi ve kalibratörün uydurulması.
- **B (Temmuz–Aralık 2014, 90.615 kredi):** model kollarının karşılaştırılması, kalibrasyon yönteminin seçimi ve
  risk eşiklerinin seçimi.

Test dosyası (`data/locked/test_2015.parquet`) hazırlama sırasında yazılmış ve o andan sonra hiçbir betik
tarafından okunmamıştır. Dondurma manifestosu bu dosyanın yalnızca boyutunu ve değişiklik zamanını tutar; içeriği
özetlenmez. Test kümesini okuyabilen tek kod yolu `src/evaluation/final_test.py` içindeki kilitli açılış adımıdır
(Bölüm 4.9).
*Kaynak: `src/data/prepare_data.py` (`SPLITS`), `reports/eda_summary.json`, `reports/bureau_metrics.json` (`data`),
`src/evaluation/freeze.py` (`LOCKED_STAT_ONLY`).*

### 3.3 Sızıntı kuralı
Modele yalnızca başvuru anında bilinen bilgiler girer; aksi durumda model, gerçek kullanımda bulunmayacak bilgiyle
iyimser sonuç verir (Kaufman vd., 2012). Kural bir **beyaz liste** olarak uygulanmıştır
(`FEATURE_COLS`); her eğitimden önce `assert_no_leakage()` girdileri bu listeyle ve yasaklı sütunlarla
karşılaştırır, aykırılıkta eğitim durur. İki tür sütun asla model girdisi değildir:
- **Kurumun kendi risk değerlendirmesi:** `grade`, `sub_grade`, `int_rate`, `installment`. Kurum notu (`grade`)
  yalnızca karşılaştırma ölçütü olarak ayrı bir dosyada tutulur (`data/benchmark/grade_benchmark.parquet`).
- **Kredi verildikten sonra oluşan bilgiler:** ödemeler ve tahsilatlar (`total_pymnt*`, `total_rec_*`,
  `recoveries`), son ödeme ve son FICO bilgileri (`last_pymnt_*`, `last_fico_*`), kalan anapara (`out_prncp*`),
  yapılandırma ve uzlaşma alanları (`hardship*`, `settlement*`).

Parasal etki hesabı bu yasaklı sütunların bazılarına ihtiyaç duyar (`funded_amnt`, `total_pymnt`,
`total_rec_prncp`, `recoveries`, `collection_recovery_fee`). Bunlar ayrı bir betikle (`src/data/eval_columns.py`)
yalnızca değerlendirme dosyalarına (`data/benchmark/monetary_*.parquet`) çıkarılır, model kümelerine eklenmez.
Test kümesinin parasal dosyası açılış oturumunda, yalnızca test kimlikleri için üretilir.

Sonradan eklenen her değişken için iki denetim yapılmıştır: (a) Lending Club veri sözlüğüne göre başvuru anında
biliniyor mu; (b) eğitim kümesinde tek başına ROC-AUC'si 0,80'in altında mı (`single_feature_auc_check`). Aday
büro alanlarında en yüksek tek değişkenli ROC-AUC 0,578'dir; şüpheli aday çıkmamıştır. Kredi sonrası güncellenen
alanlar (ör. `last_credit_pull_d`) aday listesine alınmamıştır.
*Kaynak: `src/data/leakage.py`, `tests/test_leakage.py`, `src/data/eval_columns.py`,
`reports/features/feature_selection.json` (`single_feature_auc_max`, `suspicious_candidates`).*

### 3.4 Keşifsel analiz
Keşifsel analiz yalnızca eğitim ve doğrulama kümelerinde yapılmıştır: eksik değer oranları, sınıf dengesi,
batık oranının yıl, FICO aralığı, kredi amacı ve borç/gelir dilimine göre değişimi, uç değerler.
*Kaynak: `notebooks/01_kesifsel_analiz.ipynb`, `reports/eda_summary.json`, `reports/figures/eda_*.png`.*

---

## 4. Yöntem

### 4.1 Değişkenler ve ön işleme
**Temel küme (13 girdi):** kredi tutarı, yıllık gelir, borç/gelir oranı, çalışma süresi, ev sahipliği, kredi
amacı, FICO aralığının alt ve üst değeri, açık hesap sayısı, son 2 yıldaki gecikme sayısı, döner kredi kullanım
oranı, son 6 aydaki sorgu sayısı ve en eski kredi hesabının tarihi. **Büro alanları (20 girdi):** başvuru anında
çekilen kredi raporundan gelen hesap, limit, bakiye ve süre bilgileri (Bölüm 4.3). Ana model toplam 33 girdi
kullanır.

Dönüşümler bir scikit-learn `Pipeline` içinde tanımlıdır (Pedregosa vd., 2011). Özel dönüştürücüler parametrelerini **yalnızca eğitim
kümesinde** öğrenir (`fit`), doğrulama ve test kümelerinde yalnızca uygulanır (`transform`):

| Değişken | Dönüşüm |
|---|---|
| Yıllık gelir | logaritma; eğitimin %99 diliminde üstten kırpma (sınır eğitimden) |
| Çalışma süresi | "< 1 year" → 0, "10+ years" → 10; eksikse ayrı gösterge |
| Ev sahipliği | NONE ve ANY → OTHER; tek-sıcak kodlama |
| Kredi amacı | tek-sıcak kodlama; eğitimde 200'den az kaydı olan seviyeler tek "seyrek" sütunda |
| FICO | alt ve üst değerin ortalaması |
| Döner kredi kullanımı | metinse "%" atılıp sayıya çevrilir |
| Hesap yaşı | en eski kredi hesabı ile veriliş tarihi arasındaki ay farkı; veriliş tarihi sonra düşürülür |
| Tutar / gelir | türetilmiş oran |
| Büro alanları | eğitim medyanıyla doldurma + her alan için eksiklik göstergesi |

Sayısal eksikler eğitim medyanıyla, kategorik eksikler "bilinmiyor" seviyesiyle doldurulur. Eğitimde görülmemiş
kategori seviyeleri seyrek sütuna düşer. Ölçekleme yalnızca lojistik regresyonda uygulanır; ağaç modelleri ham
ölçekle çalışır.
*Kaynak: `src/models/preprocessing.py` (`DEFAULT_MIN_FREQUENCY = 200`, `CLIP_QUANTILE = 0.99`),
`reports/preprocessing_params.json`, `tests/test_preprocessing.py`.*

### 4.2 Modeller
**Lojistik regresyon (temel çizgi):** 13 temel girdi (kodlama sonrası 30 sütun), L2 düzenlileştirme (C = 1),
lbfgs çözücü, sınıf ağırlığı `balanced`. Sınıf ağırlığı olasılıkları gerçek batık oranının üstüne kaydırdığından
bu kolda olasılıklar kalibre değildir; kol yalnızca sıralama ölçütleriyle karşılaştırılır.

**Gradyan artırma:** XGBoost (Chen ve Guestrin, 2016) ve LightGBM (Ke vd., 2017) aynı ön işleme hattıyla, sınıf ağırlıklı (`scale_pos_weight`, eğitimdeki
sağlam/batık oranı 7,04) ve ağırlıksız olarak dört biçimde eğitilmiştir. Ağaç sayısı doğrulama A'da erken
durdurmayla (en çok 2.000 ağaç, 100 tur sabır, ölçüt ROC-AUC) belirlenmiştir. Ağırlıklandırma B'de ayırt etme
gücünü artırmamış (LightGBM ROC-AUC ağırlıklı 0,6570, ağırlıksız 0,6582), ortalama tahmini gözlenen 0,141 oranın
çok üstüne (0,479) kaydırmıştır; bu yüzden ağırlıksız LightGBM, doğrulama B'deki ROC-AUC'ye göre aday ana
model olmuştur. Sabit parametreler: öğrenme hızı 0,05, 31 yaprak, yaprakta en az 100 kayıt, satır ve sütun alt
örneklemesi 0,8, L2 = 1.

**Hiperparametre araması:** Optuna (Akiba vd., 2019; TPE örnekleyici, tohum 42) ile model başına 10 deneme; amaç doğrulama A'da
ROC-AUC, her denemede A'da erken durdurma (en çok 1.500 ağaç). Önceden yazılmış kural: ayarlı model, mevcut ana
modeli ancak B'deki ROC-AUC farkının %95 alt ucu sıfırın üstündeyse geçer. Farklar −0,0003 [−0,0013; +0,0008]
(XGBoost) ve +0,0001 [−0,0009; +0,0011] (LightGBM) çıktığı için ayarlı modeller benimsenmemiş, sabit parametreler
korunmuştur.
*Kaynak: `src/models/train_baseline.py`, `train_gbm.py`, `tune.py`, `train_tuned.py`;
`reports/baseline_metrics.json`, `reports/gbm_metrics.json`, `reports/tuned_metrics.json`,
`reports/calibration_metrics.json` (`tuning_note`).*

### 4.3 Değişken kümesinin genişletilmesi
Temel kümeye eklenecek alanlar, başvuru anındaki kredi raporundan gelen 48 aday (12 kredi geçmişi, 36 büro alanı)
ve eyalet arasından seçilmiştir. Kümeler (temel; + geçmiş; + geçmiş ve büro; + eyalet) ile adayların önem sırasına
göre en önemli 5, 10, 15 ve 20 alanı içeren kümeler aynı LightGBM ayarlarıyla eğitilmiş ve **doğrulama A'da**
karşılaştırılmıştır; B yalnızca teyit için kullanılmıştır. Kuralın seçtiği küme (A'da en yüksek ROC-AUC) tüm
adaylar ve eyaletti. Kayıtlı karar bu kuraldan iki noktada sapar ve gerekçesi yazılmıştır:
- Eyalet dışarıda bırakıldı: katkısı +0,0007 [−0,0007; +0,0021] ile anlamsızdı ve coğrafi değişken adillik riski
  taşır.
- 48 alan yerine en önemli 20 alan alındı: tam kümeye göre −0,0024 [−0,0039; −0,0009] kayıp, başvuru formunun ve
  API'nin yükünü azaltmak için kabul edildi.

Yeni küme, önceki ana modelle (13 girdili ağırlıksız LightGBM) B'de eşli yeniden örneklemeyle karşılaştırılmış,
ROC-AUC farkı +0,0226 [+0,0198; +0,0254] çıkmış ve aynı kuralla (%95 alt uç > 0) ana model `lgbm_bureau20`
olmuştur (erken durdurmayla 218 ağaç).
*Kaynak: `src/data/candidates.py`, `src/models/feature_selection.py`, `src/models/train_bureau.py`;
`reports/features/feature_selection.json`, `reports/features/feature_decision.json`,
`reports/bureau_metrics.json` (`main_model`).*

### 4.4 Kalibrasyon
Risk grupları ve parasal etki doğrudan olasılıklara dayandığından ana modelin olasılıkları kalibre edilmiştir.
İki yöntem denenmiştir: Platt ölçeklemesi (sigmoid; Platt, 1999) ve izotonik regresyon (Zadrozny ve Elkan, 2002);
ağaç topluluklarında kalibrasyon gereği için bkz. Niculescu-Mizil ve Caruana (2005). İkisi de **doğrulama A'da uydurulmuş,
B'de değerlendirilmiştir**; önceden yazılmış seçim kuralı B'de en düşük Brier puanıdır (eşitlikte log kayıp).
Seçilen yöntem Platt'tır. Modele eklenen kalibratör yalnızca A'da uydurulan kalibratördür; 2014'ün tamamında
yeniden uydurulmamıştır. Böylece B, eşik seçimi için kalibratörün görmediği veri olarak kalmıştır. Platt dönüşümü
tekdüze olduğu için sıralamayı, dolayısıyla ROC-AUC ve KS'yi değiştirmez.
*Kaynak: `src/models/calibrate.py`, `reports/calibration_metrics.json` (`setup.selection_rule`, `selected`),
`tests/test_calibrate.py`.*

### 4.5 Risk grupları ve eşik seçimi
Kalibre olasılık iki eşikle üç gruba bölünür: p < düşük → **Düşük**, düşük ≤ p < yüksek → **Orta**,
p ≥ yüksek → **Yüksek**. Yüksek grup red politikasını tanımlar (Yüksek → red, diğerleri → kabul).

**Net kâr** 1.000 $ anapara başına hesaplanır. Kabul edilen sağlam bir kredinin katkısı gerçekleşen gelirdir
(toplam ödeme − fonlanan anapara); kabul edilen batık bir kredinin katkısı −LGD × fonlanan anaparadır. Payda,
kümedeki bütün kredilerin fonlanan anapara toplamıdır.

**Kayıp oranı (LGD)** eğitim kümesindeki batık kredilerde ölçülmüştür. Tanım anapara kaybıdır: Σ(fonlanan anapara −
geri ödenen anapara − batık sonrası tahsilat + tahsilat masrafı) / Σ fonlanan anapara. Batık kredinin temerrütten
önce ödediği faiz gelir sayılmaz. Değer 0,5212'dir ve dondurulmuştur.

**Eşikler doğrulama B'de**, skorların kapsadığı aralıkta 0,0001 adımlı bir ızgarada (artı "hiç red yok" seçeneği
1,0) seçilmiştir:
- **Yüksek eşik:** B'de net kârı en yüksek yapan değer (eşitlikte büyük olan). Sonuç: 0,2643.
- **Düşük eşik:** yüksek eşiği aşmayan ve Düşük grubun B'deki batık oranını %7'nin altında tutan en büyük değer.
  Sonuç: 0,1075.

Eşikler kalibratörün uydurulduğu A'da değil B'de seçildiği için birbirine karışmamıştır. Ancak B'deki kâr sonuçları
eşik seçiminin yapıldığı kümede ölçüldüğünden iyimserdir; bu yüzden B'deki kâr sayıları yalnızca prova olarak
raporlanır.
*Kaynak: `src/evaluation/profit.py`, `reports/profit_metrics.json` (`profit_definition`, `lgd`, `setup`),
`models/artifacts/model_card.json` (`thresholds`, `thresholds_info`), `tests/test_profit.py`.*

### 4.6 Değerlendirme ölçütleri
- **ROC-AUC:** modelin rastgele seçilmiş bir batık krediye rastgele seçilmiş bir sağlam krediden daha yüksek
  olasılık verme oranı (sıralama gücü).
- **KS:** batık ve sağlam kredilerin skor dağılım fonksiyonları arasındaki en büyük fark.
- **Brier puanı:** olasılık ile gerçekleşen sonuç arasındaki farkın karesinin ortalaması (Brier, 1950).
- **ECE (beklenen kalibrasyon hatası):** 10 eşit genişlikli kutuda |gözlenen oran − ortalama tahmin| değerlerinin
  kutu payıyla ağırlıklı toplamı (Naeini vd., 2015). Güvenilirlik eğrisi 10 eşit sayılı kutuyla çizilir.
- **Yüksek grup duyarlılığı:** batık kredilerin Yüksek gruba düşen payı.
- **Yüksek / Düşük oranı (H5):** Yüksek grubun gözlenen batık oranının Düşük grubunkine oranı.

**Güven aralıkları** 1.000 yeniden örneklemeyle (yerine koyarak, tohum 42) yüzdelik yöntemle %95 olarak
hesaplanır (Efron ve Tibshirani, 1993). Bütün ölçütler aynı örneklemleri kullanır; tek sınıflı örneklem atlanır.
*Kaynak: `src/evaluation/metrics.py`, `tests/test_metrics.py`.*

### 4.7 Kurum notuyla karşılaştırma protokolü (H4)
Protokol test açılmadan önce yazılmış, doğrulamada prova edilmiş ve dondurulmuştur:
1. **Aynı red oranı:** model, yüksek eşiğin üstündeki başvuruları reddeder. Kurum notu aynı red oranına ulaşana
   kadar en kötü nottan (G) başlayarak reddeder; sınırdaki not sınıfından orantılı pay alınır.
2. **Ölçütler:** ROC-AUC, KS (kurum notu A = 1 … G = 7 sıra puanı olarak) ve 1.000 $ başına net kâr (Bölüm 4.5).
   Fark = model − kurum notu.
3. **Eşli yeniden örnekleme:** 1.000 örneklemin her birinde aynı krediler iki puanlayıcıya da verilir. Not
   tarafının red oranı her örneklemde modelin o örneklemdeki red oranına yeniden eşitlenir. %95 yüzdelik aralık.
4. **DeLong sınaması:** ilişkili iki ROC eğrisinin alanları için (DeLong vd., 1988), hızlı algoritmayla (Sun ve Xu,
   2014; bağlar orta sırayla). Yeniden örnekleme sonucunun denetimidir.
5. **Karar kuralı:** ROC-AUC farkının **ve** net kâr farkının %95 alt ucu sıfırın üstündeyse **ve** DeLong tek
   yönlü p < 0,05 ise H4 desteklenir. KS raporlanır, karara girmez.

Kayıp oranı ve eşikler model kartından okunur; LGD eğitimden yeniden hesaplanıp kartla uyuştuğu denetlenir.
*Kaynak: `src/evaluation/compare.py`, `src/evaluation/grade_benchmark.py` (`encode_grade`),
`reports/compare_metrics.json`, `tests/test_compare.py`.*

### 4.8 Parasal etki (H8)
Aynı kredi kümesinde üç politika karşılaştırılır: **tümünü kabul**, **model** (Yüksek → red) ve aynı red oranında
**kurum notu**. Her politika için faiz geliri, kayıp, **önlenen kayıp** (reddedilen batık kredilerin kaybı),
**kaçırılan gelir** (reddedilen sağlam kredilerin geliri) ve net kâr 1.000 $ anapara başına hesaplanır. Kayıp iki
tabanda verilir: dondurulmuş LGD varsayımıyla ve kredilerin gerçekleşen anapara kaybıyla. Farkların (model −
tümünü kabul, model − kurum notu) %95 aralıkları 1.000 eşli yeniden örneklemeyle hesaplanır. Fonlama maliyeti,
işletme gideri ve paranın zaman değeri hesaba katılmaz.
*Kaynak: `src/evaluation/monetary.py`, `reports/monetary_metrics.json` (`definitions`), `tests/test_monetary.py`.*

### 4.9 Dondurma ve test açılışı
Test açılmadan önce model, eşikler ve protokol dondurulmuştur. Dondurma manifestosu şunların SHA-256 özetlerini
tutar: ana model ve temel model dosyaları, H2'deki iki karşılaştırma kolunun dosyaları (lojistik regresyon ve 13
girdili LightGBM; yeniden eğitilmeden mevcut dosyalarıyla), eşikler, LGD ve tanımı, protokol kodunu oluşturan 13
dosya (satır sonları normalleştirilerek) ve 5 veri dosyası. Kilitli test dosyasının yalnızca boyutu ve değişiklik
zamanı kaydedilir. `python -m src.evaluation.freeze --verify` herhangi bir farkı listeler. Dondurma bir kez,
gerekçesiyle yenilenmiştir (T8.2: H2 kolları ve son değerlendirme kodu eklendi; model, eşik, kalibratör ve LGD
değişmedi).

Son değerlendirme `src/evaluation/final_test.py` ile yapılır. Betik doğrulamada kuru çalıştırılmış ve 12 denetimde
önceki görevlerin ölçüt dosyalarıyla birebir aynı sayıları üretmiştir. Test yolu üç kilitle korunur: tam onay
metni, dondurma denetiminin uyuşması ve tek çalıştırma kuralı (sonuç dosyası varsa betik yeniden çalışmaz).
Test dosyası okunduktan sonra kayıt sayısı (283.026), yıl (hepsi 2015), yinelenen kimlik ve eğitim/doğrulamayla
ortak kimlik denetlenir. Sonuç ne olursa olsun yeniden çalıştırma ve model, eşik, kalibratör ya da yöntem
değişikliği yapılmaz; sapmalar açılış planının "Sapmalar" bölümüne yazılır.
*Kaynak: `src/evaluation/freeze.py`, `reports/freeze/freeze_manifest.json`, `src/evaluation/final_test.py`,
`reports/final_test_dryrun/dryrun_results.json`, `docs/test_acilis_plani.md`, `tests/test_freeze.py`,
`tests/test_final_test.py`.*

### 4.10 Açıklanabilirlik (H6)  *(Dila'ya kalan)*
SHAP gerekçe servisinin yöntemi Dila tarafından yazılacaktır. Model tarafından tek not: gerekçeler kalibratörün
içindeki ham ağaç modelinden, log-oran ölçeğinde hesaplanır (`docs/model_karti.md` Bölüm 6).

### 4.11 Doğrulamadaki ek ölçümler
Test açılmadan önce dondurulmuş model doğrulamada şu açılardan ölçülmüştür. Hiçbirinde model, eşik ya da
kalibratör değiştirilmemiştir; bulgular model kartında sınırlılık olarak yazılıdır (Bölüm 7).
- **Zaman içinde kararlılık:** 2014'ün dört çeyreğinde ROC-AUC (%95 aralık), KS, grup payları ve batık oranları.
  Ç1–Ç2 kalibratörün, Ç3–Ç4 eşiklerin seçildiği yarıdadır; hiçbir çeyrek tamamen dış veri değildir.
  *`src/evaluation/stability.py`*
- **Nüfus kararlılık endeksi (PSI):** skor için referans 2014 Ç1, değişkenler için eğitim kümesi. Kutular yalnızca
  referanstan kurulur (10'luk dilimler; eksik ve görülmemiş değerler ayrı kutu); uyarı sınırı 0,10. Testteki
  çeyreklerin skor PSI'ı aynı referans kutularıyla ölçülür (Siddiqi, 2017). *`src/evaluation/psi.py`*
- **Eşik duyarlılığı:** LGD %40 / %50 / %60 / %70 varsayımlarında en kârlı yüksek eşik ve dondurulmuş eşikle fark;
  düşük eşik kuralının çeyrek bazında denetimi. *`src/evaluation/sensitivity.py`*
- **Girdi aralıkları:** eğitimin %0,1–%99,9 dilimlerinden her girdi için uyarı aralığı (arka uçta uyarı olarak
  kullanılır). *`src/data/input_ranges.py`*
- **Alt gruplar:** kredi amacı (doğrulamada 1.000'den az kaydı olanlar birleştirilerek), yıllık gelir ve kredi
  tutarı dilimleri. Dilim sınırları eğitimin üçte birlik dilimlerinden alınıp yuvarlanmış (gelir 48.000 / 75.000 $,
  tutar 8.000 / 14.000 $) ve doğrulamaya bakılmadan sabitlenmiştir. Her alt grupta ROC-AUC (%95 aralık), ortalama
  tahmin ile gözlenen batık oranı (ortalama tahmin gözlenen oranın %95 aralığı dışındaysa "anlamlı fark") ve H5
  oranı. *`src/evaluation/subgroup.py`*

---

## Kaynakça (taslak)
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*,
  78(1), 1–3.
- DeLong, E. R., DeLong, D. M., Clarke-Pearson, D. L. (1988). Comparing the areas under two or more correlated
  receiver operating characteristic curves: a nonparametric approach. *Biometrics*, 44(3), 837–845.
- Efron, B., Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. Chapman & Hall, New York.
- Kaufman, S., Rosset, S., Perlich, C., Stitelman, O. (2012). Leakage in data mining: formulation, detection, and
  avoidance. *ACM Transactions on Knowledge Discovery from Data*, 6(4), 15.
- Ke, G., Meng, Q., Finley, T. vd. (2017). LightGBM: a highly efficient gradient boosting decision tree. *Advances
  in Neural Information Processing Systems 30*.
- Chen, T., Guestrin, C. (2016). XGBoost: a scalable tree boosting system. *Proceedings of the 22nd ACM SIGKDD
  International Conference on Knowledge Discovery and Data Mining*, 785–794.
- Akiba, T., Sano, S., Yanase, T., Ohta, T., Koyama, M. (2019). Optuna: a next-generation hyperparameter
  optimization framework. *Proceedings of the 25th ACM SIGKDD*, 2623–2631.
- Mitchell, M., Wu, S., Zaldivar, A. vd. (2019). Model cards for model reporting. *Proceedings of FAT\* '19*,
  220–229.
- Naeini, M. P., Cooper, G., Hauskrecht, M. (2015). Obtaining well calibrated probabilities using Bayesian
  binning. *Proceedings of the 29th AAAI Conference on Artificial Intelligence*, 2901–2907.
- Niculescu-Mizil, A., Caruana, R. (2005). Predicting good probabilities with supervised learning. *Proceedings
  of the 22nd International Conference on Machine Learning*, 625–632.
- Pedregosa, F., Varoquaux, G., Gramfort, A. vd. (2011). Scikit-learn: machine learning in Python. *Journal of
  Machine Learning Research*, 12, 2825–2830.
- Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood
  methods. *Advances in Large Margin Classifiers*, MIT Press, 61–74.
- Siddiqi, N. (2017). *Intelligent Credit Scoring: Building and Implementing Better Credit Risk Scorecards*
  (2. baskı). Wiley, Hoboken.
- Sun, X., Xu, W. (2014). Fast implementation of DeLong's algorithm for comparing the areas under correlated
  receiver operating characteristic curves. *IEEE Signal Processing Letters*, 21(11), 1389–1393.
- wordsforthewise. All Lending Club loan data [veri seti]. Kaggle.
  https://www.kaggle.com/datasets/wordsforthewise/lending-club
- Zadrozny, B., Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates.
  *Proceedings of the 8th ACM SIGKDD*, 694–699.
