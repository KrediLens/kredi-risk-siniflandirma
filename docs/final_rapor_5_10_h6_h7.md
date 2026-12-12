# Final raporu — 5.10 H6 ve H7 (taslak)

> Hazırlayan: Dila ALPAY · 11 Aralık 2026 · Bölüm 5.10'un Dila'ya düşen kısmı (H6 ve H7'nin süre ölçütü). H7'nin
> "7 sayfa" kısmı Furkan'ındır; yeri aşağıda ayrıldı.
>
> Bu bölüm `docs/final_rapor_iskelet.md`'deki yer tutucu düzeninin dışındadır: sayılar test kümesinden değil, arka
> ucun kendi ölçüm betiklerinin çıktılarından alınır. Her sayının kaynağı paragrafın sonunda yazılıdır. Ölçüm
> yeniden alınırsa bu metindeki sayılar o dosyalarla birlikte güncellenir.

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

#### 5.10.3 H7 — Yedi sayfa *(Furkan)*

*Bu kısım Furkan tarafından yazılacak (sayfalar, uçtan uca sınamalar, kullanıcı denemesi).*
