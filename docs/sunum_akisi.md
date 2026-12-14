# Final sunumu: akış ve canlı gösterim senaryosu

Bu belge final sunumunun akışını, canlı gösterimde izlenecek adımları ve gösterimden önce yapılacak hazırlığı
anlatır. Slaytların kendisi değildir. Sayılar `reports/test/` çıktılarından ve `docs/final_rapor_sonuclar.md`
dosyasından alınmıştır; sunuma başka bir kaynaktan sayı konmamalıdır.

Süreler hedeftir: prova yapılmamıştır, gerçek süreler provada ölçülüp bu belgeye işlenmelidir.

## 1. Ana ileti

Sunum tek bir soruyu yanıtlar: **yalnızca başvuru anındaki bilgileri kullanan bir model, kredi kurumunun kendi
notundan daha iyi ayırıyor mu ve bu fark parasal olarak ne ediyor?**

Yanıt: evet, küçük ama tutarlı bir farkla. Modelin kendi ayırt etme gücü ise hedefin altında kaldı. İkisi de
aynı açıklıkla söylenir.

## 2. Slayt akışı

Her slayt tek bir iddia taşır; iddia slaytın başlığıdır.

| No | Başlık (iddia) | İçerik | Sunan | Hedef süre |
|---:|---|---|---|---:|
| 1 | KrediLens: kredi başvurularını risk gruplarına ayırmak | Proje adı, ekip, ders | Furkan | 0:30 |
| 2 | Soru: model kurumun notunu geçebilir mi? | Araştırma sorusu, sekiz hedef (H1–H8) | Furkan | 1:00 |
| 3 | Veri: 618.584 kredi, zamana göre bölündü | Eğitim 2007–2013 (172.988), doğrulama 2014 (162.570), test 2015 (283.026) | Tunahan | 1:00 |
| 4 | Kurumun kararından sonra oluşan hiçbir bilgi modele girmedi | Sızıntı kuralı: not, faiz, taksit ve kredi sonrası alanlar dışarıda | Tunahan | 1:00 |
| 5 | Kazanç model türünden değil, ek girdilerden geldi | Test ROC-AUC: lojistik regresyon 0,653; LightGBM (13 girdi) 0,658; ana model (33 girdi) 0,684 | Tunahan | 1:00 |
| 6 | Test kümesi bir kez açıldı | Dondurma, açılış planı, 10 Aralık 2026, plandan sapma yok | Tunahan | 0:45 |
| 7 | H3 karşılanmadı: ROC-AUC 0,684, hedef 0,70 | Güven aralığı 0,682–0,687; kurumun notu aynı kredilerde 0,668 | Tunahan | 1:00 |
| 8 | Model kurumun notunu geçiyor | ROC-AUC farkı +0,017 (0,014–0,019); net kâr farkı 1.000 $ başına +2,33 $ (1,94–2,68) | Tunahan | 1:15 |
| 9 | Risk grupları anlamlı ayrışıyor | Batık oranı Düşük %7,5, Orta %18,8, Yüksek %32,8; oran 4,4 kat | Tunahan | 0:45 |
| 10 | Parasal etki: red politikası 9,9 milyon $ kazandırırdı | Önlenen kayıp 44,7, kaçırılan gelir 34,8 milyon $; kurum notuna göre 8,4 milyon $ fazla | Tunahan | 1:00 |
| 11 | Her sonuç üç Türkçe gerekçeyle açıklanıyor | SHAP, taban olasılık, şelale; 1.000 başvurunun hepsinde üretildi | Dila | 1:00 |
| 12 | Canlı gösterim | Bölüm 3'teki senaryo | Furkan | 3:00 |
| 13 | Sistem sınandı | 191 arka uç sınaması, 81 uçtan uca senaryo (üç tarayıcı ayarında 243 koşu); tek kullanıcıda p95 88,8 ms | Dila | 0:45 |
| 14 | Sınırlılıklar ve sonraki adımlar | Yalnızca onaylanmış krediler; 2015'te olasılıklar 1,4 puan düşük; küçük işletmede zayıf; kullanıcı denemesi yok | Furkan | 1:00 |

Toplam hedef: 15 dakika. Süre aşılırsa önce 4 ve 6 kısaltılır; 7, 8 ve 12 kısaltılmaz.

**Yedek slaytlar** (yalnızca soru gelirse): kalibrasyon ve 2015 çeyrekleri; eşiklerin nasıl seçildiği ve kayıp
oranına duyarlılık; alt grup tablosu; eş zamanlı kullanıcıda yanıt süresi (20 kullanıcıda p95 1,6 saniye);
mimari (üç servis, vekil yol).

## 3. Canlı gösterim senaryosu

Gösterim gerçek modelle yapılır. Aşağıdaki sonuçlar 14 Aralık 2026'da dondurulmuş modelle
(`lgbm_bureau20_platt`) çalışan yığında görülmüştür; model dosyası değişmediği sürece aynı çıkar.

