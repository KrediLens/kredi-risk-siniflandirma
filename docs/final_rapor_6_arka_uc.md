# Final raporu — 6. Web uygulaması: arka uç (taslak)

> Hazırlayan: Dila ALPAY · 11 Aralık 2026 · Bölüm 6'nın arka uç kısmı. Ön yüz ve Docker kısımları Furkan'ındır;
> yerleri aşağıda ayrıldı. Bölüm numaraları öneridir, birleştirmede Furkan'ın kısımlarıyla birlikte verilir.
>
> Metin yalnızca depodaki koddan yazılmıştır; her paragrafın sonunda kaynağı yazılıdır. Arka ucun ayrıntılı
> kullanım belgesi `backend/README.md`'dir.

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

### 6.3 Ön yüz *(Furkan)*

> Hazırlayan: Furkan COŞKUN · 13 Aralık 2026. Metin yalnızca depodaki koddan yazılmıştır; her paragrafın sonunda
> kaynağı yazılıdır. Arayüzün adım adım kullanımı `docs/kullanim_kilavuzu.md`'dedir.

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

### 6.4 Kurulum ve dağıtım *(Furkan)*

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
