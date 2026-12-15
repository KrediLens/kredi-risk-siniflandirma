# Final raporu — Özet, 1. Giriş, 2. İlgili çalışmalar, 7.5 ve 8. Sonuç (taslak)

> Hazırlayan: Furkan COŞKUN (9. hafta kaptanı) · 15 Aralık 2026 · İskelette "tüm ekip (kaptan yazar)" olarak
> ayrılan bölümler ile Bölüm 7'nin ön yüz ve dağıtım maddeleri. **Taslaktır; Dila ve Tunahan'ın okumasını bekler.**
>
> Sayılar yalnızca `reports/test/`, `docs/final_rapor_sonuclar.md`, `docs/final_rapor_5_10_h6_h7.md` ve
> `reports/eda_summary.json` dosyalarından alınmıştır. Bu dosya `scripts/rapor_birlestir.py` tarafından
> `docs/final_rapor.md` içine yerleştirilir; `<!-- bolum: ... -->` satırları betiğin ayırıcılarıdır.

<!-- bolum: ozet -->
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

<!-- bolum: 1 -->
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

<!-- bolum: 2 -->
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

<!-- bolum: 7.5 -->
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

<!-- bolum: 8 -->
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

<!-- bolum: kaynakca -->
- Grinsztajn, L., Oyallon, E., Varoquaux, G. (2022). Why do tree-based models still outperform deep learning on
  typical tabular data? *Advances in Neural Information Processing Systems 35*.
- Hand, D. J., Henley, W. E. (1997). Statistical classification methods in consumer credit scoring: a review.
  *Journal of the Royal Statistical Society: Series A*, 160(3), 523–541.
- Lessmann, S., Baesens, B., Seow, H.-V., Thomas, L. C. (2015). Benchmarking state-of-the-art classification
  algorithms for credit scoring: An update of research. *European Journal of Operational Research*, 247(1),
  124–136.
- Malekipirbazari, M., Aksakalli, V. (2015). Risk assessment in social lending via random forests. *Expert Systems
  with Applications*, 42(10), 4621–4631.
- Serrano-Cinca, C., Gutiérrez-Nieto, B., López-Palacios, L. (2015). Determinants of default in P2P lending.
  *PLoS ONE*, 10(10), e0139427.
