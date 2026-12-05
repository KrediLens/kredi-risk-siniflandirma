# KrediLens ön yüz (Next.js)

Sorumlu: Furkan COŞKUN

Next.js (App Router), React, TypeScript ve Tailwind CSS ile yazılmıştır.

## Çalıştırma

Önce arka ucu başlatın (depo kökündeki `backend/README.md`). Ardından:

```bash
cd frontend
cp .env.example .env.local     # arka uç başka bir adresteyse API_INTERNAL_URL'i düzenleyin
npm install
npm run dev                    # http://localhost:3000
```

Üretim derlemesi: `npm run build && npm start`. Denetimler: `npm run lint`, `npm run typecheck`.

Docker ile üç servisin birlikte çalıştırılması depo kökündeki `README.md` dosyasında anlatılır
(`frontend/Dockerfile`, çok aşamalı derleme; `next.config.ts` içindeki `output: "standalone"` bunun içindir).

## Arka uca erişim

Tarayıcı arka uca doğrudan gitmez. İstekler aynı kökenli `/api/*` yoluna atılır; Next.js sunucusu bunları
`API_INTERNAL_URL` adresine iletir (`app/api/[...path]/route.ts`). Bu yüzden arka uçta CORS ayarı gerekmez
ve adres istek anında okunur.

## Klasörler

| Yol | İçerik |
|---|---|
| `app/` | Sayfalar ve yerleşim |
| `app/api/[...path]/` | Arka uç vekili |
| `components/` | Ortak bileşenler |
| `lib/api.ts` | API istemcisi ve hata türü |
| `lib/types.ts` | Arka uç yanıt türleri |
| `lib/nav.ts` | Gezinme çubuğundaki sayfalar |
| `lib/useApiData.ts` | GET uç noktaları için yükleme / hata / yeniden deneme kancası |
| `lib/risk.ts` | Risk grubu renkleri ve simgeleri (grafikler) |

## Uçtan uca sınamalar

Playwright senaryoları `e2e/` altındadır ve **çalışan bir yığına** karşı koşar (web + API + veritabanı);
yığını kendileri başlatmaz.

```bash
# 1) Yığını başlatın (depo kökünde)
docker compose up -d --wait
# 2) Tarayıcıları bir kez kurun, sonra senaryoları çalıştırın (frontend/ içinde)
npx playwright install chromium webkit
npm run e2e                 # üç ayar: masaüstü Chromium, telefon Chromium, masaüstü WebKit
npm run e2e:chromium        # yalnızca masaüstü Chromium
E2E_BASE_URL=http://sunucu:3000 npm run e2e   # başka bir adrese karşı
```

| Dosya | Kapsam |
|---|---|
| `ana-sayfa.spec.ts` | Servis durumu, gezinme, arka uca ulaşılamama, "içeriğe geç" bağlantısı |
| `basvuru.spec.ts` | Form doğrulaması, 422 ve 502 yanıtları, gönderilen gövde, sonuç sayfası, boş gerekçe |
| `portfoy.spec.ts` | Yeni başvurunun toplamı artırması, boş durum, süzgeçler, hata ve yeniden deneme |
| `modeller.spec.ts` | Tablodaki sayıların ölçüt uç noktasıyla eşleşmesi, 503 durumu |
| `erisilebilirlik.spec.ts` | Her sayfada axe taraması (WCAG 2.2 AA) ve yatay taşma denetimi |
| `gecmis.spec.ts` | Yeni başvurunun geçmişte görünmesi, sonucun başka sekmede açılması, düzenleme, sayfalama, boş ve hata durumları |
| `simulator.spec.ts` | Değer değişince sonucun ve karşılaştırmanın güncellenmesi, kayıtsız kip, tek istek (gecikme), geri alma, geçersiz değer, kayıtlı başvurudan açılış, hata |
| `iyilestirmeler.spec.ts` | Binlik ayırıcı, form değerlerinin korunması, yazdırma görünümü, terim açıklamaları, 404 sayfası |

- Senaryolar Compose yığınına (PostgreSQL) karşı çalıştırılır; CI da böyle yapar. Arka uç yerelde bir SQLite
  dosyasıyla da koşut istekleri karşılar, ama senaryolar o kurulumla düzenli olarak sınanmıyor.
- Senaryolar gerçek arka uca başvuru gönderir; her çalıştırma veritabanına yeni tahmin kayıtları ekler.
  Gösterim veritabanına karşı çalıştırmayın.
- Beklenen değerler arka ucun yanıtından okunur (model sürümü, risk grubu, olasılık, ölçütler); sahte modelle
  de gerçek modelle de aynı senaryolar geçerlidir.
- Hata durumları (422, 500, 502, 503) tarayıcıda isteğin yanıtı değiştirilerek üretilir; arka uç durdurulmaz.
- axe yalnızca kendiliğinden saptanabilen sorunları bulur; ekran okuyucuyla elle deneme yerine geçmez.

## Sayfalar

| Sayfa | Yol | Durum |
|---|---|---|
| Ana sayfa | `/` | Hazır |
| Yeni başvuru | `/basvuru` | Hazır |
| Sonuç | `/sonuc/[id]` | Hazır; `id` başvuru numarasıdır |
| Başvuru geçmişi | `/gecmis` | Hazır |
| Senaryo simülatörü | `/simulator` | Hazır; `?basvuru=<no>` ile kayıtlı bir başvurudan başlar |
| Portföy paneli | `/portfoy` | Hazır |
| Model karşılaştırma | `/modeller` | Hazır (doğrulama ölçütleri) |

Sonuç sayfası kayıtlı başvuruyu arka uçtan okur (`GET /applications/{id}`); bağlantı başka sekmede ve
sonradan da açılır. Eşiklerin geçici olup olmadığı kayıtla saklanmadığı için arka uç bunu bilemediğinde
(`thresholds_provisional: null`) sayfa bunu ayrıca belirtir.

Başvuru geçmişi sayfası `GET /applications` uç noktasını 20'şerli sayfalarla okur. Simülatörün kayıtsız
tahminleri (`save=false`) geçmişte görünmez.

Simülatör, bir başvurunun değerlerini kaydırıcı ya da sayı kutusuyla değiştirir ve sonucu başlangıçla
karşılaştırır. İstekler `POST /predict?save=false` ile gider; hiçbir şey kaydedilmez. Son değişiklikten 300 ms
sonra tek istek atılır, yeni değişiklik önceki isteği iptal eder. Kaydırıcı aralıkları gezinmek içindir;
sayı kutusu arka ucun kabul ettiği sınırlara kadar değer alır. Kayıtlı başvurudan açıldığında başvuru tarihi
korunur, bu yüzden başlangıç sonucu kayıtlı sonuçla aynıdır.

Form değerleri sekme oturumunda saklanır (sessionStorage): sayfa yenilendiğinde ya da sonuç sayfasından
"Bilgileri düzenle" ile dönüldüğünde o başvurunun değerleriyle açılır; "Temizle" ve sonuç sayfasındaki "Yeni başvuru" siler.
Sunucuya yalnızca "Başvuruyu değerlendir" ile gönderilir.

Sonuç sayfası "Yazdır / PDF olarak kaydet" düğmesiyle yazdırılabilir; yazdırmada gezinme, düğmeler ve terim
açıklamaları yer almaz, sahte model / geçici eşik uyarısı ve "karar değildir" notu kalır.
