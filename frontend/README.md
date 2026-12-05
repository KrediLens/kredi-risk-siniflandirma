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

## Sayfalar

| Sayfa | Yol | Durum |
|---|---|---|
| Ana sayfa | `/` | Hazır |
| Yeni başvuru | `/basvuru` | Hazır |
| Sonuç | `/sonuc/[id]` | Hazır (aşağıdaki nota bakın) |
| Portföy paneli | `/portfoy` | Hazır |
| Model karşılaştırma | `/modeller` | Hazır (doğrulama ölçütleri) |

Sonuç sayfası `/predict` yanıtını tarayıcı oturumundan (sessionStorage) okur: arka uçta kayıtlı bir
tahmini numarasıyla geri getiren uç nokta henüz yok. Bu yüzden sonuç yalnızca değerlendirmenin yapıldığı
sekmede açılır; uç nokta geldiğinde sayfa ona bağlanacak.
