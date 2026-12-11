# KrediLens kullanım kılavuzu

Bu kılavuz, KrediLens web uygulamasını ilk kez açan birinin yedi sayfayı sırasıyla kullanabilmesi için yazıldı.
Her sayfa için bir ekran görüntüsü, sayfanın ne işe yaradığı, nasıl kullanılacağı ve sık yapılan hatalar verilir.

> **KrediLens ne yapar?** Bir kredi başvurusunu yalnızca başvuru anında bilinen bilgilerle Düşük, Orta ya da
> Yüksek risk grubuna ayırır ve sonucun gerekçesini Türkçe açıklar. **Sonuç bir risk değerlendirmesidir; onay ya da
> red kararı değildir.**

> **Ekran görüntüleri hakkında:** Görüntüler dondurulmuş gerçek modelle (`lgbm_bureau20_platt`) ve
> `seed_demo` ile eklenen 60 yapay gösterim başvurusuyla alındı. Başvurular yapaydır; olasılıklar, gerekçeler ve
> eşikler gerçek modelin çıktısıdır. Kendi kurulumunuzda sayılar ve tarihler farklı olabilir.

## İçindekiler

1. [Uygulamayı başlatma ve kapatma](#1-uygulamayı-başlatma-ve-kapatma)
   - [Sayfa düzeni](#sayfa-düzeni)
2. [Ana sayfa](#2-ana-sayfa)
3. [Yeni başvuru](#3-yeni-başvuru)
4. [Başvuru sonucu](#4-başvuru-sonucu)
5. [Başvuru geçmişi](#5-başvuru-geçmişi)
6. [Senaryo simülatörü](#6-senaryo-simülatörü)
7. [Portföy paneli](#7-portföy-paneli)
8. [Model karşılaştırma](#8-model-karşılaştırma)
9. [Uyarılar ve hata mesajları](#9-uyarılar-ve-hata-mesajları)
10. [Sorun giderme](#10-sorun-giderme)

---

## 1. Uygulamayı başlatma ve kapatma

**Gerekenler:** Docker Desktop (en az 4 GB bellek ayrılmış) ve depo kopyası.

> **Windows'ta OneDrive uyarısı:** Depoyu OneDrive ile eşitlenen bir klasöre (ör. Masaüstü ya da Belgeler)
> koymayın. OneDrive dosyaları "bulut dosyası" olarak tuttuğunda Docker derlemesi `invalid file request` hatasıyla
> durur. Depoyu `C:\Projeler\` gibi eşitlenmeyen bir klasöre klonlayın.

Depo kökünde:

```bash
scripts/baslat.sh               # derler, arka planda başlatır, hazır olunca adresleri yazar
scripts/baslat.sh --tohum       # ayrıca gösterim için 60 yapay başvuru ekler
```

Windows'ta betiği Git Bash ile çalıştırın. Betik yerine elle başlatmak için:

```bash
cp .env.example .env            # yalnızca ilk seferde
docker compose up --build -d --wait
```

İlk derleme Python ve Node paketleri indirildiği için birkaç dakika sürer (denememizde yaklaşık 4,5 dakika).
Sonraki açılışlar hızlıdır.

| Adres | İçerik |
|---|---|
| http://localhost:3000 | Web uygulaması (bu kılavuzun anlattığı) |
| http://localhost:8000/docs | API belgeleri (geliştiriciler için) |

**Model dosyası:** Eğitilmiş model (`lgbm_bureau20_platt.joblib`) ve model kartı (`model_card.json`) git'e girmez;
`models/artifacts/` klasörüne elle konur. Dosya yoksa uygulama varsayılan olarak sahte modelle açılır ve her sayfada
bunu uyarı olarak gösterir. Model dosyası yokken uygulamanın hiç açılmamasını (gösterimde yanlışlıkla sahte modelle
çalışmamak için) isterseniz `.env` içinde `ALLOW_MOCK_MODEL=0` yapın.

**Gösterim verisi:** Başvuru geçmişi ve portföy paneli boş bir veritabanında boş görünür. Gösterimden önce yapay
başvuru eklemek için:

```bash
docker compose exec api python -m backend.db.seed_demo            # 60 yapay başvuru ekler
docker compose exec api python -m backend.db.seed_demo --replace  # önceki yapay başvuruları silip yeniden ekler
```

Model dosyası sonradan eklendiyse `--replace` ile yapay başvurular gerçek modelle yeniden değerlendirilir.
Elle girilen başvurulara dokunulmaz.

**Kapatma:**

```bash
docker compose down             # durdurur; başvurular saklanır
docker compose down -v          # durdurur ve bütün başvuruları SİLER
```

### Sayfa düzeni

Bütün sayfalar aynı düzendedir:

- **Sol menü:** Sayfalar iki grupta listelenir. *Çalışma alanı* altında Ana sayfa, Yeni başvuru, Başvuru geçmişi
  ve Simülatör; *Analiz* altında Portföy paneli ve Model karşılaştırma vardır. Açık olan sayfa vurgulanır ve
  solunda turkuaz bir çizgi görünür. Sonuç sayfası menüde yoktur; ona bir başvurudan ulaşılır.
- **Model durumu kutusu:** Menünün altında yer alır. Yeşil nokta ve "Model çalışıyor" yazısı, arka ucun ve
  veritabanının çalıştığını gösterir. Kutuda yüklü modelin sürümü de yazar. Sahte model yüklüyse kutuda
  "Sahte model yüklü" uyarısı çıkar.
- **Sayfa başlığı bandı:** Her sayfanın üstündeki koyu petrol mavisi bant, sayfanın adını ve kısa açıklamasını
  verir. Sonuç sayfasında başvurunun sonucu da bu bandın içindedir. Sayfanın içeriği bandın altındaki beyaz
  kartlardadır.
- **Risk renkleri:** Uygulamanın her yerinde Düşük risk yeşil, Orta risk turuncu, Yüksek risk kırmızıdır. Renk
  hiçbir yerde tek başına kullanılmaz; yanında her zaman grup adı ve bir işaret (✓, !, ▲) bulunur.
- **Dar ekranda** (telefon) sol menü sayfanın üstüne yatay olarak geçer; model durumu kutusu ana sayfadaki
  **Servis durumu** kutusunda görünür.

---

## 2. Ana sayfa

![Ana sayfa](kilavuz/01_ana_sayfa.jpg)

**Ne işe yarar:** Uygulamanın ne yaptığını özetler, kayıtlı başvuruların durumunu ve servislerin çalışıp
çalışmadığını gösterir.

- Başlık bandındaki **Yeni başvuru değerlendir** düğmesi forma, **Başvuru geçmişi** düğmesi geçmiş sayfasına
  götürür.
- **Portföy özeti** kayıtlı tahminlerin risk gruplarına dağılımını bir çubukla ve üç kutuda (sayı ve pay) verir.
  Ayrıntılar için **Portföy paneli** bağlantısını kullanın.
- **Son başvurular** en son değerlendirilen beş başvuruyu tutar, amaç, tarih, olasılık ve risk grubuyla listeler.
  Bir satıra tıklayınca o başvurunun sonucu açılır. **Tümünü gör** başvuru geçmişine gider.
- **Sonuç nasıl okunur** bölümü sonuç sayfasındaki olasılık, eşik ve gerekçe kavramlarını dört adımda anlatır.
- **Servis durumu** kutusu üç şeyi gösterir: arka uç çalışıyor mu, veritabanına bağlı mı, hangi model yüklü.
  Model sürümü `mock-0` ise sahte model yüklüdür.

**Sık yapılan hatalar:**
- *Servis durumunda "Bağlanamadı" ya da kırmızı hata görmek.* Uygulama tam açılmadan sayfa yenilenmiştir ya da
  konteynerlerden biri durmuştur. Birkaç saniye bekleyip yenileyin; düzelmezse [Sorun giderme](#10-sorun-giderme).
- *Sarı "Sahte (mock) model yüklü" uyarısını hata sanmak.* Uygulama çalışıyordur, yalnızca model dosyası yoktur.
  Gösterim için yeterlidir; sonuçların gerçek olması için model dosyasını yükleyin.

---

## 3. Yeni başvuru

![Boş başvuru formu](kilavuz/02_basvuru_formu.jpg)

**Ne işe yarar:** Bir başvurunun bilgileri girilir ve değerlendirilir. **Değerlendirilen her başvuru kaydedilir**
ve başvuru geçmişinde görünür.

Form dört bölümden oluşur:

| Bölüm | Alanlar | Zorunlu mu |
|---|---|---|
| Kredi | Kredi tutarı ($), kredi amacı | Evet |
| Başvuran | Yıllık gelir ($), borç/gelir oranı (%), çalışma süresi, ev sahipliği durumu | Çalışma süresi isteğe bağlı ("Bilinmiyor") |
| Kredi geçmişi | FICO puanı, en eski kredi hesabının açılış tarihi, açık kredi hesabı sayısı, kart limiti kullanım oranı (%), son 2 yıldaki gecikme sayısı, son 6 aydaki kredi sorgusu sayısı | Kart limiti kullanım oranı isteğe bağlı |
| Kredi raporu bilgileri | 20 ek alan (ör. toplam döner kredi bakiyesi, kredi dosyasındaki toplam hesap sayısı) | Hepsi isteğe bağlı; boş kutu "bilinmiyor" demektir |

**Nasıl kullanılır:**
1. Alanları doldurun. Terimlerin anlamı için formun üstündeki **Formdaki terimlerin açıklaması**'nı açın.
2. Kredi raporu bilgileri elinizde varsa **Kredi raporu bilgileri (isteğe bağlı, 20 alan)** başlığına tıklayıp
   açın. Yoksa boş bırakın; model eksik bilgiyle de çalışır.
3. **Başvuruyu değerlendir**'e basın. Sonuç sayfası açılır.

Arayüzü denemek için **Örnek değerlerle doldur** formu yapay değerlerle doldurur. **Temizle** formu boşaltır.

![Örnek değerlerle doldurulmuş form](kilavuz/04_form_dolu.jpg)

**Sayı yazımı:**
- Ondalık için virgül de nokta da olur: `15,5` ve `15.5` aynıdır.
- Tutar alanlarında nokta binlik ayırıcıdır: `10.000` on bindir. Kutudan çıkınca tutar kendiliğinden
  `10.000` biçimine getirilir.
- FICO puanı tek bir sayıdır (300–850 arası tam sayı).

Form değerleri tarayıcı sekmesinde saklanır: sayfayı yenilerseniz ya da sonuç sayfasından **Bilgileri düzenle** ile
dönerseniz değerler kaybolmaz. Sekme kapanınca silinir.

**Sık yapılan hatalar:**

![Eksik alanlarla gönderilen form](kilavuz/03_form_hatalari.jpg)

Form eksik ya da hatalı gönderilirse üstte kırmızı bir kutu açılır ve kaç alanın düzeltilmesi gerektiğini yazar.
Kutudaki alan adına tıklayınca o alana gidilir.

| Mesaj | Neden | Ne yapmalı |
|---|---|---|
| Bu alan zorunludur. | Zorunlu alan boş | Değer girin |
| Bir seçenek seçin. | Kredi amacı ya da ev sahipliği seçilmemiş | Listeden seçin |
| Geçerli bir sayı girin. | Sayı alanına harf, `%` ya da `$` yazılmış | Yalnızca sayıyı yazın (`55`, `%55` değil) |
| Tam sayı girin. | FICO, hesap sayısı gibi alanlara ondalık yazılmış | Tam sayı girin |
| En az … olmalıdır. / En çok … olabilir. | Değer izin verilen aralığın dışında (ör. FICO 900) | Aralıktaki bir değer girin |
| … değerinden büyük olmalıdır. | Kredi tutarı 0 girilmiş | Sıfırdan büyük bir tutar girin |
| Gelecekte bir tarih olamaz. | En eski kredi hesabı tarihi bugünden sonra | Geçmiş bir tarih seçin |

- *Borç/gelir oranını kesir olarak yazmak.* %15,5 için `15,5` yazın, `0,155` değil.
- *Yıllık yerine aylık gelir girmek.* Gelir alanı yıllıktır.
- *Kart limiti kullanım oranını bilinmediği için 0 yazmak.* 0 "hiç kullanmıyor" demektir; bilinmiyorsa boş bırakın.
  Aynısı kredi raporu alanları için de geçerlidir.

---

## 4. Başvuru sonucu

![Başvuru sonucu](kilavuz/05_sonuc.jpg)

**Ne işe yarar:** Değerlendirilen başvurunun risk grubunu, geri ödenmeme olasılığını ve gerekçesini gösterir.
Sayfanın adresi başvuru numarasını içerir (`/sonuc/121` gibi); bağlantı başka sekmede ve sonradan da açılır.

**Başlık bandı (sonucun özeti):**
- Bandın üst satırında başvuru numarası, değerlendirme tarihi, kredi tutarı ve amacı yazar.
- **Geri ödenmeme olasılığı** büyük rakamla yazar. Altındaki rozet risk grubunu verir (✓ Düşük, ! Orta,
  ▲ Yüksek). Hemen altında "risk değerlendirmesidir; onay ya da red kararı değildir" notu bulunur.
- **Risk ölçeği** olasılığın iki eşiğe göre yerini gösterir. Ölçek %0'dan başlar ve en az %40'a kadar uzanır
  (olasılık daha yüksekse ölçek de uzar). Grup adları kendi bölümlerinin üstünde, eşikler (%10,8 ve %26,4)
  altında yazar. Beyaz işaret ve üstündeki etiket bu başvurunun yeridir. Olasılık düşük eşiğin altındaysa
  Düşük, iki eşik arasındaysa Orta, yüksek eşik ve üstündeyse Yüksek risktir.
- Sağdaki dört kutu sonucu en çok merak edilen bilgileri tekrarlar: yıllık gelir, FICO puanı, borç/gelir oranı
  ve kart kullanımı.

![Sonucun gerekçesi](kilavuz/06_sonuc_gerekce.jpg)

**Sonucun gerekçesi:**
- Üstteki numaralı kutular sonucu en çok etkileyen üç bilgiyi Türkçe cümleyle, riski artırma ya da azaltma
  yönüyle verir. Boş bırakılan alanlar bu üç cümlede yer almaz.
- **Şelale** olasılığın nasıl oluştuğunu adım adım gösterir:
  - **Başlangıç** satırı, bütün bilgiler ortalama bir başvurudaki gibi olsaydı modelin vereceği olasılıktır.
  - Sonraki beş satır sonucu en çok etkileyen beş bilgidir. Her satırda olasılığın kaç **puan** değiştiği
    yazar. Kırmızı çubuk ve ▲ riski artıran, yeşil çubuk ve ▼ riski azaltan bilgidir.
  - **Diğer … etken** satırı kalan bütün bilgilerin toplam etkisidir.
  - **Bu başvurunun olasılığı** satırı son değerdir; bandaki olasılıkla aynıdır.
  - Puanlar toplanınca başlangıçtan son olasılığa ulaşılır. Bir bilginin kaç puan tuttuğu, bilgilerin bu sırayla
    eklendiği varsayımıyla hesaplanır.
- **Diğer … etkeni göster** kalan bilgileri tek tek açar. Bu listedeki çubuklar yalnızca yönü ve bilgileri
  birbirine göre büyüklüğünü gösterir; yüzde ya da olasılık değildir.
- Eski kayıtlarda ya da şelale hesaplanamadığında şelale yerine yalnızca bu göreli çubuklar görünür.

![Model güvenilirliği ve portföydeki yeri](kilavuz/12_sonuc_guvenilirlik.jpg)

**Model güvenilirliği:**
- Modelin, eğitimde hiç görmediği 2015 kredilerinden oluşan test kümesindeki başarısını verir. **Ayırt etme gücü
  (ROC-AUC)** 0,5 (rastgele tahmin) ile 1 (kusursuz ayrım) arasındadır. Çubuktaki ince çizgi projenin 0,70
  hedefidir; altında güven aralığı ve hedefin karşılanıp karşılanmadığı yazar.
- **Kalibrasyon hatası (ECE)** tahmin edilen olasılıkların gerçekleşen oranlara ne kadar yakın olduğunu verir;
  küçük değer iyidir. **Kurum notuna göre fark** modelin, kredi kurumunun kendi A–G notundan ROC-AUC'de ne kadar
  önde olduğudur.
- **Girdi denetimi** başvurudaki bir değer eğitim verisinde olağan aralığın dışındaysa bunu turuncu bir kutuda
  yazar (örnek: "Tutar/gelir (0,009) … olağan aralığın altında"). Tahmin yine üretilir, ancak o değer için daha az
  güvenilir olabilir. Bütün değerler olağansa "Tüm girdiler … olağan aralıkta" yazar.

**Portföydeki yeri:**
- Bu başvuruyu, aynı modelle değerlendirilen son kayıtlı başvurularla karşılaştırır (sahte model kayıtları
  karşılaştırmaya girmez). Her nokta bir başvurudur; zemin rengi risk grubunu, siyah çizgi ve **Bu başvuru**
  etiketi bu başvurunun yerini gösterir.
- Başlığın altında kaç başvurunun bu başvurudan daha riskli olduğu, alttaki üç kutuda da her risk grubunda kaç
  başvuru olduğu yazar.
- Karşılaştırılacak en az beş başvuru yoksa bu kart görünmez.

**Girilen bilgiler** başvurunun kaydedilen bütün değerlerini, kredi raporu bilgileri girildiyse onları da ayrı
başlık altında gösterir. Kartın altında sonucu üreten model sürümü yazar.

**Düğmeler:**

| Düğme | Yeri | Ne yapar |
|---|---|---|
| Yazdır / PDF olarak kaydet | Başlık bandı | Sonucu yazdırır. Menü ve düğmeler yazdırılmaz; uyarılar ve "karar değildir" notu kalır |
| Bilgileri düzenle | Başlık bandı | Formu bu başvurunun değerleriyle açar. Düzenleyip gönderince **yeni** bir başvuru kaydedilir |
| Simülatörde aç | Başlık bandı | Bu başvurudan başlayan bir senaryo simülatörü açar |
| Başvuru geçmişi | Bandın üstündeki konum satırı ve sayfanın altı | Geçmiş sayfasına gider |
| Yeni başvuru | Sayfanın altı | Boş form açar (sekmede saklanan değerleri siler) |

Sayfanın en altında sağda **İstek kimliği** yazar (ör. `tohum-0060`). Bir sorunu geliştiriciye bildirirken bu
kimliği verin.

**Sık yapılan hatalar:**
- *Risk grubunu onay ya da red kararı gibi okumak.* KrediLens yalnızca risk değerlendirmesi yapar.
- *Gerekçeyi neden-sonuç ilişkisi sanmak.* Gerekçe, modelin bu başvuru için hesabında hangi bilginin sonucu hangi
  yöne çektiğini gösterir; "FICO puanı yükselirse kesin Düşük risk olur" anlamına gelmez. Bir değeri değiştirince
  ne olacağını görmek için simülatörü kullanın.
- *Şelaledeki puanları birbirinden bağımsız sanmak.* Bir bilginin kaç puan tuttuğu, öncekilerin eklenmiş olmasına
  bağlıdır. Tek bir bilgiyi değiştirmenin etkisini simülatörde görün.
- *Model güvenilirliği kartını bu başvuruya özel sanmak.* Oradaki ROC-AUC ve ECE modelin genel test başarısıdır;
  bu başvuruya özel olan yalnızca girdi denetimidir.
- *"Bilgileri düzenle" ile eski kaydın değiştiğini düşünmek.* Eski kayıt aynen kalır; gönderilen düzeltme yeni
  başvuru numarası alır.

---

## 5. Başvuru geçmişi

![Başvuru geçmişi](kilavuz/07_gecmis.jpg)

**Ne işe yarar:** Kaydedilen bütün başvuruları en yeniden eskiye listeler.

- Her satırda başvuru numarası, tarih, tutar, amaç, FICO, olasılık ve risk grubu yer alır.
- **Sonucu aç** o başvurunun sonuç sayfasını açar.
- Sayfa başına 20 başvuru gösterilir; altta **Önceki** / **Sonraki** düğmeleri ve toplam başvuru sayısı vardır.
- Sahte modelle üretilen satırların risk grubunun altında "Sahte model" yazar.

**Sık yapılan hatalar:**
- *Simülatörde denenen senaryoları geçmişte aramak.* Simülatör hiçbir şey kaydetmez; yalnızca **Başvuruyu
  değerlendir** ile gönderilen başvurular listelenir.
- *Aynı başvurunun iki kez görünmesine şaşırmak.* "Bilgileri düzenle" ile yeniden gönderilen başvuru ayrı bir
  kayıttır.

---

## 6. Senaryo simülatörü

![Senaryo simülatörü](kilavuz/08_simulator.jpg)

**Ne işe yarar:** Bir başvurunun bilgilerini değiştirip olasılığın ve risk grubunun nasıl değiştiğini gösterir.
"Ne olurdu" sorusu içindir. **Buradaki denemeler kaydedilmez;** başvuru geçmişine ve portföy paneline girmez.

**Nasıl kullanılır:**
1. Simülatörü bir sonuç sayfasındaki **Simülatörde aç** düğmesiyle açın. Simülatör o başvurunun değerleriyle
   başlar ve üstte "Başlangıç: … numaralı başvuru" yazar. Sol menüden açarsanız örnek bir başvuruyla başlar.
2. Sol taraftaki kaydırıcıyı sürükleyin ya da yanındaki kutuya değer yazın. Sağdaki **Senaryonun sonucu**
   kendiliğinden güncellenir.
3. Kredi amacı, ev sahipliği ve çalışma süresi listeden, kredi raporu alanları kutulara yazılarak değiştirilir.
   Kutuya yazdıktan sonra Enter'a basın ya da kutudan çıkın.
4. **Başlangıç değerlerine dön** bütün değişiklikleri geri alır.

![Değer değiştirildikten sonra](kilavuz/09_simulator_degisiklik.jpg)

Bir değer değişince değiştirilen alanın üstünde başlangıç değeri, sonuç kutusunda da olasılığın ne kadar değiştiği
ve risk grubunun nereden nereye geçtiği yazar.

Sayfanın altındaki **Sonucun gerekçesi**, sonuç sayfasındaki şelalenin aynısıdır ve her değişiklikte yeniden
hesaplanır. Bir değeri değiştirdikten sonra hangi satırın değiştiğine bakarak etkisini görebilirsiniz.

**Sık yapılan hatalar:**
- *Kaydırıcının sınırını değerin sınırı sanmak.* Kaydırıcı aralıkları gezinmek içindir; daha büyük ya da küçük
  bir değer için yanındaki kutuya yazın.
- *Kutuya yazıp sonucun değişmesini beklemek.* Kredi raporu alanlarında Enter'a basın ya da kutudan çıkın.
- *En eski kredi hesabının tarihini değiştirmeye çalışmak.* Bu alan simülatörde değiştirilmez.
- *Simülatör sonucunu kaydedilmiş sanmak.* Kalıcı bir değerlendirme için başvuruyu formdan gönderin.

---

## 7. Portföy paneli

![Portföy paneli](kilavuz/10_portfoy.jpg)

**Ne işe yarar:** Kaydedilen tahminlerin risk gruplarına ve günlere göre özetini verir.

- **Süzgeçler:** başlangıç ve bitiş tarihi, model sürümü ve **Sahte model tahminlerini dahil et** kutusu.
- **Özet kartları:** toplam tahmin, ortalama geri ödenmeme olasılığı, Yüksek risk payı.
- **Risk gruplarına göre dağılım:** her grubun payı, tahmin sayısı ve ortalama olasılığı.
- **Günlere göre tahmin sayısı:** risk gruplarına göre renklendirilmiş grafik. Grafiğin altındaki **Tablo olarak
  göster** aynı sayıları tablo hâlinde verir.
- **Model sürümüne göre tahmin sayısı:** hangi modelle kaç tahmin yapıldığı.

**Sık yapılan hatalar:**
- *Sahte model tahminlerinin sayılara karıştığını fark etmemek.* Gerçek model yüklendikten sonra eski sahte model
  kayıtlarını dışarıda bırakmak için kutunun işaretini kaldırın ya da model sürümünü seçin.
- *Günleri yerel saate göre okumak.* Günler UTC'ye göredir; gece yarısına yakın başvurular bir önceki ya da sonraki
  güne düşebilir.
- *Eşikler değiştikten sonra eski ve yeni kayıtları karşılaştırmak.* Risk grubu, tahmin yapıldığı andaki eşiklerle
  kaydedilir. Eşikler değiştiyse kayıtları model sürümü ya da tarih süzgeciyle ayırın.

---

## 8. Model karşılaştırma

![Model karşılaştırma](kilavuz/11_modeller.jpg)

**Ne işe yarar:** Eğitilen modellerin ölçütlerini ve projenin son sonuçlarını gösterir. Sayılar depodaki dosyalardan
okunur (test sonuçları `reports/test/test_results.json`, doğrulama ölçütleri `reports/bureau_metrics.json`); bu
sayfada yeniden hesaplanmaz.

- **Test kümesi sonuçları (2015)** projenin son sonuçlarıdır. Model, seçimlerde hiç kullanılmamış 283.026
  kredilik 2015 kümesinde, dondurulmuş hâliyle bir kez ölçüldü.
  - **Hipotez tablosu** her hipotezin değerini, %95 güven aralığını ve sonucunu (yeşil ✓ ya da kırmızı ✕) verir:
    H3 (ROC-AUC en az 0,70), H4 (aynı red oranında kurum notundan daha iyi ayırt etme ve net kâr), H5 (Yüksek
    grubun batık oranı Düşük grubunkinin en az 3 katı), H8 (tümünü kabul etmeye göre net kâr).
  - **Model kolları** üç modelin test ROC-AUC'sini ve güven aralığını karşılaştırır. Kolların girdi sayıları
    farklıdır (13 / 13 / 33).
  - Sağdaki iki kutu kalibrasyonu verir: **ECE** ve **ortalama tahmin − gözlenen** (eksi değer, modelin riski
    ortalamada biraz düşük tahmin ettiğini gösterir).
- **Doğrulama kümesinde ayırt etme gücü** grafiği her modelin 2014 doğrulama kümesindeki ROC-AUC değerini (nokta)
  ve %95 güven aralığını (yatay çizgi) gösterir. Eksen sıfırdan başlamaz.
- **Doğrulama kümesi ölçüt tablosu** ROC-AUC, KS, Brier, ECE ve lojistik regresyona göre ROC-AUC farkını verir.
  ROC-AUC ve KS için yüksek, Brier ve ECE için düşük değer daha iyidir. Terimlerin anlamı için **Ölçütlerin
  açıklaması**'nı açın.
- **Notlar ve kaynak** bölümü ana modelin nasıl seçildiğini, ölçüt dosyasını ve API'de o an yüklü modeli yazar.

**Sık yapılan hatalar:**
- *Doğrulama tablosunu son sonuç sanmak.* Doğrulama ölçütleri (2014) model ve eşik seçiminde kullanıldığı için
  biraz iyimserdir. Son sonuçlar sayfanın üstündeki test kümesi bölümündedir.
- *"Karşılanmadı" sonucunu hata sanmak.* H3 hedefi (0,70) testte karşılanmadı; bu gerçek sonuçtur ve sonradan
  değiştirilmez.
- *Güven aralıkları örtüşen iki modelden birini kesin daha iyi saymak.* Aralıklar örtüşüyorsa fark kesin değildir.
- *"API'de yüklü model" satırında `mock-0` görüp tablonun sahte olduğunu düşünmek.* Tablo eğitim sonuçlarını
  dosyadan okur; o satır yalnızca o an hangi modelin tahmin ürettiğini gösterir.

---

## 9. Uyarılar ve hata mesajları

| Görünüm | Anlamı | Ne yapmalı |
|---|---|---|
| Sarı kutu: "Sahte (mock) model kullanıldı" | Eğitilmiş model dosyası yüklü değil; olasılıklar ve gerekçeler gerçek değil | Model dosyasını `models/artifacts/` altına koyup API'yi yeniden başlatın |
| Sarı kutu: "Risk grubu geçici eşiklerle belirlendi" | Model kartı (`model_card.json`) yok ya da yüklü modelle eşleşmiyor | Model kartını model dosyasıyla birlikte koyun |
| Gri not: "eşiklerinin geçici mi kalibre mi olduğu kaydedilmemiş" | Eski bir kayıtta bu bilgi tutulmamış | Bir şey yapmak gerekmez |
| Kırmızı kutu: "Sunucuya ulaşılamadı. Bağlantınızı denetleyip yeniden deneyin." | Web uygulaması arka uca ulaşamıyor | Konteynerlerin çalıştığını denetleyin ([Sorun giderme](#10-sorun-giderme)) |
| Kırmızı kutu ve "İstek no: …" | Sunucu isteği tamamlayamadı | **Yeniden dene** düğmesine basın; sürerse istek numarasını geliştiriciye iletin |
| Turuncu kutu (sonuç sayfası, Girdi denetimi): "… olağan aralığın altında/üstünde" | Girilen bir değer eğitim verisinde nadir görülür | Değeri denetleyin. Doğruysa bir şey yapmak gerekmez; sonuç o değer için daha az güvenilir olabilir |
| Sol menüde turuncu nokta ve "Servise bağlanılamadı" | Web uygulaması arka uca ulaşamıyor | Konteynerlerin çalıştığını denetleyin ([Sorun giderme](#10-sorun-giderme)) |

**İstek numarası:** Hata kutularında görünen "İstek no" sunucu günlüğündeki kaydı bulmayı sağlar. Geliştirici şu
komutla ilgili satırları bulur:

```bash
docker compose logs api | grep <istek no>
```

---

## 10. Sorun giderme

| Sorun | Çözüm |
|---|---|
| http://localhost:3000 açılmıyor | `docker compose ps` ile üç servisin (db, api, web) çalıştığına bakın. Çalışmıyorsa `docker compose up -d --wait` |
| Port kullanımda hatası | `.env` dosyasında `WEB_PORT` ya da `API_PORT`'u değiştirip yeniden başlatın |
| Docker komutları "cannot connect to the Docker daemon" ya da "dockerDesktopLinuxEngine" hatası veriyor | Docker Desktop kapalıdır; açıp hazır olmasını bekleyin |
| Windows'ta derleme `invalid file request …` hatasıyla duruyor | Depo OneDrive ile eşitlenen bir klasördedir. Depoyu `C:\Projeler\` gibi eşitlenmeyen bir klasöre klonlayıp oradan başlatın |
| macOS'ta derleme "pass --allow=fs.read=..." diyerek duruyor | Depo yolunda Türkçe karakter vardır; `scripts/baslat.sh` ile başlatın (betik bunu düzeltir) |
| Her sayfada "sahte model" uyarısı | `models/artifacts/lgbm_bureau20_platt.joblib` dosyası eksik |
| Başvuru geçmişi ve portföy paneli boş | Veritabanında başvuru yok; bir başvuru gönderin ya da gösterim verisi ekleyin ([Bölüm 1](#1-uygulamayı-başlatma-ve-kapatma)) |
| Bütün başvuruları silip baştan başlamak | `docker compose down -v`, sonra yeniden başlatın. **Geri alınamaz;** önce `scripts/backup_db.sh` ile yedek alın |
