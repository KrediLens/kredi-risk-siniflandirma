# KrediLens kullanım kılavuzu

Bu kılavuz, KrediLens web uygulamasını ilk kez açan birinin yedi sayfayı sırasıyla kullanabilmesi için yazıldı.
Her sayfa için bir ekran görüntüsü, sayfanın ne işe yaradığı, nasıl kullanılacağı ve sık yapılan hatalar verilir.

> **KrediLens ne yapar?** Bir kredi başvurusunu yalnızca başvuru anında bilinen bilgilerle Düşük, Orta ya da
> Yüksek risk grubuna ayırır ve sonucun gerekçesini Türkçe açıklar. **Sonuç bir risk değerlendirmesidir; onay ya da
> red kararı değildir.**

> **Ekran görüntüleri hakkında:** Görüntüler eğitilmiş model dosyası yüklenmeden, sahte (mock) modelle alındı.
> Bu yüzden sayfalarda sarı "Bu sonuç gerçek değildir" kutusu görünür ve olasılıklar gerçek değildir. Gerçek model
> yüklendiğinde bu kutu kalkar; sayfaların düzeni değişmez. **Dondurulmuş model dosyası (`lgbm_bureau20_platt.joblib`)
> ve model kartı geldiğinde ekran görüntüleri ve örnek sayılar gerçek modelin çıktılarıyla güncellenecektir.**

## İçindekiler

