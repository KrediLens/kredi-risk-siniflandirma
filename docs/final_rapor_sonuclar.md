# KrediLens — Final raporu: sonuçlar ve tartışma (kalıp)

<!-- Bu dosya KALIPTIR: sayılar yer tutucudur ve elle yazılmaz. Doldurulmuş hâli docs/final_rapor_sonuclar.md:
     python -m src.reporting.placeholders --render docs/final_rapor_sonuclar_kalip.md --out docs/final_rapor_sonuclar.md --source test
     Bölüm 5.1–5.11 iskeletten (docs/final_rapor_iskelet.md, Bölüm 3) aynen alınmıştır. -->

## 5. Sonuçlar

Değerlendirme kümesi: Test 2015 (283.026 kredi); çeyrekler:
Test 2015 çeyrekleri. Bütün sayılar `reports/test/` çıktısından betikle doldurulmuştur.

### 5.1 Test açılışının kaydı
Test kümesi 2026-12-10T15:53:58+03:00 tarihinde tek seferde açıldı. Çalıştırmadan önce dondurma denetimi
uyuştu (sağlandı); dondurma manifestosunun SHA-256 değeri
`66c24bbaf22e31789e992f5d2b208ea3993f015aab500438e06816447f696644`, model dosyasınınki `1ee6396a42f9c56f71077a1dac080e9d2f5de9343a3de3beb7ad1a469139eb8c`. Eşikler
0,1075 / 0,2643, kayıp oranı
0,5212; hiçbiri testte yeniden seçilmedi. Sapmalar: plan Bölüm 8.

### 5.2 H2 — Model kolları  *(Şekil 1, Tablo 2)*
Lojistik regresyon (13 girdi) ROC-AUC 0,6531
[0,6504; 0,6560], LightGBM (13 girdi)
0,6575 [0,6547;
0,6603], ana model (LightGBM, 33 girdi, Platt)
0,6842 [0,6816;
0,6869]. KS sırasıyla 0,221,
0,226, 0,266. Kollar arasındaki fark girdi
sayısını da içerir (13 / 13 / 33). LR olasılıkları sınıf ağırlıklı eğitim nedeniyle kalibre değildir
(ECE 0,327); bu kolda yalnızca sıralama ölçütleri karşılaştırılır.

### 5.3 H3 — Ayırt etme gücü  *(Şekil 1)*
Ana modelin test ROC-AUC'si 0,6842 [0,6816;
0,6869]; 0,70 hedefi sağlanmadı.

### 5.4 H4 — Kurum notuyla karşılaştırma  *(Şekil 3, Tablo 3)*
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

### 5.5 H5 — Risk grupları  *(Şekil 4, Tablo 4)*
| Grup | Pay | Gözlenen batık oranı | Ortalama tahmin |
|---|---|---|---|
| Düşük | %43,8 | %7,48 | %6,92 |
| Orta | %48,7 | %18,82 | %16,67 |
| Yüksek | %7,4 | %32,77 | %31,94 |

Yüksek / Düşük oranı 4,38 [4,26;
4,51]; 3 kat ölçütü sağlandı. Düşük grubun batık oranı
eşik seçimindeki %7 sınırıyla karşılaştırılır (sınırlılık 6).

### 5.6 Kalibrasyon  *(Şekil 2)*
Test kalibratör için tamamen dış veridir. ECE 0,0139, Brier 0,1201;
ortalama tahmin %13,53, gözlenen oran %14,89
(fark −1,36 puan).

### 5.7 H8 — Parasal etki  *(Şekil 6–7, Tablo 5)*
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

### 5.8 Raporlanan ek ölçütler (karara girmez)
KS 0,266 [0,261;
0,271], Brier 0,1201, Yüksek grup
duyarlılığı (batıkların Yüksek gruba düşen payı) %16,3
[%16,0; %16,7].

### 5.9 Çeyrek bazında kararlılık  *(Şekil 5)*
| Çeyrek | Kayıt | ROC-AUC | Batık oranı | Yüksek payı | Skor PSI (ref. 2014 Ç1) |
|---|---|---|---|---|---|
| Ç1 | 56.568 | 0,6791 | %14,8 | %7,9 | 0,0103 |
| Ç2 | 64.222 | 0,6805 | %15,4 | %7,9 | 0,0100 |
| Ç3 | 73.567 | 0,6878 | %14,6 | %7,2 | 0,0071 |
| Ç4 | 88.669 | 0,6871 | %14,8 | %7,0 | 0,0078 |

Skor PSI'ının referansı 2014'ün ilk çeyreğidir (T7.2 kutuları).

### 5.10 H6 ve H7  *(Dila, Furkan — bu iskeletin yer tutucu düzeni dışında; kendi ölçüm dosyalarından)*

### 5.11 Hedeflerin özeti
`reports/final/test/tables/t00_hypotheses.csv` (make_figures, test kipi) tablosu olduğu gibi alınır.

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

## 7. Tartışma ve sınırlılıklar *(Tunahan'ın kısmı: model)*

### 7.1 Hedeflerin değerlendirmesi
| Hedef | Sonuç | Kanıt |
|---|---|---|
| H1 Sızıntısız veri | Sağlandı (yöntem): beyaz liste ve her eğitimde sızıntı denetimi | Yöntem 3.3 |
| H2 İki model kolu | Yapıldı: üç kol aynı 2015 verisinde | 5.2, Şekil 1 |
| H3 ROC-AUC ≥ 0,70 | sağlanmadı (0,6842) | 5.3 |
| H4 Kurum notundan üstün (hipotez) | desteklendi | 5.4, Şekil 3 |
| H5 Yüksek / Düşük ≥ 3 | sağlandı (4,38) | 5.5, Şekil 4 |
| H6 Gerekçeler | *(Dila)* | — |
| H7 Web uygulaması | *(Dila, Furkan)* | — |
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

### 7.4 Gelecek çalışmalar
Bu öneriler test sonucuna göre modeli değiştirmek için değil, sonraki bir sürüm için yazılmıştır:
- Kalibratörün daha yakın tarihli veriyle düzenli yenilenmesi ve skor ile batık oranının birlikte izlenmesi.
- Düşük grup eşiğinin taban orandaki kaymaya duyarlı bir kuralla seçilmesi.
- Kayıp oranının kredi bazında modellenmesi.
- Red çıkarımı.
- Alt gruplara özgü kalibrasyonun ayrı bir dış kümede denenmesi.
- Korunan özellikleri içeren bir veriyle adalet ölçümü.
