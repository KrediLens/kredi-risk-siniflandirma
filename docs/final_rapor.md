# Kredi Başvurularının Risk Gruplarına Göre Sınıflandırılması

**KrediLens — Final Raporu** · Proje No 78

Dila ALPAY · Tunahan ÖZDİL · Furkan COŞKUN

Fırat Üniversitesi, Bilgisayar Mühendisliği Tasarımı Projesi · Aralık 2026

## Özet

Bu çalışma, bir kredi başvurusunu yalnızca başvuru anında bilinen bilgilerle Düşük, Orta ya da Yüksek risk
grubuna ayıran, sonucunu Türkçe gerekçelerle açıklayan ve web üzerinden kullanılan bir sistem geliştirmiş ve bu
sistemi Lending Club'ın kendi A–G risk notuyla karşılaştırmıştır. Veri, 2007–2015 arasında verilmiş 36 ay vadeli
ve sonucu kesinleşmiş 618.584 krediden oluşur; zamana göre eğitim (2007–2013), doğrulama (2014) ve test (2015)
olarak bölünmüştür. Model, eşikler ve değerlendirme protokolü dondurulduktan sonra test kümesi 10 Aralık 2026'da
bir kez açılmıştır.

Ana model (LightGBM, 33 girdi, Platt kalibrasyonu) 283.026 test kredisinde ROC-AUC = 0,6842 [0,6816; 0,6869]
vermiştir. Dönem başında konan 0,70 hedefi (H3) karşılanmamıştır. Kurumun notu aynı kredilerde 0,6675'te kalmış;
model, aynı red oranında kurum notundan hem ayırt etme gücünde (+0,0167 [+0,0144; +0,0192]) hem net kârda
(1.000 $ anapara başına +2,33 $ [+1,94; +2,68]) üstün çıkmıştır (H4 desteklendi). Yüksek risk grubunun batık
oranı Düşük grubunkinin 4,38 katıdır (H5 sağlandı). Yüksek riskli başvuruların reddi, tümünü kabul etmeye göre
3.624,3 milyon $'lık anaparada 9,9 milyon $ net kazanç sağlardı (H8). Model 2015'te riski ortalamada 1,36 puan
düşük tahmin etmiştir. Sistem her başvuruda üç Türkçe gerekçe üretir (H6) ve yedi sayfalı web uygulaması tek
kullanıcıda tahmini 1 saniyenin altında döndürür (H7; p95 88,8 ms).

*Kaynak: `reports/test/test_results.json`, `reports/test/t01_model_arms.csv`, `t04_grade_compare.csv`,
`t06_risk_groups.csv`, `t09_monetary_policies.csv`, `t10_monetary_diffs.csv`; `reports/eda_summary.json`;
`docs/final_rapor_5_10_h6_h7.md`.*

## 1. Giriş ve araştırma sorusu

### 1.1 Problem
Kredi kurumları her başvuruda başvuranın borcunu ödeyememe (temerrüt) olasılığını tahmin etmek zorundadır. İki
hata türünün de bedeli vardır: yanlış onaylanan kredi anapara kaybına, yanlış reddedilen başvuru faiz gelirinin
kaçmasına yol açar. Bu tahmin uzun süre lojistik regresyona dayalı puan kartlarıyla yapılmıştır (Hand ve Henley,
1997; Siddiqi, 2017). Geniş karşılaştırma çalışmaları ağaç tabanlı topluluk yöntemlerinin çoğu veri kümesinde
daha yüksek ayırt etme gücü verdiğini göstermiştir (Lessmann vd., 2015).

Tahminin kendisi kadar nasıl sunulduğu da önemlidir. Kararı veren kişi kredi uzmanıdır; modelin çıktısı bir
olasılık, bu olasılığın düştüğü risk grubu ve o sonuca yol açan etkenlerdir. Bu nedenle proje yalnızca bir model
değil, modelin gerekçesiyle birlikte kullanıldığı bir uygulama üretmeyi hedeflemiştir.

### 1.2 Araştırma sorusu
Proje tek bir soruya dayanır: **geliştirilen modelin risk grupları, gerçek bir kredi kurumunun (Lending Club)
kendi verdiği A–G risk notundan daha iyi ayırt ediyor mu ve bu fark aynı red oranında ne kadarlık parasal etki
yaratır?**

Sorunun anlamlı olması için model, kurumun kendi değerlendirmesini taşıyan hiçbir bilgiyi kullanmamalıdır. Kurum
notu, alt not, faiz oranı ve taksit tutarı modele verilmemiş; kredi verildikten sonra oluşan bütün alanlar da
dışarıda bırakılmıştır (Bölüm 3.3). Karşılaştırma, model ile kurum notunun aynı oranda başvuruyu reddettiği
durumda yapılır (Bölüm 4.7).

### 1.3 Hedefler
Hedefler dönem başında, veriye bakılmadan ve ölçülebilir biçimde yazılmıştır (Hafta 1 raporu). Ölçütler dönem
boyunca değiştirilmemiştir. H3 bir hedef değerdir; H4 bir başarı ölçütü değil, sınanan hipotezdir ve sonucu ne
olursa olsun raporlanmıştır.

**Tablo 1.** Dönem hedefleri ve kanıtın rapordaki yeri.

| Hedef | Ölçüt (Hafta 1) | Kanıt |
|---|---|---|
| H1 Sızıntısız veri | 36 ay vadeli, 2007–2015 arası verilmiş ve sonuçlanmış krediler; kredi sonrası sütunlar çıkarılmış | Bölüm 3 |
| H2 İki model kolu | Lojistik regresyon ile gradyan artırma aynı test verisinde (2015) | Bölüm 5.2 |
| H3 Ayırt etme gücü | Ana modelin test ROC-AUC değeri en az 0,70 | Bölüm 5.3 |
| H4 Kurum notuyla karşılaştırma (hipotez) | Aynı red oranında ROC-AUC ve net kâr farkı, %95 güven aralığı ve DeLong sınaması | Bölüm 5.4 |
| H5 Anlamlı risk grupları | Yüksek grubun batık oranı Düşük grubunkinin en az 3 katı | Bölüm 5.5 |
| H6 Açıklanabilirlik | Her başvuruda kararı en çok etkileyen 3 gerekçe Türkçe gösterilir | Bölüm 4.10, 5.10.1 |
| H7 Web uygulaması | Yedi sayfa çalışır durumda; tek başvurunun tahmini 1 saniyenin altında | Bölüm 5.10.2, 5.10.3, 6 |
| H8 Parasal etki | Önlenen zarar, kaçırılan gelir ve net etki test verisinde hesaplanmış | Bölüm 5.7 |

*Kaynak: `docs/raporlar/Hafta1_Rapor_KrediLens.pdf` (Bölüm 1.1); `docs/final_rapor_iskelet.md` (Bölüm 2).*

### 1.4 Projenin çıktıları
- **Model:** `lgbm_bureau20_platt`; LightGBM, 33 girdi, Platt kalibrasyonu. Model dosyası, eşikler ve
  değerlendirme kodu test açılmadan önce dondurulmuştur (Bölüm 4.9).
- **Değerlendirme:** test kümesinde tek seferlik çalıştırma; sonuç tabloları düzenlenmeden depoya yazılmıştır
  (Bölüm 5).
- **Uygulama:** FastAPI arka ucu, PostgreSQL veritabanı ve yedi sayfalı Next.js ön yüzü; Docker Compose ile tek
  komutla çalışır (Bölüm 6).
- **Belgeler:** model kartı, test açılış planı, kullanım kılavuzu ve bu rapor.

Sürüm `v1.0.0` etiketiyle işaretlenmiştir.

*Kaynak: `models/artifacts/model_card.json`, `reports/freeze/freeze_manifest.json`, `docker-compose.yml`,
`docs/model_karti.md`, `docs/test_acilis_plani.md`, `docs/kullanim_kilavuzu.md`.*

### 1.5 Raporun düzeni
Bölüm 2 ilgili çalışmaları özetler. Bölüm 3 veriyi, Bölüm 4 yöntemi anlatır. Bölüm 5 test sonuçlarını hedef
sırasıyla verir. Bölüm 6 web uygulamasını, Bölüm 7 sınırlılıkları ve karşılanmayan hedefi tartışır. Bölüm 8
sonucu ve gelecek çalışmaları toplar.

## 2. İlgili çalışmalar

**Kredi puanlamasında istatistiksel sınıflandırma.** Hand ve Henley (1997) tüketici kredisi puanlamasında
kullanılan istatistiksel sınıflandırma yöntemlerini derlemiş; verinin yalnızca onaylanmış başvuruları içermesinden
doğan seçilim sorununu bu alanın temel güçlüklerinden biri olarak ele almıştır. Aynı kısıt bu projenin verisi için
de geçerlidir (Bölüm 3.1, 7.3). Siddiqi (2017) puan kartı geliştirme sürecini ve bankacılıkta yerleşmiş ölçütleri
(KS istatistiği, nüfus kararlılık endeksi) anlatır; projede KS ve PSI bu tanımlarla kullanılmıştır (Bölüm 4.6,
4.11).

**Algoritma karşılaştırmaları.** Lessmann vd. (2015) kredi puanlaması için 41 sınıflandırıcıyı sekiz veri kümesinde
karşılaştırmış, topluluk yöntemlerinin lojistik regresyondan daha yüksek başarı verdiğini, lojistik regresyonun
ise hâlâ makul bir temel çizgi olduğunu bildirmiştir. Grinsztajn vd. (2022) orta büyüklükteki tablo verilerinde
ağaç tabanlı modellerin derin öğrenme yöntemlerinden daha iyi sonuç verdiğini göstermiştir. Bu iki çalışma, projede
temel çizgi olarak lojistik regresyonun, ana model olarak gradyan artırmanın (Chen ve Guestrin, 2016; Ke vd.,
2017) seçilmesinin dayanağıdır. Bu projede aynı 13 girdiyle iki kol arasındaki fark küçük kalmış, kazancın büyük
bölümü ek büro alanlarından gelmiştir (Bölüm 5.2, 5.12).

**Lending Club verisi üzerinde çalışmalar.** Malekipirbazari ve Aksakalli (2015) Lending Club verisinde rastgele
orman modelini FICO puanı ve kurumun kendi notuyla karşılaştırmış ve modelin iyi borçluları belirlemede bunlardan
daha başarılı olduğunu bildirmiştir. Serrano-Cinca vd. (2015) aynı kurumun verisinde temerrüdün belirleyicilerini
incelemiş, kurumun verdiği notun temerrüdü en iyi öngören değişken olduğunu bulmuştur. İkinci bulgu, bu projede
kurum notunun neden güçlü bir karşılaştırma ölçütü olduğunu ve neden modele girdi olarak verilmediğini açıklar.
Bu proje karşılaştırmayı üç yönden genişletir: zamana göre bölünmüş ve bir kez açılan bir test kümesi, aynı red
oranında eşli karşılaştırma ve farkın parasal karşılığı.

**Sızıntı.** Kaufman vd. (2012) hedef değişkenle ilgili bilginin modele kullanım anında elde olmayacak biçimde
girmesini (sızıntı) tanımlar. Lending Club verisinde kredi verildikten sonra oluşan alanlar bu türdendir; projede
beyaz liste ve her eğitimden önce çalışan denetimle dışarıda tutulmuştur (Bölüm 3.3).

**Kalibrasyon.** Risk grupları doğrudan olasılığa dayandığından olasılıkların gözlenen oranlarla uyumu gerekir.
Niculescu-Mizil ve Caruana (2005) artırma yöntemlerinin ürettiği olasılıkların bozuk olabildiğini ve Platt
ölçeklemesi (Platt, 1999) ya da izotonik regresyonla (Zadrozny ve Elkan, 2002) düzeltilebildiğini göstermiştir.
Projede iki yöntem de denenmiş ve Platt seçilmiştir (Bölüm 4.4). Kalibrasyon hatası ECE ile ölçülmüştür (Naeini
vd., 2015).

**Karşılaştırma istatistiği.** Aynı örneklem üzerinde ölçülen iki ROC eğrisinin altındaki alanların farkı için
DeLong vd. (1988) parametrik olmayan bir sınama önermiştir; projede Sun ve Xu'nun (2014) hızlı algoritması
kullanılmıştır. Farkların güven aralıkları eşli yeniden örneklemeyle (Efron ve Tibshirani, 1993) hesaplanmıştır
(Bölüm 4.7).

