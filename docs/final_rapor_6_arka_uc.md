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

*Bu kısım Furkan tarafından yazılacak (7 sayfa, API ile iletişim, girdi uyarılarının ve gerekçenin gösterimi).*

### 6.4 Kurulum ve dağıtım *(Furkan)*

*Bu kısım Furkan tarafından yazılacak (Docker Compose, tek komut betiği, demo verisi, yedekleme, CI).*
