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

> Hazırlayan: Furkan COŞKUN · 13 Aralık 2026. Sayfaların ne yaptığı Bölüm 6.3'te anlatılır; burada ölçütün
> sağlandığının kanıtı vardır. Sayılar uçtan uca sınamaların çıktısından alınmıştır.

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