**Açıklanabilirlik ve belgeleme.** Tek bir tahminin girdilere göre ayrıştırılması için SHAP değerleri (Lundberg ve
Lee, 2017) ve bunların ağaç modelleri için kesin hesabı (Lundberg vd., 2020) kullanılmıştır (Bölüm 4.10). Modelin
amaçlanan kullanımı ve sınırlılıkları model kartı biçiminde belgelenmiştir (Mitchell vd., 2019).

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

### 4.10 Açıklanabilirlik (H6)

**Amaç.** H6 ölçütü (Hafta 1) her başvuruda 3 Türkçe gerekçedir. Kullanıcıya risk grubunun yanında, bu sonuca en
çok hangi bilgilerin, hangi yönde etki ettiği gösterilir. Gerekçe her tahminde arka uçta hesaplanır, API yanıtında
döner ve tahminle birlikte veritabanına kaydedilir.
*Kaynak: `backend/app/explain.py`, `backend/app/model_service.py`.*

**Yöntem: SHAP değerleri.** Her başvuru için her değişkenin katkısı SHAP değeriyle ölçülür (Lundberg ve Lee,
2017). SHAP, oyun kuramındaki Shapley değerine dayanır ve yerel doğruluk özelliğini taşır: taban değer (modelin eğitim
verisine göre beklenen ham çıktısı) ile o başvurudaki bütün katkıların toplamı, modelin o başvuru için verdiği
çıktıya tam olarak eşittir. Ağaç modellerinde bu değerler TreeSHAP algoritmasıyla yaklaşıklık olmadan, polinom
sürede hesaplanır (Lundberg vd., 2020). Arka uç bunun için LightGBM'in kendi uygulamasını kullanır
(`predict(..., pred_contrib=True)`); sonuç `shap` paketindeki `TreeExplainer`'ın ağaç yolu bağımlı (path-dependent)
hesabıyla aynıdır ve ayrı bir paket gerekmez. Bu hesapta bir değişken "bilinmiyor" sayıldığında ağacın hangi dala
gideceği, eğitim verisinin o dallara düşen payıyla ağırlıklandırılır. Kod XGBoost (`pred_contribs`) ve lojistik
regresyon (katsayı × ön işlenmiş değer) için de aynı biçimde katkı üretir; final sisteminde kullanılan yalnızca
LightGBM yoludur.
*Kaynak: `backend/app/explain.py` (`build_contrib_fn`).*

**Hangi model açıklanır.** Dondurulmuş ana model, kalibratörle sarılmış bir hattır: Platt kalibrasyonu
(`CalibratedClassifierCV`, sigmoid) içinde dondurulmuş ön işleme + LightGBM hattı (218 ağaç). Gerekçe
kalibratörün içindeki LightGBM'den, onun ham çıktısı olan **log-oran** ölçeğinde hesaplanır. Kalibratör
ağacın bu ham log-oran çıktısını (f) girdi olarak alır ve kalibre olasılığı 1 / (1 + exp(a·f + b)) olarak verir;
modeldeki katsayılar a = −0,953, b = 0,056'dır. Başka bir deyişle kalibre log-oran, ham log-oranın doğrusal bir
dönüşümüdür (0,953·f − 0,056). Bu yüzden bir katkının yönü (riski artırıyor / azaltıyor) kalibre olasılıkta da
aynıdır ve her katkı 0,953 ile çarpılarak kalibre log-oran ölçeğine çevrilebilir. Katkılar olasılık puanı olarak
okunamaz: aynı log-oran katkısı, başvurunun başlangıç olasılığına göre olasılıkta farklı büyüklükte bir değişime
karşılık gelir.
*Kaynak: `models/artifacts/lgbm_bureau20_platt.joblib` (kalibratörün katsayıları ve girdisi, ağaç sayısı), `backend/app/explain.py`
(`_unwrap`, `_split_pipeline`); model kartı Bölüm 6.*

**Değişken grupları.** Model 33 girdiyi (13 temel alan, 20 kredi raporu alanı; ayrıca kredi geçmişinin uzunluğunu
hesaplamak için başvuru tarihi) ön işlemeden geçirip 68 sütuna çevirir: kategorik alanlar tek sıcak (one-hot) kodlanır, türetilmiş sütunlar eklenir (FICO ortalaması, kredi
geçmişinin ay cinsinden uzunluğu, tutarın gelire oranı) ve eğitimde eksik değeri olan 18 sütun için eksiklik
göstergesi üretilir. Kullanıcıya sütun değil anlaşılır bilgi göstermek için sütun katkıları 33 değişken grubuna toplanır.
SHAP değerleri toplamsal olduğu için bir grubun katkısı, sütunlarının katkılarının toplamıdır ve yerel doğruluk
korunur:
- Ev sahipliği ve kredi amacının bütün tek sıcak sütunları kendi grubunda toplanır.
- FICO alt ve üst değeri tek bir "FICO puanı" grubudur; ilk kredi tarihi "kredi geçmişinin uzunluğu" grubudur;
  tutar/gelir oranı türetilmiş ayrı bir gruptur.
- Bir alanın eksiklik göstergesi o alanın kendi grubuna eklenir. Böylece boş bırakılmış bir alanın etkisi de o
  alanın satırında, değeri "bilinmiyor" olarak görünür.
- Her kredi raporu alanı kendi grubudur; etiketleri değişken seçimindeki açıklamalarla (`feature_decision.json`)
  aynıdır.
*Kaynak: `backend/app/explain.py` (`FEATURE_GROUPS`, `feature_group`, `GROUP_LABELS`); sütun ve grup sayıları
model dosyasının ön işleme çıktısından.*

**Türkçe gerekçe metni.** Her grup için kullanıcının girdiği değer Türkçe biçimde yazılır (ör. "12.500 $",
"%15,5", "730–734", "24 yıl 3 ay", "kiracı"). Gruplar mutlak katkıya göre sıralanır. Özet (`summary`), katkısı
sıfır olmayan ve değeri başvuruda **bilinen** gruplardan mutlak katkısı en büyük üç tanesinin cümlesidir. Cümle
kalıbı sabittir: "⟨değişken⟩ (⟨değer⟩) riski artırıyor." ya da "… riski azaltıyor.". Boş bırakılmış alanlar
("bilinmiyor", gelir 0 iken tutar/gelir oranı için "hesaplanamadı") özete alınmaz: model eksikliğin kendisinden de
öğrenir, ama "X (bilinmiyor) riski azaltıyor" cümlesi kullanıcıya başvurunun bir özelliği gibi okunur. "Son
gecikmeden bu yana geçen ay" alanının boş olması veri kümesinde "kayıtlı gecikme yok" anlamına geldiği için bu
değer bilinen sayılır ve özete girebilir. Yanıttaki tam liste (`factors`) her zaman bütün grupları, boş alanlar
dahil, katkı ve yönleriyle içerir; taban değer ile bu katkıların toplamı modelin çıktısına eşit kalır.
*Kaynak: `backend/app/explain.py` (`display_values`, `Explainer.explain`, `TOP_K = 3`); `backend/README.md`
("Gerekçe" bölümü).*

**Olasılık ölçeğinde gösterim.** Gerekçeye taban değerin kalibre olasılığı da eklenir (`base_probability`; bütün
değişkenler ortalama bir başvurudaki gibiyken modelin vereceği olasılık). Platt kalibratörü log-oranda doğrusal
olduğu için, taban olasılık ile son olasılık arasındaki bütün ara olasılıklar katkılardan tam olarak hesaplanabilir:
katkılar ortak bir k = (logit(p) − logit(p₀)) / Σkatkı katsayısıyla kalibre log-orana çevrilir ve taban değerden
başlayarak sırayla eklenir. Sonuç sayfası bunu bir şelale olarak gösterir: başlangıç olasılığı, mutlak etkisi en
büyük beş grubun her birinin olasılığı kaç puan değiştirdiği, kalan grupların toplam etkisi ve son olasılık. Puanlar
toplanınca son olasılığa tam ulaşılır. Ancak olasılık log-orana göre doğrusal olmadığından, bir grubun kaç puan
tuttuğu kendinden önce eklenen gruplara bağlıdır; ekranda bu sıra mutlak katkı sırasıdır ve kullanıcıya not olarak
yazılır. Taban olasılık Platt (sigmoid) kalibratöründe ya da kalibratörsüz modelde (doğrudan lojistik fonksiyonla)
hesaplanır; izotonik ya da çok katlı kalibrasyonda dönüşüm log-oranda doğrusal olmadığından boş döner ve ekranda
yalnızca göreli çubuklar gösterilir. Bu alandan önce kaydedilmiş tahminlere taban olasılık,
okunurken aynı modelle eklenir.
*Kaynak: `backend/app/model_service.py` (`margin_to_probability`, `with_base_probability`), `backend/app/history.py`,
`frontend/lib/waterfall.ts` (`buildWaterfall`), `backend/tests/test_base_probability.py`.*

**Hata durumu.** Gerekçe tahmini engellemez: gerekçe hesaplanamazsa (ör. desteklenmeyen model türü ya da beklenmeyen
bir hata) olasılık ve risk grubu yine döner, `explanation` alanı boş gelir ve hata günlüğe yazılır.
*Kaynak: `backend/app/model_service.py` (`ModelService.predict`).*

**Doğrulama.** Birim sınamaları şunları denetler: LightGBM, XGBoost ve lojistik regresyonda toplamsallık (taban +
katkılar = ham çıktı), kalibratörlü modelde içteki ağacın açıklanması, sütunların doğru gruba toplanması, Türkçe
değer biçimleri, boş alanların ve sıfır katkıların özete girmemesi, gerekçe hatasında tahminin sürmesi ve gerçek
model varsa çeşitli başvurularda üç bilinen gerekçe. Gerçek modelle 1.000 başvuruluk ölçüm ve örnek gerekçeler
Bölüm 5.10'dadır.
*Kaynak: `backend/tests/test_explain.py`, `scripts/h6_explanations.py`.*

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

## 5. Sonuçlar

Değerlendirme kümesi: Test 2015 (283.026 kredi); çeyrekler:
Test 2015 çeyrekleri. Bütün sayılar `reports/test/` çıktısından betikle doldurulmuştur.

### 5.1 Test açılışının kaydı
Test kümesi 2026-12-10T15:53:58+03:00 tarihinde tek seferde açıldı. Çalıştırmadan önce dondurma denetimi
uyuştu (sağlandı); dondurma manifestosunun SHA-256 değeri
`66c24bbaf22e31789e992f5d2b208ea3993f015aab500438e06816447f696644`, model dosyasınınki `1ee6396a42f9c56f71077a1dac080e9d2f5de9343a3de3beb7ad1a469139eb8c`. Eşikler
0,1075 / 0,2643, kayıp oranı
0,5212; hiçbiri testte yeniden seçilmedi. Sapmalar: plan Bölüm 8.

### 5.2 H2 — Model kolları
Lojistik regresyon (13 girdi) ROC-AUC 0,6531
[0,6504; 0,6560], LightGBM (13 girdi)
0,6575 [0,6547;
0,6603], ana model (LightGBM, 33 girdi, Platt)
0,6842 [0,6816;
0,6869]. KS sırasıyla 0,221,
0,226, 0,266. Kollar arasındaki fark girdi
sayısını da içerir (13 / 13 / 33). LR olasılıkları sınıf ağırlıklı eğitim nedeniyle kalibre değildir
(ECE 0,327); bu kolda yalnızca sıralama ölçütleri karşılaştırılır.

![Model kollarının test ROC-AUC değerleri, %95 güven aralıkları ve 0,70 hedefi.](../reports/final/test/figures/fig01_model_arms.png)

**Şekil 1.** Model kollarının test ROC-AUC değerleri, %95 güven aralıkları ve 0,70 hedefi.

### 5.3 H3 — Ayırt etme gücü
Ana modelin test ROC-AUC'si 0,6842 [0,6816;
0,6869]; 0,70 hedefi sağlanmadı.

### 5.4 H4 — Kurum notuyla karşılaştırma
Aynı red oranında (%7,4) model − kurum notu farkları, 1.000 eşli
yeniden örneklemeyle:
- ROC-AUC: 0,6842 − 0,6675 =
  +0,0167 [+0,0144;
  +0,0192]; DeLong aralığı
  [+0,0143; +0,0191],
  tek yönlü p = 1,9 × 10⁻⁴².
- Net kâr (1.000 $ başına): +2,33 $
  [+1,94; +2,68].
- KS (karara girmez): +0,0041 [−0,0003;
  +0,0099].