| Adım | Ne yapılır | Ne gösterilir |
|---:|---|---|
| 1 | Ana sayfa açılır | Servis durumu: model sürümü `lgbm_bureau20_platt`, veritabanı bağlı; portföy özeti ve son başvurular |
| 2 | **Yeni başvuru** → **Örnek değerlerle doldur** → **Başvuruyu değerlendir** | Sonuç: geri ödenmeme olasılığı %10,4, **Düşük risk**; olasılığın ölçekteki yeri |
| 3 | Sonuç sayfasında aşağı inilir | Üç cümlelik gerekçe ve şelale: taban olasılıktan modelin olasılığına adım adım |
| 4 | "Model güvenilirliği" kutusu gösterilir | Test ROC-AUC 0,684, hedefin karşılanmadığı; sistem bunu gizlemiyor |
| 5 | **Bilgileri düzenle** → kredi amacı **Küçük işletme** yapılır → yeniden değerlendirilir | Olasılık %29,8, **Yüksek risk**; şelalede en büyük adım kredi amacı; modelin bu grupta daha az güvenilir olduğunu söyleyen not |
| 6 | **Simülatörde aç** → kredi tutarı 40.000 $ yapılır | Sonuç anında değişir; "eğitim verisindeki olağan aralığın üstünde" uyarısı; simülatör kayıt yazmaz |
| 7 | **Portföy paneli** açılır | Risk gruplarının dağılımı, günlük sayılar |
| 8 | **Model karşılaştırma** → sayfanın sonu | 2015 test sonuçları ve "Amaçlanan kullanım ve sınırlılıklar" |

Söylenecek tek cümle (adım 4 ve 8 için): "Sistem kendi sınırlarını kullanıcıya gösteriyor."

## 4. Gösterimden önce hazırlık

1. Model dosyaları yerinde mi: `models/artifacts/lgbm_bureau20_platt.joblib` ve `models/artifacts/model_card.json`.
2. `.env` içinde `ALLOW_MOCK_MODEL=0` olsun. Böylece model dosyası eksikse API hiç açılmaz; gösterim yanlışlıkla
   sahte modelle yapılmaz.
3. Yığın başlatılır ve geçmiş ile portföy paneli dolu açılsın diye gösterim verisi eklenir:

   ```bash
   scripts/baslat.sh --tohum
   ```

4. Denetim: `http://localhost:8000/health` yanıtında `"is_mock_model": false` ve
   `"model_version": "lgbm_bureau20_platt"` görülmeli. Ana sayfada "Sahte model" uyarısı olmamalı.
5. Uçtan uca sınamalar gösterim veritabanında koşturulmamalı: her koşu veritabanına onlarca başvuru yazar.
   Koşturulduysa veritabanı sıfırlanıp (`docker compose down -v`) 3. adım yinelenir.
6. Tarayıcı yakınlaştırması %125, tam ekran; bildirimler kapalı.

## 5. Bir şey ters giderse

| Sorun | Ne yapılır |
|---|---|
| Sayfa açılmıyor | `docker compose ps`; servislerden biri çalışmıyorsa `scripts/baslat.sh` |
| API açılmıyor, günlükte model dosyası hatası | Model dosyaları `models/artifacts/` altında değil; 4.1'e dönülür |
| Ana sayfada "Sahte model" yazıyor | `.env` içinde `ALLOW_MOCK_MODEL=0` yapılıp yığın yeniden başlatılır |
| Gösterim sırasında hiçbir şey çalışmıyor | Ekran kaydına geçilir (aşağıda) |

**Ekran kaydı.** Gösterimin ekran kaydı henüz alınmamıştır. Sunumdan önce Bölüm 3'teki sekiz adım gerçek modelle
bir kez kaydedilmeli ve dosya ekibin Drive klasörüne konmalıdır (video depoya girmez).

## 6. Beklenen sorular

- **Model neden 0,70'e ulaşmadı?** Kurumun kendi değerlendirmesini taşıyan alanlar (not, faiz, taksit) bilerek
  dışarıda bırakıldı, çünkü soru modeli o notla karşılaştırmak. Veri yalnızca onaylanmış kredilerden oluşuyor;
  kurumun elemesinden geçmiş, birbirine benzeyen başvurular arasında sıralama yapmak daha zor. Kurumun notu da
  aynı kredilerde 0,668'de kalıyor. Hedef sonuç görüldükten sonra değiştirilmedi.
- **Reddedilen başvurular ne oldu?** Veride yoklar; modelin onlardaki davranışı bilinmiyor. Bu bir sınırlılık.
- **9,9 milyon $ gerçek bir kazanç mı?** Hayır, geriye dönük bir karşılaştırma ölçütü. Reddedilen başvuruların
  yerine başka kredi verilmediğini varsayar; fonlama maliyeti ve işletme gideri hesapta yok.
- **Sistem Türkiye'de kullanılabilir mi?** Bu hâliyle hayır. Veri 2007–2015 ABD verisi; bir kurumda ancak o
  kurumun verisiyle yeniden kurulup sınanarak kullanılabilir.
- **Model adil mi?** Ölçülemedi: veride ırk, cinsiyet, yaş gibi alanlar yok.
- **Sonuç bir karar mı?** Hayır. Çıktı risk değerlendirmesidir; onay ya da red kararını kredi uzmanı verir.

## 7. Kaynaklar

- Test sonuçları: `reports/test/`, `docs/final_rapor_sonuclar.md`
- H6 ve H7 ölçümleri, uçtan uca sınamalar: `docs/final_rapor_5_10_h6_h7.md`
- Sınırlılıklar: `docs/model_karti.md` Bölüm 10
- Kurulum: `README.md` ("Docker ile çalıştırma")
- Sayfaların kullanımı: `docs/kullanim_kilavuzu.md`