1. [Uygulamayı başlatma ve kapatma](#1-uygulamayı-başlatma-ve-kapatma)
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
`models/artifacts/` klasörüne elle konur. Dosya yoksa uygulama sahte modelle açılır ve her sayfada bunu uyarı
olarak gösterir.

**Gösterim verisi:** Başvuru geçmişi ve portföy paneli boş bir veritabanında boş görünür. Gösterimden önce yapay
başvuru eklemek için:

```bash
docker compose exec api python -m backend.db.seed_demo
```

**Kapatma:**

```bash
docker compose down             # durdurur; başvurular saklanır
docker compose down -v          # durdurur ve bütün başvuruları SİLER
```

---

## 2. Ana sayfa

![Ana sayfa](kilavuz/01_ana_sayfa.jpg)

**Ne işe yarar:** Uygulamanın ne yaptığını özetler ve servislerin çalışıp çalışmadığını gösterir.

- **Servis durumu** kutusu üç şeyi gösterir: arka uç çalışıyor mu, veritabanına bağlı mı, hangi model yüklü.
  Model sürümü `mock-0` ise sahte model yüklüdür.
- **Sonuç nasıl okunur** bölümü sonuç sayfasındaki olasılık, eşik ve gerekçe kavramlarını dört maddede anlatır.
- **Yeni başvuru değerlendir** düğmesi forma götürür.
- Üstteki gezinme çubuğundan bütün sayfalara geçilir (sonuç sayfası hariç; ona bir başvurudan ulaşılır).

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
Sayfanın adresi başvuru numarasını içerir (`/sonuc/61` gibi); bağlantı başka sekmede ve sonradan da açılır.

**Nasıl okunur:**
- **Risk grubu** (Düşük / Orta / Yüksek) ve **geri ödenmeme olasılığı** en üsttedir.
- Renkli çubuk olasılığın iki eşiğe göre yerini gösterir. Olasılık düşük eşiğin altındaysa Düşük, iki eşik
  arasındaysa Orta, yüksek eşik ve üstündeyse Yüksek risktir. Eşikler çubuğun altında yazar.
- Başlıktaki satır başvuru numarasını, tarihini ve sonucu üreten model sürümünü verir.

![Sonucun gerekçesi](kilavuz/06_sonuc_gerekce.jpg)

- **Sonucun gerekçesi** sonucu en çok etkileyen üç bilgiyi Türkçe cümleyle, riski artırma ya da azaltma yönüyle
  sıralar. Boş bırakılan alanlar bu üç cümlede yer almaz; altındaki çubuklarda ve "Diğer etkenleri göster"
  bölümünde bütün etkenler görünür.
- **Etkenlerin yönü ve göreli büyüklüğü** çubukları etkenleri birbiriyle karşılaştırmak içindir: sağa uzanan çubuk
  riski artıran, sola uzanan riski azaltan etkendir. Çubuk uzunluğu yüzde ya da olasılık değildir.
- **Girilen bilgiler** bölümü başvurunun kaydedilen değerlerini gösterir.

**Düğmeler:**

| Düğme | Ne yapar |
|---|---|
| Yazdır / PDF olarak kaydet | Sonucu yazdırır. Gezinme ve düğmeler yazdırılmaz; uyarılar ve "karar değildir" notu kalır |
| Bilgileri düzenle | Formu bu başvurunun değerleriyle açar. Düzenleyip gönderince **yeni** bir başvuru kaydedilir |
| Simülatörde aç | Bu başvurudan başlayan bir senaryo simülatörü açar |
| Başvuru geçmişi | Geçmiş sayfasına gider |
| Yeni başvuru | Boş form açar (sekmede saklanan değerleri siler) |

**Sık yapılan hatalar:**
- *Risk grubunu onay ya da red kararı gibi okumak.* KrediLens yalnızca risk değerlendirmesi yapar.
- *Gerekçeyi neden-sonuç ilişkisi sanmak.* Gerekçe, modelin bu başvuru için hesabında hangi bilginin sonucu hangi
  yöne çektiğini gösterir; "FICO puanı yükselirse kesin Düşük risk olur" anlamına gelmez. Bir değeri değiştirince
  ne olacağını görmek için simülatörü kullanın.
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
   başlar ve üstte "Başlangıç: … numaralı başvuru" yazar. Gezinme çubuğundan açarsanız örnek bir başvuruyla başlar.
2. Sol taraftaki kaydırıcıyı sürükleyin ya da yanındaki kutuya değer yazın. Sağdaki **Senaryonun sonucu**
   kendiliğinden güncellenir.
3. Kredi amacı, ev sahipliği ve çalışma süresi listeden, kredi raporu alanları kutulara yazılarak değiştirilir.
   Kutuya yazdıktan sonra Enter'a basın ya da kutudan çıkın.
4. **Başlangıç değerlerine dön** bütün değişiklikleri geri alır.

![Değer değiştirildikten sonra](kilavuz/09_simulator_degisiklik.jpg)

Bir değer değişince değiştirilen alanın üstünde başlangıç değeri, sonuç kutusunda da olasılığın ne kadar değiştiği
ve risk grubunun nereden nereye geçtiği yazar (örnekte FICO 692 → 760 ile "Orta → Düşük").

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

**Ne işe yarar:** Eğitilen modellerin ölçütlerini karşılaştırır. Sayılar depodaki ölçüt dosyasından
(`reports/bureau_metrics.json`) okunur; bu sayfada yeniden hesaplanmaz.

- **Ayırt etme gücü** grafiği her modelin ROC-AUC değerini (nokta) ve %95 güven aralığını (yatay çizgi) gösterir.
  Eksen sıfırdan başlamaz.
- **Ölçüt tablosu** ROC-AUC, KS, Brier, ECE ve lojistik regresyona göre ROC-AUC farkını verir. ROC-AUC ve KS için
  yüksek, Brier ve ECE için düşük değer daha iyidir. Terimlerin anlamı için **Ölçütlerin açıklaması**'nı açın.
- **Notlar ve kaynak** bölümü ana modelin nasıl seçildiğini, ölçüt dosyasını ve API'de o an yüklü modeli yazar.

**Sık yapılan hatalar:**
- *Bu sayıları son sonuç sanmak.* Ölçütler doğrulama kümesinde (2014) hesaplanmıştır; test kümesi (2015) henüz
  açılmadı. Sayfanın üstündeki kutu bunu belirtir.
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
| macOS'ta derleme "pass --allow=fs.read=..." diyerek duruyor | Depo yolunda Türkçe karakter vardır; `scripts/baslat.sh` ile başlatın (betik bunu düzeltir) |
| Her sayfada "sahte model" uyarısı | `models/artifacts/lgbm_bureau20_platt.joblib` dosyası eksik |
| Başvuru geçmişi ve portföy paneli boş | Veritabanında başvuru yok; bir başvuru gönderin ya da gösterim verisi ekleyin ([Bölüm 1](#1-uygulamayı-başlatma-ve-kapatma)) |
| Bütün başvuruları silip baştan başlamak | `docker compose down -v`, sonra yeniden başlatın. **Geri alınamaz;** önce `scripts/backup_db.sh` ile yedek alın |