Önceden yazılmış kurala göre (iki alt uç > 0 ve DeLong p < 0,05) H4 desteklendi.

![Model ile kurum notu arasındaki eşli farkların dağılımı (aynı red oranı).](../reports/final/test/figures/fig03_grade_compare.png)

**Şekil 2.** Model ile kurum notu arasındaki eşli farkların dağılımı (aynı red oranı).

### 5.5 H5 — Risk grupları
| Grup | Pay | Gözlenen batık oranı | Ortalama tahmin |
|---|---|---|---|
| Düşük | %43,8 | %7,48 | %6,92 |
| Orta | %48,7 | %18,82 | %16,67 |
| Yüksek | %7,4 | %32,77 | %31,94 |

Yüksek / Düşük oranı 4,38 [4,26;
4,51]; 3 kat ölçütü sağlandı. Düşük grubun batık oranı
eşik seçimindeki %7 sınırıyla karşılaştırılır (sınırlılık 6).

![Risk gruplarının payları ve gözlenen batık oranları.](../reports/final/test/figures/fig04_risk_groups.png)

**Şekil 3.** Risk gruplarının payları ve gözlenen batık oranları.

### 5.6 Kalibrasyon
Test kalibratör için tamamen dış veridir. ECE 0,0139, Brier 0,1201;
ortalama tahmin %13,53, gözlenen oran %14,89
(fark −1,36 puan).

![Güvenilirlik eğrisi: tahmin edilen olasılık ile gözlenen batık oranı.](../reports/final/test/figures/fig02_reliability.png)

**Şekil 4.** Güvenilirlik eğrisi: tahmin edilen olasılık ile gözlenen batık oranı.

### 5.7 H8 — Parasal etki
1.000 $ anapara başına net kâr (dondurulmuş kayıp oranıyla): tümünü kabul
44,31 $, model
47,05 $ (red
%7,4), aynı red oranında kurum notu
44,72 $. Modelin red politikası 1.000 $ başına
12,33 $ kaybı önledi,
9,60 $ geliri kaçırdı.
- Model − tümünü kabul: +2,74 $
  [+2,32;
  +3,11]; gerçekleşen kayıpla
  +3,80 $.
- Model − kurum notu: +2,33 $
  [+1,94;
  +2,68]; gerçekleşen kayıpla
  +1,85 $.

Şekil 6, eşiğin tüm değerleri için net kâr eğrisini ve dondurulmuş red eşiğini gösterir; eşik testte seçilmez.

![Red eşiğine göre net kâr eğrisi ve dondurulmuş eşik.](../reports/final/test/figures/fig06_profit_curve.png)

**Şekil 5.** Red eşiğine göre net kâr eğrisi ve dondurulmuş eşik.

![Parasal etki: tümünü kabul, model ve kurum notu politikaları.](../reports/final/test/figures/fig07_monetary.png)

**Şekil 6.** Parasal etki: tümünü kabul, model ve kurum notu politikaları.

### 5.8 Raporlanan ek ölçütler (karara girmez)
KS 0,266 [0,261;
0,271], Brier 0,1201, Yüksek grup
duyarlılığı (batıkların Yüksek gruba düşen payı) %16,3
[%16,0; %16,7].

### 5.9 Çeyrek bazında kararlılık
| Çeyrek | Kayıt | ROC-AUC | Batık oranı | Yüksek payı | Skor PSI (ref. 2014 Ç1) |
|---|---|---|---|---|---|
| Ç1 | 56.568 | 0,6791 | %14,8 | %7,9 | 0,0103 |
| Ç2 | 64.222 | 0,6805 | %15,4 | %7,9 | 0,0100 |
| Ç3 | 73.567 | 0,6878 | %14,6 | %7,2 | 0,0071 |
| Ç4 | 88.669 | 0,6871 | %14,8 | %7,0 | 0,0078 |

Skor PSI'ının referansı 2014'ün ilk çeyreğidir (T7.2 kutuları).

![2015 çeyreklerinde ayırt etme gücü ve grup payları.](../reports/final/test/figures/fig05_quarters.png)

**Şekil 7.** 2015 çeyreklerinde ayırt etme gücü ve grup payları.

### 5.10 H6 ve H7

#### 5.10.1 H6 — Açıklanabilirlik

**Ölçüt (Hafta 1):** her başvuruda 3 Türkçe gerekçe. **Karar: sağlandı.**

Gerekçe servisi dondurulmuş ana model (`lgbm_bureau20_platt`) ile 1.000 başvuruda çalıştırılmıştır. Başvurular
demo veritabanını dolduran üreteçle (`seed_demo.generate`, seed 2026) yapay olarak üretilmiştir; %62,5'inde kredi
raporu alanları doludur. Model 400 başvuruyu Düşük, 498'ini Orta, 102'sini Yüksek risk grubuna koymuştur. H6 bir
model başarımı değil, servisin her başvuruda ne ürettiğinin ölçütüdür. Bu yüzden test kümesi gerekmez; buradaki
sayılar modelin doğruluğu hakkında bilgi vermez.

| Ölçüt | Sonuç |
|---|---|
| Gerekçe üretilen başvuru | 1.000 / 1.000 |
| Özette tam 3 Türkçe cümle | 1.000 / 1.000 |
| Toplamsallık: taban + katkılar = modelin ham log-oran çıktısı (en büyük mutlak fark) | 5,5 × 10⁻⁶ |
| Boş bir alan ilk 3 katkı arasındayken özetten çıkarılan başvuru | 67 |
| Gerekçe hesaplama süresi, ortanca / p95 | 17,0 / 20,0 ms |

Toplamsallık TreeSHAP'ın yerel doğruluk özelliğidir: her başvuruda taban değer ile değişken katkılarının toplamı,
modelin o başvuru için verdiği ham çıktıya eşittir. Ölçülen fark yalnızca yanıttaki katkıların altı ondalığa
yuvarlanmasından gelir. 67 başvuruda boş bırakılmış bir alan (ör. büro alanı "bilinmiyor") katkısıyla ilk üçe
giriyordu. Özete yalnızca başvuruda değeri bilinen alanlar alındığı için bu satırın yerine sıradaki bilinen alan
yazılmıştır. Boş alanın katkısı yanıttaki tam listede (`factors`) görünmeye devam eder.
*Kaynak: `reports/h6/h6_results.json`, `reports/h6/h6_summary.md`; betik `scripts/h6_explanations.py`.*

**Gerekçelerde en sık görülen değişkenler.** Özetlere en sık giren gruplar FICO puanı (başvuruların %64,9'unda),
yıllık gelir (%63,0) ve kredi tutarının gelire oranı (%44,1)'dır. Bunları kredi amacı (%24,8), son 6 aydaki kredi
sorgusu (%18,0) ve kredi tutarı (%17,8) izler. Yön değişkene göre değişir: yıllık gelir özette çoğunlukla riski
azaltan (%82,4), kredi tutarı ise neredeyse her zaman riski artıran (%98,9) gerekçe olarak görünür. Bu dağılım
yapay başvurulardan gelir; gerçek başvuru kitlesindeki dağılım farklı olabilir.
*Kaynak: `reports/h6/h6_results.json` (`summary_groups`).*

**Örnek gerekçeler.** Her risk grubundan, olasılığı o grubun ortancasına en yakın başvuru seçilmiştir. Kullanıcıya
gösterilen özet aynen aşağıdadır:

| Başvuru | Batık olasılığı (grup) | Gerekçe özeti |
|---|---|---|
| Örnek 1 | %7,6 (Düşük) | FICO puanı (730–734) riski azaltıyor. · Son 24 ayda açılan hesap (8) riski artırıyor. · Hesap başına ortalama bakiye (40.808 $) riski azaltıyor. |
| Örnek 2 | %15,3 (Orta) | Son 6 aydaki kredi sorgusu (4) riski artırıyor. · Kredi tutarının gelire oranı (0,59) riski artırıyor. · Son 24 ayda açılan hesap (1) riski azaltıyor. |
| Örnek 3 | %31,8 (Yüksek) | Kredi tutarının gelire oranı (1,08) riski artırıyor. · Yıllık gelir (25.000 $) riski artırıyor. · Son 6 aydaki kredi sorgusu (3) riski artırıyor. |
| Örnek 4, büro alanları boş | %12,4 (Orta) | Döner kredi kullanım oranı (%88,8) riski artırıyor. · Kredi amacı (kredi kartı borcu) riski azaltıyor. · Yıllık gelir (152.000 $) riski azaltıyor. |

Düşük riskli örnekte özet, riski artıran bir etkeni de içerir: gerekçe yalnızca kararı destekleyen değişkenleri
değil, mutlak etkisi en büyük üç değişkeni gösterir. Örneklerin bütün girdileri ve en etkili beş grubun log-oran
katkıları `reports/h6/h6_summary.md`'dedir.
*Kaynak: `reports/h6/h6_results.json` (`examples`).*

**Yorum ve sınırlar.** Gerekçeler kalibratörün içindeki ağaç modelinden, log-oran ölçeğinde hesaplanır (Bölüm
4.10). Platt dönüşümü tekdüze olduğu için bir katkının yönü (riski artırıyor / azaltıyor) kalibre olasılıkta da
aynıdır, ama ham katkının büyüklüğü doğrudan olasılık puanı olarak okunamaz. Sonuç sayfasındaki şelale katkıları
taban olasılıktan başlayarak olasılık puanına çevirir; bir grubun kaç puan tuttuğu kendinden önce eklenen gruplara
bağlıdır (Bölüm 4.10). Gerekçe modelin neye baktığını anlatır, nedensellik
iddia etmez: "FICO puanı riski azaltıyor" cümlesi, puan değişirse kredinin sonucunun değişeceği anlamına gelmez.
Gerekçelerin kullanıcı için anlaşılırlığı bu bölümde ölçülmemiştir.

#### 5.10.2 H7 — Yanıt süresi

**Ölçüt (Hafta 1):** tahmin 1 saniyenin altında döner. **Karar (süre): sağlandı.**

API, Docker Compose ile PostgreSQL ve dondurulmuş gerçek modelle (sahte model kapalı) ayrı bir projede, temiz
veritabanıyla çalıştırılmıştır. Yük betiği gerçek HTTP istekleriyle 1.900 ölçülen başvuru göndermiştir (ayrıca sonuçlara
girmeyen 20 ısınma isteği). Başvurular H6 ile aynı üreteçten gelir (%64,9'u büro alanlı). Her istekte iki süre tutulmuştur:
istemcinin ölçtüğü uçtan uca süre ve API'nin `X-Process-Time-Ms` başlığındaki sunucu süresi. Bu sunucu süresi
girdi doğrulaması, tahmin, gerekçe ve veritabanı kaydını kapsar. Karar, arayüzdeki gerçek akış olan tek kullanıcı,
kayıtlı tahmin (`POST /predict`) aşamasının uçtan uca p95 süresine göre verilmiştir.

| Aşama | Eş zamanlı kullanıcı | İstek | Hata | İstek/sn | Uçtan uca ortanca | p95 | p99 | Sunucu p95 | 1 sn altı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tek kullanıcı, kayıtlı | 1 | 500 | 0 | 16,7 | 55,0 | **88,8** | 116,9 | 82,2 | %100 |
| Tek kullanıcı, kayıtsız | 1 | 200 | 0 | 18,7 | 47,0 | 85,5 | 95,1 | 76,8 | %100 |
| Eş zamanlı, kayıtlı | 5 | 400 | 0 | 17,7 | 276,5 | 384,1 | 451,6 | 353,6 | %100 |
| Eş zamanlı, kayıtlı | 10 | 400 | 0 | 17,5 | 583,6 | 744,1 | 786,9 | 687,4 | %100 |
| Eş zamanlı, kayıtlı | 20 | 400 | 0 | 17,3 | 1.181,8 | 1.586,0 | 1.754,3 | 1.469,9 | %23,3 |

Süreler milisaniyedir. Tek kullanıcıda kayıtlı tahminin p95 süresi 88,8 ms'dir; eşiğin yaklaşık onda biri. Ölçülen
1.900 isteğin hiçbiri hata vermemiştir. Uçtan uca süre ile sunucu süresi arasındaki fark (p95'te yaklaşık 7 ms) istemci,
bağlantı ve yanıtın okunmasından gelir. Kaydın maliyeti küçüktür: kayıtlı ve kayıtsız tahminin ortancaları
arasında 8 ms fark vardır.
*Kaynak: `reports/load_test/h7_results.json`, `reports/load_test/h7_summary.md`; betik `scripts/load_test.py`.*

**Eş zamanlı kullanım.** Saniyedeki istek sayısı bütün düzeylerde 17–18 civarında sabit kalmıştır. API tek bir
uvicorn işçisiyle çalıştığı için istekler sırayla işlenir; eş zamanlı kullanıcı sayısı arttıkça süre bekleme
kadar uzar. 10 kullanıcıya kadar p95 1 saniyenin altındadır; 20 eş zamanlı kullanıcıda p95 1,59 saniyeye çıkar ve
isteklerin yalnızca %23,3'ü 1 saniyenin altında döner. H7 ölçütü tek kullanıcılı akış için tanımlandığından karar
değişmez, ama bu sınır Bölüm 7.4'e gelecek çalışma olarak yazılacaktır. İşçi sayısı API imajının (Dockerfile)
ayarıdır; birden çok işçiyle resmî ölçüm yapılmamıştır.

**Ölçüm koşulları ve sınırlar.** Ölçüm tek bir bilgisayarda yapılmıştır (Windows 11, 12 mantıksal çekirdek,
Docker 29.10.1). İstemci ile sunucu aynı makinededir; ağ gecikmesi yoktur ve istemci aynı işlemciyi paylaşır.
Gerçek bir ağda süreye bağlantı gecikmesi eklenir. Ölçülen kod `main` `aa46a49`, model dosyası SHA-256
`1ee6396a…`'dır (manifestodaki dondurulmuş model). Ölçümden sonra gerekçeye taban olasılık eklenmiştir (Bölüm 4.10);
bu, istek başına tek bir sigmoid hesabıdır ve ölçüm yenilenmemiştir.
*Kaynak: `reports/load_test/h7_results.json` (`environment`, `config`).*

#### 5.10.3 H7 — Yedi sayfa

**Ölçüt (Hafta 1):** web uygulaması 7 sayfadır. **Karar (sayfalar): sağlandı.**

Uygulamada yedi sayfa vardır: ana sayfa, yeni başvuru, başvuru sonucu, başvuru geçmişi, senaryo simülatörü,
portföy paneli ve model karşılaştırma. Yedisi de çalışan yığında açılmakta ve kendi uç noktalarından gelen veriyi
göstermektedir. Bu, sayfaların var olmasıyla değil, aşağıdaki uçtan uca senaryoların geçmesiyle gösterilmiştir.
*Kaynak: `frontend/app/` (sayfa dosyaları), `frontend/lib/nav.ts`.*

**Uçtan uca sınamalar.** Senaryolar Playwright ile yazılmıştır ve tek tek bileşenleri değil, üç servisin
(web, API, PostgreSQL) birlikte çalıştığı yığını sınar: tarayıcı gerçek sayfayı açar, form gerçek API'ye gider,
kayıt gerçek veritabanına yazılır. Yalnızca hata durumları (ör. arka ucun 503 ya da 422 dönmesi, bağlantının
kopması) isteğin yanıtı tarayıcıda değiştirilerek üretilir. On iki dosyada 81 senaryo vardır.

| Dosya | Senaryo | Kapsam |
|---|---:|---|
| `ana-sayfa.spec.ts` | 3 | Servis durumu ve gezinme; arka uç yanıt vermediğinde ileti; "İçeriğe geç" bağlantısı |
| `basvuru.spec.ts` | 11 | Form doğrulaması, 422 alan hataları, bağlantı hatası, kredi raporu alanları, sonuç sayfası |
| `gecmis.spec.ts` | 10 | Geçmiş listesi, sayfalama, boş ve hata durumları; sonucun kayıttan okunması |
| `simulator.spec.ts` | 12 | Kayıtsız tahmin, kaydırıcıda tek istek, geçersiz değerler, sonuçtan açılma, hata durumu |
| `portfoy.spec.ts` | 4 | Sayıların arka uçla aynı olması, süzgeçler, boş ve hata durumları |
| `modeller.spec.ts` | 2 | Sayıların ölçüt uç noktasıyla aynı olması; ölçüt dosyası yokken (503) açıklama |
| `iyilestirmeler.spec.ts` | 10 | Binlik ayırıcı, form taslağının korunması, yazdırma görünümü, terim açıklamaları, 404 sayfası |
| `erisilebilirlik.spec.ts` | 10 | Yedi sayfada kendiliğinden erişilebilirlik denetimi ve yatay taşma |
| `genislikler.spec.ts` | 3 | Yedi sayfa 360, 768 ve 1280 piksel genişlikte |
| `girdi-uyarilari.spec.ts` | 5 | Girdi uyarılarının sonuç sayfasında ve simülatörde gösterimi; denetim yapılamadığında ileti |
| `yavas-ag.spec.ts` | 6 | API yanıtı 1,5 saniye geciktiğinde yer tutucular; yavaş yanıtta çift gönderim olmaması |
| `sinirliliklar.spec.ts` | 5 | Ana sayfadan sınırlılıklar bölümüne bağlantı; küçük işletme notu; portföy grafiğinde taşma |

Senaryolar üç tarayıcı ayarında koşar: masaüstü Chromium, dar ekran (telefon) Chromium ve masaüstü WebKit. Bu
243 koşu eder. Genişlik denetimi genişliği kendisi verdiği için yalnızca masaüstü Chromium'da koşar (6 koşu
atlanır); klavye odağı senaryosu WebKit'te atlanır, çünkü WebKit Tab tuşuyla bağlantılara varsayılan olarak
odaklanmaz. 14 Aralık 2026'da dondurulmuş gerçek modelle çalışan yığına karşı yapılan yerel koşuda 236 koşu
geçmiş, 7'si atlanmış, hiçbiri başarısız olmamıştır. Senaryolar ayrıca her çekme isteğinde sürekli tümleştirmede
sahte modelle koşar.
*Kaynak: `frontend/e2e/`, `frontend/playwright.config.ts`; sayılar `npx playwright test --list` çıktısından
(14 Aralık 2026). Yerel koşu: macOS, Docker Compose (PostgreSQL + API + web), `ALLOW_MOCK_MODEL=0`, model
`lgbm_bureau20_platt`, dal `feature/furkan-kalan-gorevler`.*

**Erişilebilirlik ve ekran genişlikleri.** Erişilebilirlik senaryoları yedi sayfayı, ayrıca hata durumundaki
formu, açık gerekçeyi, açık tabloları ve bulunamayan sayfayı axe ile tarar (WCAG 2.0, 2.1 ve 2.2'nin A ve AA
kuralları ile iyi uygulama kuralları); bir ihlal bile senaryoyu başarısız kılar. Genişlik senaryoları yedi
sayfayı 360, 768 ve 1280 pikselde açar ve üç şeyi denetler: yatay taşma olmaması, hiçbir metnin kesilmemesi ve
dokunma hedeflerinin en az 44 × 44 piksel olması (metin içi bağlantılar, kaydırıcı ve onay kutusu kapsam
dışıdır). Kendiliğinden denetim erişilebilirlik sorunlarının yalnızca bir kısmını yakalar; ekran okuyucuyla elle
deneme yapılmamıştır.
*Kaynak: `frontend/e2e/erisilebilirlik.spec.ts`, `frontend/e2e/genislikler.spec.ts`.*

**Sınırlar.** Sürekli tümleştirmede model dosyası bulunmadığı için uçtan uca senaryolar orada sahte modelle
koşar; gerçek modelle koşu yereldedir ve kendiliğinden yinelenmez. Senaryolar arayüzün doğru çalıştığını
gösterir, modelin doğruluğu hakkında bilgi vermez; olasılık ve gerekçe değerlerinin kendisi değil, arka ucun
yanıtıyla aynı gösterilip gösterilmediği sınanır. Yanıt süresi burada ölçülmez (Bölüm 5.10.2).
*Kaynak: `.github/workflows/ci.yml`, `docker-compose.yml` (`ALLOW_MOCK_MODEL`).*

**Kullanıcı denemesi.** Kullanıcı denemesi yapılmamıştır. Sayfaların kullanılabilirliği yalnızca yukarıdaki
kendiliğinden denetimlerle ve ekip içi gözle denetimle sınanmıştır; ekip dışından kullanıcıların sayfaları ve
gerekçeleri ne kadar kolay anladığı ölçülmemiştir. Bu, H7 için bir sınırlılıktır.

### 5.11 Hedeflerin özeti
H6 ve H7 bu tablonun dışındadır; kararları Bölüm 5.10'dadır.

| Hedef | Ölçü | Değer | %95 aralık | Ölçüt | Karar |
|---|---|---|---|---|---|
| H3 | Ana model ROC-AUC | 0,6842 | [0,6816; 0,6869] | ≥ 0,70 | sağlanmadı |
| H4 | Model − kurum notu ROC-AUC (aynı red oranı) | 0,0167 | [0,0144; 0,0192] | ROC-AUC ve net kâr farkı alt ucu > 0 ve DeLong p < 0,05 | sağlandı |
| H4 | Model − kurum notu net kâr ($ / 1.000 $) | 2,3298 | [1,9411; 2,6824] | alt uç > 0 | sağlandı |
| H5 | Yüksek / Düşük batık oranı | 4,3786 | — | ≥ 3 | sağlandı |
| H8 | Model − tümünü kabul net kâr ($ / 1.000 $, varsayılan LGD) | 2,7373 | [2,3159; 3,1137] | raporlanır | — |
| Kalibrasyon | ECE (dağıtılan kalibratör) | 0,0139 | — | raporlanır | — |
| Kalibrasyon | Ortalama tahmin − gözlenen oran | -0,0136 | — | raporlanır | — |

*Kaynak: `reports/final/test/tables/t00_hypotheses.csv`.*

### 5.12 Bulguların yorumu

**H2 — Kollar.** Ana modelin %95 aralığının alt ucu (0,6816), 13 girdili
LightGBM kolunun üst ucunun (0,6603) üstündedir. Aynı 13 girdiyle
ise ağaç modeli lojistik regresyondan belirgin biçimde ayrılmaz: iki kolun aralıkları örtüşür
([0,6504; 0,6560] ve
[0,6547; 0,6603];
kollar arasında eşli fark hesaplanmamıştır). Ayırt etme gücündeki kazancın büyük bölümü model türünden değil, 20 büro
alanından gelmektedir. Doğrulamada da aynı tablo görülmüştü (Bölüm 4.3).

**H3 — Hedef karşılanmadı.** Ana modelin test ROC-AUC'si 0,6842; aralığın üst ucu
(0,6869) da 0,70'in altındadır. Hedef geriye dönük değiştirilmez. Test değeri doğrulama B'deki
provadan (0,6808) düşük değildir; yani hedefin kaçırılması 2015'te bir bozulmadan
kaynaklanmıyor. Karşılaştırma için Lending Club'ın kendi notu aynı kredilerde 0,6675
ROC-AUC vermiştir. Başvuru anındaki bilgilerle 0,70'e ulaşmak bu veride kurumun kendi notu için de mümkün olmamıştır
(Bölüm 7.2).

**H4 — Hipotez desteklendi.** Önceden yazılmış kuralın üç koşulu da sağlanmıştır: ROC-AUC farkının alt ucu
+0,0144, net kâr farkının alt ucu +1,94 $
ve DeLong tek yönlü p = 1,9 × 10⁻⁴². Yeniden örnekleme ve DeLong
aralıkları birbirine çok yakındır. Farklar doğrulama B provasından küçüktür (ROC-AUC
+0,0227, net kâr +2,81 $).
Eşikler B'de seçildiği için bu beklenen bir durumdur. KS farkının aralığı
([−0,0003; +0,0099]) sıfırı içerir. KS karara
girmez ama kurum notuyla en büyük ayrımın aynı düzeyde olduğunu gösterir. Modelin üstünlüğü bütün skor aralığındaki
sıralamadan ve red kararındaki kârdan gelmektedir.

**H5 — Sağlandı, ancak Düşük grup sınırı aşıldı.** Yüksek / Düşük oranı 4,38 ve aralığın alt
ucu (4,26) 3'ün üstündedir. Buna karşılık Düşük grubun batık oranı
(%7,48), eşik seçilirken konan %7 sınırının üstündedir (B provasında
%7,00). Dört çeyreğin hepsinde de sınırın üstündedir
(%7,37, %7,76,
%7,33, %7,48). Bu, model
kartındaki 6. sınırlılığın (doğrulama Ç4'te görülen aşım) testte doğrulanmasıdır. Eşik değiştirilmemiştir.

**Kalibrasyon — model riski düşük tahmin ediyor.** Test, kalibratör için tamamen dış veridir. 2015'in gözlenen batık oranı
(%14,89) ortalama tahminin (%13,53) üstündedir; fark
−1,36 puan. Fark her çeyrekte aynı yöndedir
(−1,0 puan, −1,6 puan,
−1,2 puan, −1,6 puan). ECE
0,0139 ile B provasının (0,0051) üstündedir. Batık oranının 2014'ten 2015'e
yükselmesi beklenen kaymadır (model kartı, sınırlılık 4). Sıralama ve gruplar bundan etkilenmez, ancak gösterilen
olasılıklar ortalamada iyimserdir.

**H8 — Red politikası testte kâr getirdi.** Model politikası tümünü kabul etmeye göre 1.000 $ başına
+2,74 $ kazandırmıştır
(gerçekleşen kayıpla +3,80 $).
İki aralık da sıfırın üstündedir. Doğrulama A'da (eşik seçimine girmeyen yarı) bu fark sıfırdan ayırt edilemiyordu
(model kartı, sınırlılık 5); testte ise açıkça pozitiftir. Aynı red oranında kurum notuna göre fark
+2,33 $ / 1.000 $ olmuştur. Bu tutarlar fonlama
maliyeti, işletme gideri ve paranın zaman değeri olmadan hesaplanmıştır.

**Yüksek grup duyarlılığı.** Yüksek gruba düşen batık kredilerin payı
%16,3 olmuştur. Red oranı %7,4 ile sınırlı tutulduğu için batıkların çoğu
Orta ve Düşük gruplarda kalır. Model bir sıralama ve önceliklendirme aracıdır; batıkların çoğunu tek başına ayıklamaz.

**Çeyrekler.** 2015 çeyreklerinde ROC-AUC sırasıyla 0,6791, 0,6805,
0,6878 ve 0,6871 olmuş; zaman içinde düşüş görülmemiştir. Skor
PSI'ı her çeyrekte 0,10 uyarı sınırının çok altındadır (en çok Ç1'de 0,0103). Skor
dağılımı kaymamış, kayan şey temel batık oranıdır (yukarıdaki kalibrasyon farkı).

## 6. Web uygulaması

### 6.1 Genel yapı
Sistem üç parçadan oluşur: Next.js ile yazılmış ön yüz (7 sayfa), FastAPI ile yazılmış arka uç (REST API) ve
PostgreSQL 16 veritabanı. Üçü Docker Compose ile tek komutla ayağa kalkar. Ön yüz yalnızca arka uçla konuşur;
model, gerekçe ve veritabanı işlemlerinin tamamı arka uçtadır. Model ayrı bir servis değildir: API açılırken
dondurulmuş model dosyası belleğe bir kez yüklenir ve her tahmin aynı süreç içinde hesaplanır.
*Kaynak: `backend/app/main.py`, `docker-compose.yml`, `backend/Dockerfile`.*

### 6.2 Arka uç
Arka uç Python 3.12 üzerinde FastAPI, girdi doğrulaması için Pydantic 2, veritabanı için SQLAlchemy 2 ile
yazılmıştır. Model kütüphanelerinin sürümleri (scikit-learn 1.9.1, LightGBM 4.7.0, pandas 3.1.2, NumPy 2.5.5,
joblib 1.6.0) modelin kaydedildiği sürümlere sabitlenmiştir; joblib dosyası sürüme duyarlıdır.
*Kaynak: `backend/requirements.txt`, `backend/Dockerfile`, model kartı Bölüm 7.*

**Uç noktalar.**

| Uç nokta | Görev |
|---|---|
| `GET /health` | Servis, veritabanı ve model durumu (yüklü model sürümü, sahte model mi) |
| `POST /predict` | Başvuruyu alır; batık olasılığı, risk grubu, Türkçe gerekçe ve girdi uyarılarını döndürür ve kaydeder |
| `POST /predict?save=false` | Aynı hesap, veritabanına yazmadan (simülatör sayfası) |
| `GET /applications` | Kayıtlı başvurular, en yeniden eskiye, sayfalı |
| `GET /applications/{id}` | Tek başvurunun girdileri ve son tahmini |
| `GET /stats/summary` | Portföy özeti: risk grubu dağılımı, ortalama olasılık, günlük sayılar; tarih ve model sürümü süzgeçleri |
| `GET /models/metrics` | Doğrulama ölçütleri (model ekibinin ölçüt dosyasından) |
| `GET /models/test-results` | Test kümesi 2015 sonuçları: H2–H5, H8, kalibrasyon, risk grupları, çeyrekler |

*Kaynak: `backend/app/main.py`, `backend/README.md`.*

**Bir tahminin yolu.** `POST /predict` isteği şu adımlardan geçer:
1. *Doğrulama.* Pydantic şeması 33 girdinin türünü ve yalnızca anlamsız değerleri reddeden katı sınırlarını
   denetler (ör. negatif gelir, 300–850 dışındaki FICO, FICO alt değerinin üst değerden büyük olması). İlk kredi
   tarihinin başvuru tarihinden sonra olması da reddedilir. Bu hatalar 422 döner. 20 kredi raporu alanı, çalışma
   süresi ve döner kredi kullanımı boş bırakılabilir.
2. *Tahmin.* Girdi, modelin beklediği ham biçime (33 girdi ve başvuru tarihi) çevrilir; dondurulmuş hattın
   ön işlemesi ve kalibre modeli batık olasılığını verir.
3. *Risk grubu.* Olasılık, model kartındaki dondurulmuş eşiklerle (düşük 0,1075, yüksek 0,2643) Düşük / Orta /
   Yüksek grubuna ayrılır.
4. *Gerekçe.* SHAP katkıları, üç cümlelik Türkçe özet ve ön yüzün olasılık şelalesi için taban olasılık
   üretilir (Bölüm 4.10). Gerekçe hatası tahmini engellemez.
5. *Girdi uyarıları.* Değerler, model ekibinin eğitim verisinden çıkardığı olağan aralıklarla (eğitimin
   %0,1–%99,9 dilimleri) karşılaştırılır. Aralık dışındaki değer isteği reddetmez; yanıtta uyarı olarak döner,
   çünkü model böyle bir değerde eğitim verisinin dışına çıkmaktadır.
6. *Kayıt.* Başvuru ve tahmin, tek bir işlemde iki tabloya yazılır (`save=false` ise bu adım atlanır).

*Kaynak: `backend/app/main.py` (`predict`), `backend/app/schemas.py`, `backend/app/model_service.py`,
`backend/app/input_warnings.py`; aralık tablosu `reports/input_ranges.json`.*

**Model yükleme ve eşikler.** Model dosyasının yolu ve model kartı ortam değişkenleriyle verilir
(`MODEL_PATH`, `MODEL_CARD_PATH`). Karttaki eşikler, belirli bir kalibre modelin olasılıkları için seçildiğinden
yalnızca kartın `model_sha256` değeri yüklenen dosyanın SHA-256 özetiyle eşleşirse kullanılır; eşleşmezse geçici
eşiklere düşülür, yanıtta `thresholds_provisional: true` görünür ve günlüğe hata yazılır. Böylece başka bir model
dosyası yanlışlıkla yüklenirse dondurulmuş eşikler ona uygulanmaz. Model dosyası git'e girmez; dosya yoksa geliştirme için basit bir sahte model çalışır ve her yanıtta
`is_mock_model: true` görünür. Ölçümlerde ve gösterimde sahte model kapatılır (`ALLOW_MOCK_MODEL=0`).
*Kaynak: `backend/app/model_service.py` (`from_settings`, `_load_thresholds`), `backend/app/config.py`.*

**Veritabanı.** İki tablo vardır. `applications` başvurunun 33 girdisini, başvuru tarihini ve isteğin numarasını
tutar. `predictions` her tahmini ayrı satır olarak tutar: olasılık, risk grubu, model sürümü, sahte model olup
olmadığı, tahmin anındaki eşikler ve gerekçenin tamamı (JSON). Eşiklerin ve model sürümünün her satırda tutulması,
eşik ya da model değiştiğinde eski tahminlerin hangi koşulda üretildiğinin bilinmesini sağlar; portföy özeti bu
alanlara göre süzülebilir. API açılırken eksik tablolar oluşturulur ve sonradan eklenen boş bırakılabilir sütunlar
var olan veritabanına eklenir (ör. kredi raporu alanları); sütun silinmez, tür değiştirilmez. Sınamalar bellek
içi SQLite ile çalışır.
*Kaynak: `backend/app/db.py` (`Application`, `Prediction`, `add_missing_columns`), `backend/app/stats.py`.*

**Hata yanıtları ve günlük.** Her isteğe bir istek numarası verilir (istemci `X-Request-ID` gönderirse o
kullanılır) ve yanıt başlığında geri döner. Bütün hata yanıtları aynı gövdeyle döner:
`{"detail": ..., "request_id": ...}`. İstemci hataları (4xx) günlüğe uyarı, sunucu hataları (5xx) hata
olarak, istek numarasıyla yazılır; ön yüz hata iletisinde bu numarayı gösterir, böylece günlükteki satır bulunabilir. 422
yanıtlarında gönderilen değerler gövdede geri yansıtılmaz. Her yanıtta sunucuda geçen
süre `X-Process-Time-Ms` başlığında döner; H7 ölçümü bu değeri kullanır (Bölüm 5.10).
*Kaynak: `backend/app/errors.py`, `backend/app/main.py` (istek numarası ara katmanı), `frontend/lib/api.ts`.*

**Ölçüt uç noktaları.** `/models/metrics` ve `/models/test-results`, model ekibinin ölçüt dosyalarındaki sayıları
değiştirmeden sunar; arka uç kendi hesabını yapmaz. Dosya güncellenirse API yeniden başlatılmadan yeni hâli
okunur. Doğrulama uç noktası test sonucu içeren dosyayı, test uç noktası da test kipinde olmayan (kuru çalıştırma)
dosyayı reddeder (503); böylece doğrulama provasının sayıları test sonucu gibi gösterilemez.
*Kaynak: `backend/app/metrics.py`, `backend/app/test_results.py`.*

**Sınama.** Arka uçta pytest ile 191 sınama vardır: uç noktalar ve şema sınırları, kredi raporu alanları, gerekçe
servisi (toplamsallık, gruplama, Türkçe biçimler, özet kuralları, taban olasılık), model yolu ve eşik SHA denetimi, girdi
uyarıları, hata yanıtları, başvuru geçmişi, portföy özeti ve ölçüt uç noktaları, demo verisi üreteci ve
koşut isteklerde veritabanı erişimi. Sınamalar sahte modelle ve bellek içi veritabanıyla çalışır; gerçek model
dosyası gerektirenler, dosya yoksa atlanır. Arka uç dosyalarını değiştiren her çekme isteğinde ve gönderimde sürekli tümleştirme
(GitHub Actions, Python 3.12) arka uç sınamalarını çalıştırır.
*Kaynak: `backend/tests/`, `.github/workflows/ci.yml`. Sayı, PR #60 (taban olasılık) birleştikten sonraki `main`
içindir (`pytest --collect-only`, 12 Aralık 2026).*

**Performans.** Tek kullanıcıda kayıtlı bir tahminin uçtan uca p95 süresi 88,8 ms'dir; ayrıntılar ve eş zamanlı
kullanım sınırı Bölüm 5.10.2'dedir.

### 6.3 Ön yüz

Ön yüz Next.js 16 (React 19, TypeScript) ile yazılmıştır; biçimlendirme Tailwind CSS 4, grafikler Recharts
iledir. Arayüzün dili Türkçedir; sayılar, tutarlar ve tarihler Türkçe yerel ayarla yazılır. Ön yüz hiçbir hesap
yapmaz: olasılık, risk grubu, gerekçe ve bütün ölçütler arka uçtan gelir. Tek istisna, gerekçe şelalesindeki ara
olasılıkların arka ucun verdiği taban olasılık ve katkılardan çizim için hesaplanmasıdır (aşağıda).
*Kaynak: `frontend/package.json`, `frontend/app/layout.tsx`, `frontend/lib/format.ts`.*

**Sayfalar.** Uygulama yedi sayfadan oluşur. Altısı yan menüden açılır; sonuç sayfasına başvuru gönderilince ya
da geçmişteki bir satırdan gidilir.

| Sayfa | Adres | Görev | Kullandığı uç noktalar |
|---|---|---|---|
| Ana sayfa | `/` | Servis durumu (arka uç, veritabanı, yüklü model), risk gruplarının dağılımı, son 5 başvuru, üç adımlık kullanım özeti, test kümesinden üç ana sonuç | `/health`, `/stats/summary`, `/applications`, `/models/test-results` |
| Yeni başvuru | `/basvuru` | Başvuru formu: kredi, başvuran, kredi geçmişi ve isteğe bağlı 20 kredi raporu alanı | `POST /predict` |
| Başvuru sonucu | `/sonuc/{no}` | Olasılık, risk grubu, ölçekteki yeri, gerekçe, model güvenilirliği, portföydeki yeri, girilen bilgiler | `/applications/{id}`, `/models/test-results`, `/applications` |
| Başvuru geçmişi | `/gecmis` | Kayıtlı başvurular, en yeniden eskiye, 20'şerli sayfalarla | `/applications` |
| Senaryo simülatörü | `/simulator` | Bir başvurunun değerlerini değiştirip sonucun nasıl değiştiğini görme; kayıt yazmaz | `POST /predict?save=false`, `/applications/{id}` |
| Portföy paneli | `/portfoy` | Risk grubu dağılımı, günlük sayılar, model sürümüne göre sayılar; tarih, sürüm ve sahte model süzgeçleri | `/stats/summary` |
| Model karşılaştırma | `/modeller` | Doğrulama ölçütleri tablosu ve ROC-AUC grafiği; 2015 test kümesi sonuçları; amaçlanan kullanım ve sınırlılıklar | `/models/metrics`, `/models/test-results` |

*Kaynak: `frontend/app/` (sayfa dosyaları), `frontend/lib/nav.ts`, `frontend/components/` (`ApiStatus`,
`HomeOverview`, `ApplicationForm`, `ResultView`, `HistoryView`, `SimulatorView`, `PortfolioView`, `ModelsView`,
`TestResultsSection`).*

**API ile iletişim.** Tarayıcı arka uca doğrudan gitmez. Bütün istekler aynı kökenli `/api/...` yoluna atılır;
Next.js sunucusundaki vekil yol isteği arka uca iletir. Böylece tarayıcıda CORS gerekmez ve arka ucun adresi
yalnızca sunucu tarafında bilinir. Adres istek anında `API_INTERNAL_URL` ortam değişkeninden okunur; aynı imaj
farklı ortamlarda yeniden derlenmeden çalışır. Vekil yalnızca ön yüzün kullandığı beş kökü iletir (`health`,
`predict`, `stats`, `models`, `applications`); başka bir yol 404 döner. Arka uca ulaşılamazsa vekil 502 ve
açıklayıcı bir ileti döndürür. Yanıtlar önbelleğe alınmaz.
*Kaynak: `frontend/app/api/[...path]/route.ts`, `frontend/lib/api.ts`.*

**Yükleme, boş ve hata durumları.** Okuma istekleri tek bir yardımcıdan geçer. Yeni istek sürerken önceki veri
ekranda kalır; böylece süzgeç değişince içerik kaybolup geri gelmez. Her veri bölümünün üç durumu vardır:
yükleniyor, kayıt yok (boş durum, yapılacak işe yönlendirir) ve hata. Yükleme durumunda, gelecek içeriğin
biçiminde (tablo, sonuç, özet paneli) gri bir iskelet gösterilir; böylece veri gelince sayfa yer değiştirmez.
İskelet ekran okuyucuya tek bir "yükleniyor" durumu olarak bildirilir ve hareketi azaltma tercihi açıksa
titreşmez. Hata kutusu arka ucun iletisini, istek
numarasını ve "Yeniden dene" düğmesini gösterir; istek numarası arka ucun günlüğündeki satırı bulmak içindir
(Bölüm 6.2). Sunucuya hiç ulaşılamazsa ayrı bir ileti yazılır.
*Kaynak: `frontend/lib/useApiData.ts`, `frontend/lib/api.ts` (`ApiError`), `frontend/components/StateViews.tsx`;
`frontend/e2e/yavas-ag.spec.ts`.*

**Başvuru formu.** Form gönderilmeden önce tarayıcıda doğrulanır; sınırlar arka uç şemasındakilerle aynıdır.
Hata varsa istek atılmaz: sayfanın başında odağı alan bir hata özeti çıkar ve her hata kendi alanının altında
yazar. Arka ucun 422 yanıtındaki alan hataları da ilgili alanın altında gösterilir. Ondalık ayırıcı olarak
virgül de nokta da kabul edilir; tutar alanları odaktan çıkınca binlik ayırıcıyla yazılır ve arka uca sayı
olarak gider. Kredi raporu bölümü kapalı gelir; boş bırakılan alanlar arka uca boş (bilinmiyor) gider. Girilen
değerler tarayıcı oturumunda taslak olarak tutulur: sayfa yenilenince ya da sonuçtan "Bilgileri düzenle" ile
dönülünce kaybolmaz; taslak yalnızca o sekmede yaşar ve sunucuya gönderilmez. Kredi notu, faiz oranı ve taksit
gibi kurumun kararından sonra oluşan alanlar formda yoktur ve arka uca gönderilmez.
*Kaynak: `frontend/components/ApplicationForm.tsx`, `frontend/lib/applicationForm.ts`, `frontend/lib/bureau.ts`,
`frontend/lib/formDraft.ts`; `frontend/e2e/basvuru.spec.ts`, `frontend/e2e/iyilestirmeler.spec.ts`.*

**Sonuç sayfası.** Sonuç, gönderim anındaki yanıttan değil kayıtlı başvurudan okunur
(`GET /applications/{id}`); bu yüzden bağlantı sayfa yenilenince, başka bir sekmede ve sonradan da açılır. Sayfanın
başındaki bantta batık olasılığı, risk grubu rozeti ve olasılığın risk ölçeğindeki yeri bulunur. Ölçek %0'dan
başlar, üst ucu en az %40'tır; grup adları ve eşikler sayıyla yazılır. Üç risk grubu uygulamanın her yerinde aynı
üç renkle gösterilir (Düşük yeşil, Orta kehribar, Yüksek kırmızı), ama renk tek başına bilgi taşımaz: her
gösterimde grubun adı ya da simgesi de vardır. Sonuç sahte modelle ya da geçici eşiklerle üretilmişse sayfada
bunu söyleyen bir uyarı çıkar. Sayfadan başvuru forma geri taşınabilir ("Bilgileri düzenle"), simülatörde
açılabilir ve yazdırılabilir.
*Kaynak: `frontend/components/ResultView.tsx`, `frontend/components/ProbabilityScale.tsx`,
`frontend/components/RiskBadge.tsx`, `frontend/components/ModelWarnings.tsx`, `frontend/lib/risk.ts`.*

**Gerekçenin gösterimi.** Gerekçe bölümü önce arka ucun üç cümlelik Türkçe özetini olduğu gibi yazar. Altında
olasılık şelalesi vardır: taban olasılıktan başlar, en etkili beş etkenin her biri olasılığı bir miktar artırır
ya da azaltır, kalan etkenler tek adımda toplanır ve son satır modelin olasılığına ulaşır. Her satırda değişim
yüzde puan olarak yazılır. Arka uç katkıları log-oran biriminde verir; ön yüz bunları olasılığa şu yolla çevirir:
ölçek k = (logit(p) − logit(p₀)) / Σkatkı alınır ve her adımdaki olasılık, o adıma kadarki katkıların k ile
çarpılıp taban log-orana eklenmesiyle bulunur. Platt kalibrasyonu log-oranda doğrusal olduğu için bu ara
olasılıklar tamdır (Bölüm 4.10). Taban olasılık yoksa (Platt dışı kalibrasyon ya da eski kayıt), toplam katkı
sıfırsa ya da ölçek pozitif çıkmazsa şelale çizilmez; onun yerine etkenlerin yalnızca yönünü ve göreli
büyüklüğünü gösteren çubuklar çizilir. Gerekçe hiç üretilememişse sonuç yine gösterilir.
*Kaynak: `frontend/components/ExplanationSection.tsx`, `frontend/lib/waterfall.ts`;
`frontend/e2e/basvuru.spec.ts` ("gerekçe üretilemediğinde sonuç yine gösterilir").*

**Model güvenilirliği ve girdi uyarıları.** Sonuç sayfasındaki "Model güvenilirliği" kutusu, modelin 2015 test
kümesindeki sonucunu `GET /models/test-results` uç noktasından okur: ROC-AUC, %95 güven aralığı, dönem hedefinin
karşılanıp karşılanmadığı, kalibrasyon hatası (ECE) ve kurum notuna göre fark. Bu sayılar yalnızca sonucu üreten
model sürümü test edilen modelle aynıysa gösterilir; değilse kutu test sonucunun bulunamadığını yazar. Aynı
kutunun "Girdi denetimi" bölümü arka ucun `input_warnings` listesini gösterir: her uyarı, arka ucun yazdığı
Türkçe cümleyle ayrı bir satırdır; liste boşsa bütün girdilerin eğitim verisindeki olağan aralıkta olduğu
yazılır. Arka uç denetimi yapamadıysa (`input_warnings_checked` yanlış) bu ayrıca söylenir; "olağan aralıkta"
yazılmaz. Aynı uyarılar simülatörde de gösterilir. Uyarı tahmini engellemez (Bölüm 6.2). Yanındaki "portföydeki
yeri" kutusu, başvuruyu aynı modelle değerlendirilmiş son kayıtlı başvurularla (en çok 200) karşılaştırır; sahte
modelle üretilmiş kayıtlar karşılaştırmaya girmez. Aynı olasılığa düşen başvurular üst üste dizilir; bir sütunda
en çok altı nokta çizilir, sayılar alttaki kutularda tamdır.
*Kaynak: `frontend/components/ModelReliability.tsx`, `frontend/components/InputWarnings.tsx`,
`frontend/components/PortfolioPosition.tsx`, `frontend/lib/types.ts` (`InputWarning`);
`frontend/e2e/girdi-uyarilari.spec.ts`, `frontend/e2e/sinirliliklar.spec.ts`.*

**Sınırlılıkların gösterimi.** Model karşılaştırma sayfasının sonunda "Amaçlanan kullanım ve sınırlılıklar"
bölümü vardır: modelin ne için tasarlandığı, ne için kullanılmaması gerektiği ve yedi sınırlılık. Metin model
kartının 10. bölümünün özetidir; arka uç kartın bu bölümünü sunmadığı için ön yüzde sabit metindir ve kart
yenilenirse elle güncellenmelidir. Ana sayfadaki "Model bir bakışta" bandı bu bölüme bağlanır. Kredi amacı
küçük işletme olan bir başvurunun sonuç sayfasında ayrıca bir not çıkar: modelin bu gruptaki ayırt etme gücü
2014 doğrulama verisinde geneldekinden düşüktür (ROC-AUC 0,597) ve Yüksek grubun batık oranı Düşük grubun 3
katına ulaşmamıştır (2,3 kat). Not yalnızca bu amaç için vardır; alt grup analizinde zayıf kalan öteki gruplar
sınırlılıklar bölümünde yazılıdır.
*Kaynak: `frontend/components/ModelLimits.tsx`, `frontend/components/SubgroupNote.tsx`, `frontend/app/page.tsx`;
sayılar `docs/model_karti.md` Bölüm 10.3 ve `reports/tables/subgroup.csv`; `frontend/e2e/sinirliliklar.spec.ts`.*

**Senaryo simülatörü.** Simülatör örnek bir başvuruyla ya da sonuç sayfasından gelindiyse o başvurunun
değerleriyle açılır. Sekiz sayısal alan kaydırıcı ve sayı kutusuyla, kredi amacı, ev sahipliği ve çalışma süresi listeden seçilerek,
kredi raporu alanları sayı kutusuyla değiştirilir.
Her değişiklikte arka uçtan yeni tahmin istenir; bütün istekler kayıtsız kipte gider (`save=false`), bu yüzden
denemeler geçmişe ve portföy paneline girmez. Kaydırıcı her adımda istek atmasın diye son değişiklikten sonra
300 ms beklenir ve süren önceki istek iptal edilir. Geçersiz bir değer senaryoya yansımaz ve istek atılmaz.
Sayfa, başlangıca göre olasılık farkını yüzde puan olarak ve risk grubu değiştiyse ayrıca yazıyla gösterir.
*Kaynak: `frontend/components/SimulatorView.tsx`, `frontend/lib/simulator.ts`; `frontend/e2e/simulator.spec.ts`.*

**Erişilebilirlik, dar ekran ve yazdırma.** Sayfa dili Türkçe olarak işaretlidir ve klavyeyle ilk odaklanan öğe
"İçeriğe geç" bağlantısıdır. Grafiklerin yanında aynı veriyi veren tablolar bulunur; geniş tablolar klavyeyle
kaydırılabilen adlandırılmış bölgelerdir. Dar ekranda yan menü sayfanın üstüne taşınır. Yazdırma görünümünde
gezinme, düğmeler ve terim açıklamaları gizlenir; koyu bant beyaz zemine döner ve bir kutu iki sayfaya bölünmez.
Bu özelliklerin kendiliğinden denetlenen kısmı Bölüm 5.10.3'tedir.
*Kaynak: `frontend/app/layout.tsx`, `frontend/app/globals.css` (`@media print`), `frontend/components/SiteHeader.tsx`,
`frontend/components/NavList.tsx`; `frontend/e2e/erisilebilirlik.spec.ts`, `frontend/e2e/iyilestirmeler.spec.ts`.*

**Sınama.** Ön yüzde üç denetim vardır: ESLint, TypeScript tür denetimi ve Playwright ile uçtan uca senaryolar.
Uçtan uca senaryolar tek tek bileşenleri değil, çalışan üç servisli yığını (web, API, veritabanı) sınar;
ayrıntıları ve sayıları Bölüm 5.10.3'tedir.
*Kaynak: `frontend/package.json` (`lint`, `typecheck`, `e2e`), `frontend/playwright.config.ts`.*

### 6.4 Kurulum ve dağıtım

**Servisler.** Uygulama Docker Compose ile üç servis olarak çalışır: `db` (PostgreSQL 16), `api` (FastAPI) ve
`web` (Next.js). Başlatma sırası sağlık denetimleriyle kurulur: veritabanı bağlantı kabul edince API, API'nin
`/health` yanıtı veritabanını "ok" gösterince web başlar. Web ve API portları yalnızca bilgisayarın kendisine
(127.0.0.1) açılır; veritabanı dışarıya hiç açılmaz. Veritabanı verisi adlandırılmış bir birimde tutulur ve
`docker compose down` ile silinmez (`down -v` siler). Portlar, veritabanı kullanıcısı ve model yolları `.env`
dosyasından okunur; dosyanın örneği depodadır, kendisi git'e girmez.
*Kaynak: `docker-compose.yml`, `.env.example`, `.gitignore`.*

**İmajlar.** API imajı `python:3.12-slim` üzerine kurulur; derleme bağlamı depo köküdür, çünkü arka uç model
dosyasını açarken `src/` altındaki ön işleme kodunu da içe aktarır. İmaja `backend/`, `src/` ve `reports/`
girer; veri, belgeler, ön yüz ve rapor şekilleri bağlama gönderilmez. API kök olmayan bir kullanıcıyla ve tek bir
uvicorn süreciyle çalışır. Web imajı üç aşamalıdır (bağımlılıklar, derleme, çalışma): son aşamaya yalnızca
Next.js'in kendi başına çalışan çıktısı taşınır, kaynak kod ve `node_modules` taşınmaz; o da kök olmayan
kullanıcıyla çalışır.
*Kaynak: `backend/Dockerfile`, `frontend/Dockerfile`, `.dockerignore`, `frontend/.dockerignore`,
`frontend/next.config.ts`.*

**Model dosyası.** Eğitilmiş model git'e ve imaja girmez. `models/artifacts/` klasörü API konteynerine salt
okunur birim olarak bağlanır; model dosyası ve model kartı bu klasöre elle konur. Klasör boşsa ve
`ALLOW_MOCK_MODEL=1` ise (Compose'daki varsayılan) API sahte modelle açılır ve bunu her yanıtta bildirir; ön yüz
yan menüdeki durum kutusunda (geniş ekranda) ve sonuç sayfasında uyarı gösterir. Gösterimde ve ölçümde `ALLOW_MOCK_MODEL=0` kullanılır; o zaman
model dosyası yoksa API açılmaz (Bölüm 6.2).
*Kaynak: `docker-compose.yml` (`api.volumes`, `ALLOW_MOCK_MODEL`), `backend/Dockerfile`,
`frontend/components/SidebarStatus.tsx`, `frontend/components/ModelWarnings.tsx`.*

**Tek komutla başlatma.** `scripts/baslat.sh` yığını derler, arka planda başlatır, servisler sağlıklı olana
kadar bekler ve web ile API adreslerini yazar. `docker compose up --build -d --wait` ile aynı işi yapar; farkı
şudur: hangi klasörden çağrılırsa çağrılsın depo kökünde çalışır, `.env` yoksa örnekten oluşturur, Docker kurulu
ya da çalışır değilse nedenini söyler ve başlatma başarısız olursa servislerin durumunu gösterir. Yüklü model
sahteyse sonunda açık bir uyarı yazar. Betik ayrıca macOS'ta depo yolunda Türkçe karakter bulunduğunda görülen
bir derleme sorununu giderir: kabuk klasöre ayrışık Unicode yazımıyla girdiyse Docker'ın derleme aracı çalışma
klasörünü tanımaz ve durur; betik klasöre bileşik yazımla girer.
*Kaynak: `scripts/baslat.sh`.*

**Demo verisi.** Başvuru geçmişi ve portföy paneli boş açılmasın diye veritabanına yapay başvurular
eklenebilir (`scripts/baslat.sh --tohum` ya da `docker compose exec api python -m backend.db.seed_demo`).
Varsayılan 60 başvurudur ve son 14 güne yayılır. Başvurular betikte üretilir, gerçek kredi verisinden alınmaz;
tahminleri elle yazılmaz, her biri `/predict` ile aynı model servisinden geçer. Bu kayıtların istek numarası
`tohum-` ile başlar; yeniden üretme ve silme seçenekleri yalnızca bu kayıtlara dokunur, arayüzden girilen
başvurular kalır.
*Kaynak: `backend/db/seed_demo.py`, `scripts/baslat.sh`.*

**Yedekleme ve geri yükleme.** `scripts/backup_db.sh` çalışan veritabanının yedeğini `pg_dump` ile alır
(varsayılan konum `backups/`, dosya adında UTC zamanı). Yedek uygulama çalışırken alınabilir; var olan dosyanın
üzerine yazılmaz ve alınan dosya okunabilir bir yedek olduğu doğrulanmadan yerine konmaz. `scripts/restore_db.sh`
bir yedeği geri yükler: mevcut kayıtlar silinip yerine yedektekiler gelir, bu yüzden onay ister (betiklerden
çağırmak için `--yes`). Geri yükleme tek işlemdir; hata olursa mevcut veri kalır. Yükleme sırasında araya kayıt
girmesin diye API durdurulur ve betik başladığında çalışıyorsa yeniden başlatılır. Yedek dosyaları başvuru
kayıtlarını içerdiği için `backups/` klasörü git'e girmez.
*Kaynak: `scripts/backup_db.sh`, `scripts/restore_db.sh`, `scripts/_db_common.sh`, `backups/.gitignore`.*

**Sürekli tümleştirme.** GitHub Actions akışında üç iş vardır. *Ön yüz:* lint, tür denetimi ve üretim
derlemesi (Node 24). *Python:* arka uç ve model sınamaları (Python 3.12; Bölüm 6.2). *Uçtan uca:* üç servisli
Compose yığını derlenip başlatılır, sağlık denetimi yapılır ve Playwright senaryoları Chromium ve WebKit'te bu
yığına karşı koşturulur; hata olursa servis günlükleri ve Playwright raporu saklanır, sonunda yığın birimiyle
birlikte kaldırılır. Model dosyası depoda olmadığı için bu işte API sahte modelle çalışır; gerçek modelle uçtan
uca deneme sürekli tümleştirmenin kapsamında değildir. Akış her çekme isteğinde ve `main`'e her gönderimde,
yalnızca kod, Compose ya da akış dosyaları değiştiğinde çalışır; yalnızca belge değiştiren çekme isteklerinde
çalışmaz. Aynı dalın yeni gönderimi süren koşuyu iptal eder. `main`'e doğrudan gönderim yapılmaz; her iş kendi
dalında, çekme isteğiyle birleşir.
*Kaynak: `.github/workflows/ci.yml`.*

## 7. Tartışma ve sınırlılıklar

### 7.1 Hedeflerin değerlendirmesi
| Hedef | Sonuç | Kanıt |
|---|---|---|
| H1 Sızıntısız veri | Sağlandı (yöntem): beyaz liste ve her eğitimde sızıntı denetimi | Yöntem 3.3 |
| H2 İki model kolu | Yapıldı: üç kol aynı 2015 verisinde | 5.2, Şekil 1 |
| H3 ROC-AUC ≥ 0,70 | sağlanmadı (0,6842) | 5.3 |
| H4 Kurum notundan üstün (hipotez) | desteklendi | 5.4, Şekil 3 |
| H5 Yüksek / Düşük ≥ 3 | sağlandı (4,38) | 5.5, Şekil 4 |
| H6 Gerekçeler | sağlandı (her başvuruda 3 Türkçe gerekçe) | 5.10.1 |
| H7 Web uygulaması | sağlandı (7 sayfa; tek kullanıcıda tahmin 1 saniyenin altında) | 5.10.2, 5.10.3, 6 |
| H8 Parasal etki | Hesaplandı: model − tümünü kabul +2,74 $ / 1.000 $ | 5.7, Şekil 6–7 |

### 7.2 Karşılanmayan hedef: H3
0,70 hedefi proje başında, veriye bakılmadan konmuştu. Testte ana modelin ROC-AUC değeri 0,6842 olmuştur.
Olası nedenler:
- Model yalnızca başvuru anında bilinen bilgileri kullanır. Kurumun kendi notu bile aynı kredilerde
  ROC-AUC = 0,6675 düzeyinde kalmıştır.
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

![Alt gruplarda ROC-AUC (doğrulamada ölçüldü).](../reports/figures/subgroup_roc_auc.png)

**Şekil 8.** Alt gruplarda ROC-AUC (doğrulamada ölçüldü).

![Alt gruplarda ortalama tahmin ve gözlenen batık oranı (doğrulamada ölçüldü).](../reports/figures/subgroup_calibration.png)

**Şekil 9.** Alt gruplarda ortalama tahmin ve gözlenen batık oranı (doğrulamada ölçüldü).

### 7.4 Gelecek çalışmalar
Bu öneriler test sonucuna göre modeli değiştirmek için değil, sonraki bir sürüm için yazılmıştır:
- Kalibratörün daha yakın tarihli veriyle düzenli yenilenmesi ve skor ile batık oranının birlikte izlenmesi.
- Düşük grup eşiğinin taban orandaki kaymaya duyarlı bir kuralla seçilmesi.
- Kayıp oranının kredi bazında modellenmesi.
- Red çıkarımı.
- Alt gruplara özgü kalibrasyonun ayrı bir dış kümede denenmesi.
- Korunan özellikleri içeren bir veriyle adalet ölçümü.

**Sistem ve açıklanabilirlik.**

- **Eş zamanlı kullanım.** API tek bir uvicorn işçisiyle çalışır ve saniyede yaklaşık 17–18 tahmin yapabilir;
  20 eş zamanlı kullanıcıda p95 süresi 1,59 saniyeye çıkmıştır (Bölüm 5.10.2). İşçi sayısının çekirdek sayısına
  göre ayarlanması ya da birden çok API kopyasının bir yük dengeleyicinin arkasında çalıştırılması, ve bunun ayrı
  makinelerde, ağ üzerinden yeniden ölçülmesi.
- **Gerekçelerin kullanıcıyla sınanması.** H6 gerekçe sayısını ölçer; gerekçelerin kredi uzmanı için anlaşılır ve
  yararlı olup olmadığı ölçülmemiştir. Kısa bir kullanıcı çalışmasıyla (gerekçeli ve gerekçesiz ekranda karar
  tutarlılığı, güven, anlama soruları) sınanması.
- **Sıradan bağımsız olasılık katkıları.** Sonuç sayfası katkıları taban olasılıktan başlayan bir şelaleyle
  olasılık puanına çevirir (Bölüm 4.10). Olasılık log-orana göre doğrusal olmadığından bir grubun kaç puan
  tuttuğu ekleme sırasına bağlıdır; ekranda tek bir sıra (mutlak katkı sırası) kullanılır. Puanların bütün
  sıralar üzerinden ortalamasının alınması ya da doğrudan olasılık çıktısı üzerinde SHAP hesaplanması, ve
  hangisinin kullanıcı için daha anlaşılır olduğunun sınanması.
- **"Ne değişirse sonuç değişir" açıklamaları.** SHAP mevcut başvurunun neden bu sonucu aldığını anlatır; risk
  grubunu değiştirecek en küçük girdi değişikliğini göstermez. Karşı olgusal açıklamalar (Wachter vd., 2018) ile,
  değiştirilemeyen alanlar (ör. kredi geçmişinin uzunluğu) dışarıda tutularak eklenmesi.
- **Canlı izleme.** Girdi uyarıları yalnızca günlüğe ve yanıta yazılır; kayıtlı tahminlerdeki skor dağılımı ve
  uyarı oranları izlenmez. Model ekibinin PSI yöntemiyle (Bölüm 4.11) kayıtlı başvurular üzerinde düzenli kayma
  raporu üreten bir uç nokta.
- **Şema göçleri.** API açılırken yalnızca eksik tablolar ve boş bırakılabilir yeni sütunlar eklenir; sütun
  silme, tür değiştirme ya da zorunlu sütun ekleme elle yapılmalıdır. Sürümlü göçler için Alembic'e geçilmesi.
- **Erişim denetimi ve veri koruma.** Arka uçta kimlik doğrulama yoktur; uygulama yerel gösterim için
  tasarlanmıştır. Başvuru verisi kişisel veri olduğundan gerçek kullanımda kullanıcı girişi ve rol tabanlı yetki,
  bağlantının şifrelenmesi, kayıtların saklama süresi ve silinmesi (KVKK) gerekir.
- **Model sürümü yönetimi.** API tek bir model dosyasını açılışta yükler; model değişikliği yeniden başlatma
  gerektirir. Her tahminde model sürümü ve eşikler kaydedildiği için (Bölüm 6.2) birden çok sürümün yan yana
  çalıştırılması ve karşılaştırılması bu kayıtların üzerine kurulabilir.

*Kaynak: `reports/load_test/h7_results.json`, `backend/app/explain.py`, `frontend/lib/waterfall.ts`,
`backend/app/input_warnings.py`, `backend/app/db.py` (`init_db`, `add_missing_columns`), `backend/app/main.py`, `backend/app/model_service.py`.*

### 7.5 Ön yüz ve dağıtım sınırlılıkları
- **Kullanıcı denemesi yapılmamıştır.** Arayüz gerçek kullanıcılarla (kredi uzmanı ya da öğrenci) sınanmamıştır.
  Yedi sayfanın çalıştığı otomatik senaryolarla gösterilmiştir (Bölüm 5.10.3); sayfaların anlaşılır ve
  kullanılabilir olduğu ölçülmemiştir.
- **Erişilebilirlik yalnızca otomatik denetlenmiştir.** Sayfalar axe kurallarıyla sınanır; ekran okuyucuyla elle
  deneme yapılmamıştır.
- **Sınırlılık metinleri ön yüzde sabittir.** Model sayfasındaki "Amaçlanan kullanım ve sınırlılıklar" bölümü ve
  sonuç sayfasındaki küçük işletme notu model kartından elle özetlenmiştir; kart değişirse bu metinler kendiliğinden
  güncellenmez.
- **Kurulum tek bir ortamda doğrulanmıştır.** Sıfırdan kurulum macOS'ta, yeni bir klonla denenmiştir. Windows'ta ve
  Docker'ın hiç kurulmadığı bir bilgisayarda denenmemiştir.
- **Tek kopya.** Compose proje adı sabittir; aynı bilgisayarda deponun ikinci bir kopyası ayrı proje adı verilmeden
  başlatılırsa ilk kopyanın konteynerlerini ve veritabanı birimini kullanır (README'de uyarısı vardır).
- **Yalnızca Türkçe ve yalnızca ABD doları.** Arayüz tek dillidir; tutarlar verinin para birimindedir.

*Kaynak: `frontend/e2e/` (`erisilebilirlik.spec.ts`, `genislikler.spec.ts`, `sinirliliklar.spec.ts`),
`frontend/components/ModelLimits.tsx`, `frontend/components/SubgroupNote.tsx`, `docker-compose.yml`, `README.md`.*

## 8. Sonuç ve gelecek çalışmalar

### 8.1 Sonuç
Araştırma sorusunun yanıtı evettir, küçük ama tutarlı bir farkla. Yalnızca başvuru anındaki bilgileri kullanan
model, 2015'te verilen 283.026 kredide kurumun A–G notundan daha iyi ayırt etmiştir: ROC-AUC farkı +0,0167
[+0,0144; +0,0192], aynı red oranında net kâr farkı 1.000 $ anapara başına +2,33 $ [+1,94; +2,68]. Önceden
yazılmış karar kuralının üç koşulu da sağlanmıştır (Bölüm 5.4).

Modelin kendi ayırt etme gücü ise hedefin altında kalmıştır: ROC-AUC 0,6842, hedef 0,70. Hedef sonuç görüldükten
sonra değiştirilmemiştir. Kurumun notunun aynı kredilerde 0,6675'te kalması, kurumun elemesinden geçmiş başvurular
arasında yalnızca başvuru anındaki bilgilerle sıralama yapmanın bu veride sınırlı olduğunu göstermektedir (Bölüm
7.2).

Sekiz hedefin yedisi karşılanmış ya da hesaplanmıştır; karşılanmayan tek hedef H3'tür (Bölüm 7.1). Risk grupları
anlamlı biçimde ayrışmış (H5: 4,38 kat), red politikası testte tümünü kabul etmeye göre 9,9 milyon $ net kazanç
vermiş (H8), sistem her başvuruda üç Türkçe gerekçe üretmiş (H6) ve yedi sayfalı uygulama tek kullanıcıda 1
saniyenin altında yanıt vermiştir (H7).

İki bulgu sonuçları okurken akılda tutulmalıdır. Birincisi, model 2015'te riski ortalamada 1,36 puan düşük tahmin
etmiştir; sıralama ve gruplar bundan etkilenmez ama gösterilen olasılıklar iyimserdir. İkincisi, Düşük grubun
batık oranı (%7,48) eşik seçilirken konan %7 sınırını aşmıştır. İkisi de model kartında sınırlılık olarak
yazılıdır ve uygulamada kullanıcıya gösterilir.

Sistemin çıktısı bir risk değerlendirmesidir, kredi kararı değildir. Veri 2007–2015 ABD verisidir ve yalnızca
onaylanmış kredileri içerir; sistem başka bir kurumda ancak o kurumun verisiyle yeniden kurulup sınanarak
kullanılabilir.

*Kaynak: `reports/test/test_results.json`, `reports/test/t04_grade_compare.csv`, `t06_risk_groups.csv`,
`t10_monetary_diffs.csv`; `docs/model_karti.md` Bölüm 10.*

### 8.2 Gelecek çalışmalar
Aşağıdaki maddeler önceki bölümlerde ayrıntısıyla verilen önerilerin özetidir (Bölüm 7.4, 7.5). Hiçbiri test
sonucuna göre bu modeli değiştirmek için değil, sonraki bir sürüm için yazılmıştır.

- **Model:** kalibratörün yakın tarihli veriyle düzenli yenilenmesi ve batık oranının skorla birlikte izlenmesi;
  Düşük grup eşiğinin taban orandaki kaymaya duyarlı bir kuralla seçilmesi; kayıp oranının kredi bazında
  modellenmesi; red çıkarımı; alt gruplara özgü kalibrasyonun ayrı bir dış kümede denenmesi; korunan özellikleri
  içeren bir veriyle adalet ölçümü.
- **Sistem:** eş zamanlı kullanım için işçi sayısının ayarlanması ve ağ üzerinden yeniden ölçüm; kayıtlı
  tahminlerde skor kaymasının izlenmesi; sürümlü şema göçleri; kimlik doğrulama ve kişisel verinin korunması.
- **Açıklanabilirlik:** gerekçelerin anlaşılırlığının kullanıcı çalışmasıyla sınanması; risk grubunu değiştirecek
  en küçük girdi değişikliğini gösteren karşı olgusal açıklamalar.
- **Arayüz:** kredi uzmanlarıyla kullanıcı denemesi; ekran okuyucuyla elle erişilebilirlik denemesi; sınırlılık
  metinlerinin model kartından kendiliğinden üretilmesi.

## Kaynakça

- Akiba, T., Sano, S., Yanase, T., Ohta, T., Koyama, M. (2019). Optuna: a next-generation hyperparameter optimization framework. *Proceedings of the 25th ACM SIGKDD*, 2623–2631.
- Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*, 78(1), 1–3.
- Chen, T., Guestrin, C. (2016). XGBoost: a scalable tree boosting system. *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785–794.
- DeLong, E. R., DeLong, D. M., Clarke-Pearson, D. L. (1988). Comparing the areas under two or more correlated receiver operating characteristic curves: a nonparametric approach. *Biometrics*, 44(3), 837–845.
- Efron, B., Tibshirani, R. J. (1993). *An Introduction to the Bootstrap*. Chapman & Hall, New York.
- Grinsztajn, L., Oyallon, E., Varoquaux, G. (2022). Why do tree-based models still outperform deep learning on typical tabular data? *Advances in Neural Information Processing Systems 35*.
- Hand, D. J., Henley, W. E. (1997). Statistical classification methods in consumer credit scoring: a review. *Journal of the Royal Statistical Society: Series A*, 160(3), 523–541.
- Kaufman, S., Rosset, S., Perlich, C., Stitelman, O. (2012). Leakage in data mining: formulation, detection, and avoidance. *ACM Transactions on Knowledge Discovery from Data*, 6(4), 15.
- Ke, G., Meng, Q., Finley, T. vd. (2017). LightGBM: a highly efficient gradient boosting decision tree. *Advances in Neural Information Processing Systems 30*.
- Lessmann, S., Baesens, B., Seow, H.-V., Thomas, L. C. (2015). Benchmarking state-of-the-art classification algorithms for credit scoring: An update of research. *European Journal of Operational Research*, 247(1), 124–136.
- Lundberg, S. M., Lee, S.-I. (2017). A unified approach to interpreting model predictions. *Advances in Neural Information Processing Systems 30*, 4765–4774.
- Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N., Lee, S.-I. (2020). From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence*, 2(1), 56–67.
- Malekipirbazari, M., Aksakalli, V. (2015). Risk assessment in social lending via random forests. *Expert Systems with Applications*, 42(10), 4621–4631.
- Mitchell, M., Wu, S., Zaldivar, A. vd. (2019). Model cards for model reporting. *Proceedings of FAT\* '19*, 220–229.
- Naeini, M. P., Cooper, G., Hauskrecht, M. (2015). Obtaining well calibrated probabilities using Bayesian binning. *Proceedings of the 29th AAAI Conference on Artificial Intelligence*, 2901–2907.
- Niculescu-Mizil, A., Caruana, R. (2005). Predicting good probabilities with supervised learning. *Proceedings of the 22nd International Conference on Machine Learning*, 625–632.
- Pedregosa, F., Varoquaux, G., Gramfort, A. vd. (2011). Scikit-learn: machine learning in Python. *Journal of Machine Learning Research*, 12, 2825–2830.
- Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood methods. *Advances in Large Margin Classifiers*, MIT Press, 61–74.
- Serrano-Cinca, C., Gutiérrez-Nieto, B., López-Palacios, L. (2015). Determinants of default in P2P lending. *PLoS ONE*, 10(10), e0139427.
- Siddiqi, N. (2017). *Intelligent Credit Scoring: Building and Implementing Better Credit Risk Scorecards* (2. baskı). Wiley, Hoboken.
- Sun, X., Xu, W. (2014). Fast implementation of DeLong's algorithm for comparing the areas under correlated receiver operating characteristic curves. *IEEE Signal Processing Letters*, 21(11), 1389–1393.
- Wachter, S., Mittelstadt, B., Russell, C. (2018). Counterfactual explanations without opening the black box: Automated decisions and the GDPR. *Harvard Journal of Law & Technology*, 31(2), 841–887.
- wordsforthewise. All Lending Club loan data [veri seti]. Kaggle. https://www.kaggle.com/datasets/wordsforthewise/lending-club
- Zadrozny, B., Elkan, C. (2002). Transforming classifier scores into accurate multiclass probability estimates. *Proceedings of the 8th ACM SIGKDD*, 694–699.
