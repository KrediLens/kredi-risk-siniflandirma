# KrediLens arka uç (FastAPI)

Sorumlu: Dila ALPAY

## Durum

Bu bir **iskelet**. Çalışan kısımlar:

| Uç nokta | Ne yapar |
|---|---|
| `GET /health` | Servis, veritabanı ve model durumu |
| `GET /stats/summary` | Portföy özeti: risk grubu sayıları/payları, ortalama olasılıklar, günlük sayılar, model sürümü dağılımı. Süzgeçler: `start`, `end` (gün, UTC, dahil), `model_version`, `include_mock` |
| `GET /models/metrics` | Tunahan'ın ölçüt dosyasındaki (`METRICS_PATH`, varsayılan `reports/bureau_metrics.json`; `gbm_metrics.json` ve `tuned_metrics.json` da okunur) model ölçütleri; doğrulama B ROC-AUC'ye göre sıralı. Dosya yoksa **503** |
| `GET /models/test-results` | Test kümesi 2015 sonuçları (Tunahan'ın `final_test.py` çıktısı; `TEST_RESULTS_PATH`, varsayılan `reports/test/test_results.json` ve aynı klasördeki `t04`, `t06`, `t07` tabloları): H2 kolları, H3, H4 (eşli örneklem + DeLong), H5, H8, kalibrasyon, risk grupları, çeyrekler. Dosya yoksa ya da test kipinde değilse **503** |
| `POST /predict` | Başvuruyu alır; temerrüt olasılığını, risk grubunu ve Türkçe gerekçeyi döndürür; `applications` ve `predictions` tablolarına kaydeder |
| `POST /predict?save=false` | Aynı hesabı yapar ama **veritabanına yazmaz** (simülatör için). Yanıtta `saved: false`, `prediction_id` ve `application_id` boş gelir; başvuru geçmişine ve portföy özetine girmez |
| `GET /applications` | Kayıtlı başvurular, en yeniden eskiye; her biri son tahminiyle. Sayfalama: `limit` (1–200, varsayılan 50), `offset`. Yanıtta toplam kayıt sayısı (`total`) bulunur |
| `GET /applications/{id}` | Tek başvurunun girdileri ve son tahmini (olasılık, risk grubu, eşikler, gerekçe). Yoksa **404** |

Her yanıtta `X-Request-ID` başlığı bulunur. İstek gönderirken bu başlık verilirse aynısı kullanılır. Hatalar istek numarasıyla günlüğe yazılır.
`X-Process-Time-Ms` başlığı isteğin sunucuda geçen süresini milisaniye olarak verir (ağ payı hariç).

### Hata yanıtları

Bütün hata yanıtları (422, 404, 405, 503, 500) aynı gövdeyle döner (`backend/app/errors.py`):

```json
{"detail": "Başvuru bulunamadı", "request_id": "3f2c…"}
{"detail": [{"loc": ["body", "fico_range_low"], "msg": "Input should be less than or equal to 850", "type": "less_than_equal"}], "request_id": "3f2c…"}
```

- `detail`: metin ya da (422'de) alan hataları listesi. `loc` alanın yerini (`body`, `query`, `path`) ve adını verir.
  Gönderilen değer (`input`) yanıtta geri yansıtılmaz.
- `request_id`: `X-Request-ID` başlığıyla aynıdır. Günlükte aramak için: `docker compose logs api | grep <request_id>`.
- `earliest_cr_line` başvuru tarihinden sonraysa hata da alan hatası olarak döner (`loc: ["body", "earliest_cr_line"]`),
  böylece ön yüz iletiyi ilgili alanın altında gösterir.
- Beklenmeyen hatalarda (500) iç ayrıntı yanıta yazılmaz, yalnızca `"Sunucu hatası"`; yığın izi günlüğe yazılır.
- Günlük: 4xx WARNING, 5xx ERROR düzeyinde, `request_id=… path=… status=…` biçiminde.

### Henüz gerçek olmayanlar

- **Model:** varsayılan `models/artifacts/lgbm_bureau20_platt.joblib` (dondurulmuş ana model, etiket `model-v1-frozen`); git'e girmez, Tunahan'dan alınır. Dosya yoksa **sahte (mock) model** çalışır ve yanıtta `is_mock_model: true` görünür. Sahte modelin sayıları anlamsızdır.
- **Eşikler:** `model_card.json` içinde `{"thresholds": {"low": ..., "high": ...}}` varsa eşikler oradan okunur; yoksa geçici eşikler kullanılır ve yanıtta `thresholds_provisional: true` görünür. Karttaki eşikler kalibre edilmiş belirli bir model için seçildiğinden, gerçek model yüklendiğinde dosyanın SHA-256'sı kartın `model_sha256` alanıyla karşılaştırılır. **Eşleşmezse** (ör. `MODEL_PATH` başka bir modeli gösteriyorsa) karttaki eşikler kullanılmaz, geçici eşiklere düşülür ve günlüğe hata yazılır.
- **Girdi sınırları:** yalnızca anlamsız değerler (negatif gelir, 300–850 dışındaki FICO vb.) **422** ile reddedilir. Veriden öğrenilen aralıklar isteği reddetmez, uyarı olarak döner (aşağıda "Girdi uyarıları").
- `/models/metrics` sayıları kendisi hesaplamaz; dosyadakini değiştirmeden sunar. Dosya güncellenince yeniden başlatmaya gerek kalmadan yeni hali okunur. Dosya test sonucu içeriyorsa (`test_set_opened: true` ya da `mode: "test"`) sunulmaz (503); test sonuçları `/models/test-results`'tan gelir.
- `/models/test-results` da sayıları değiştirmeden sunar; yalnızca alan adlarını düzenler (aralıklar her yerde `ci_low` / `ci_high`). Kuru çalıştırma (doğrulama provası) çıktısı test sonucu gibi gösterilmez: dosyada `mode: "test"` ve `test_set_opened: true` yoksa 503. Tablolardan biri yoksa ilgili alan `null` döner. `model_matches_active`, değerlendirilen modelin API'de yüklü model olup olmadığını gösterir (sahte modelde `false`).
- `/stats/summary` içindeki risk grupları, tahmin anındaki eşiklerle kaydedilir. Eşikler değişince (geçici eşiklerden kalibre eşiklere geçince) eski kayıtlar `model_version` ya da tarih süzgeciyle ayrılabilir.

### Başvuru geçmişi notları

- `/predict` yanıtında `application_id` ve `saved` alanları vardır; `prediction_id` kayıtsız kipte boştur.
- **`thresholds_provisional` kayıtla birlikte saklanmaz.** `GET /applications/{id}` bu alanı, kayıt şu an yüklü
  modelle ve aynı eşiklerle üretilmişse yüklü modelden alır; aksi hâlde `null` (bilinmiyor) döner. Kesin bilgi
  için `predictions` tablosuna bir sütun gerekir; tablo yapısı bu yüzden değiştirilmedi, karar bekliyor.
- Kayıtlı gerekçe güncel biçime uymuyorsa (eski kayıt) `explanation: null` döner; yanıt bozulmaz.
- Tarihler her zaman saat dilimiyle (UTC) döner.

### Kredi raporu (büro) alanları

T5.2 ile seçilen 20 kredi raporu alanı (`reports/features/feature_decision.json`) `/predict` girdisine eklendi.
Adlar ve sıra `src/data/leakage.py` içindeki `BUREAU_FEATURE_COLS` ile aynıdır (`backend/app/schemas.py`,
`BureauFields`).

- **Hepsi isteğe bağlıdır.** Gönderilmeyen ya da `null` gönderilen alan modele eksik değer olarak gider;
  doldurma (eğitim medyanı) ve eksiklik göstergesi ön işleme hattında yapılır. Bu alanları hiç göndermeyen
  istemciler değişmeden çalışır.
- `mths_since_last_delinq` boşsa veri kümesindeki anlamıyla "kayıtlı gecikme yok" demektir; gerekçede de böyle
  görünür. Diğer boş alanlar gerekçede "bilinmiyor" olarak görünür.
- Sınırlar yalnızca anlamsız değerleri eler (negatif tutar, negatif ay, %100'ü aşan kart payı). Seçilmeyen büro
  adayları (ör. `pub_rec`) ve sızıntı sütunları gönderilirse istek **422** ile reddedilir.
- **Modele her zaman 33 ham sütun verilir.** Hangilerinin kullanılacağı model dosyasında yazılıdır: 13 sütunlu
  eski modeller (`lgbm_unweighted*`) büro alanlarını yok sayar, `lgbm_bureau20*` hepsini kullanır.
- **Veritabanı:** `applications` tablosuna 20 boş bırakılabilir sütun eklendi. Daha önce oluşturulmuş bir
  veritabanında (ör. Compose'un kalıcı PostgreSQL birimi) eksik sütunlar API açılırken `ALTER TABLE ... ADD
  COLUMN` ile eklenir (`backend/app/db.py`, `add_missing_columns`); var olan kayıtlara dokunulmaz, eski
  başvurularda bu alanlar boş döner. Yalnızca boş bırakılabilir sütun eklenir; başka tür şema değişikliği
  için göç aracı (Alembic) gerekir.
- `GET /applications/{id}` yanıtındaki `application` nesnesi bu 20 alanı da içerir.
- Sınamalar: `backend/tests/test_bureau_fields.py`. Gerçek model dosyası depoda olmadığı için 33 sütunlu hat
  sentetik veriyle kurulur; gerçek `lgbm_bureau20_platt.joblib` ve PostgreSQL üzerinde sütun ekleme ayrıca
  denenmelidir.

### Girdi uyarıları

Kaynak: Tunahan'ın T7.4 tablosu `reports/input_ranges.json` (`INPUT_RANGES_PATH` ile değiştirilebilir; `reports/`
API imajına girdiği için Docker'da ek ayar gerekmez). Arka uç tablodaki sayıları değiştirmez
(`backend/app/input_warnings.py`).

- **Kural (tablonun kendi tanımı):** değer `warn_below`'dan küçük ya da `warn_above`'dan büyükse uyarı. Uyarı
  aralığı eğitim kümesinin %0,1–%99,9 dilimleridir. **İstek reddedilmez**, tahmin ve gerekçe normal üretilir.
- **Boş alan uyarı değildir.** Kategorik alanlarda eğitimde görülmemiş ya da modelde seyrek sayılan seviye uyarıdır
  (`home_ownership` OTHER, `purpose` renewable_energy).
- **Türetilmiş alanlar** girdiden hesaplanıp denetlenir: `credit_age_months` (`earliest_cr_line` ile başvuru tarihi
  arasındaki ay; modeldeki hesapla aynı), `fico_mean`, `loan_to_income`.
- **Yanıt:** `POST /predict` (kayıtlı ve kayıtsız kip) ve `GET /applications/{id}` içinde `input_warnings` listesi
  ve `input_warnings_checked`. Uyarılar kayıtla saklanmaz; geçmiş ekranında kayıtlı girdiler şu anki tabloyla
  yeniden denetlenir. Tablo yoksa ya da bozuksa API çalışmaya devam eder, `input_warnings_checked: false` döner.

  ```json
  "input_warnings": [{"field": "dti", "label": "Borç/gelir oranı", "group": "base", "kind": "above",
    "value": 40.0, "unit": "%", "warn_below": 0.0, "warn_above": 34.8,
    "message": "Borç/gelir oranı (%40) eğitim verisindeki olağan aralığın üstünde (%0 – %34,8). Tahmin üretildi; bu değer için daha az güvenilir olabilir."}],
  "input_warnings_checked": true
  ```
- **Katı sınırların gözden geçirilmesi:** 33 alanın hepsinde 422 sınırları eğitimde görülen en küçük ve en büyük
  değeri kapsıyor, uyarı aralığı da katı sınırların içinde kalıyor; sınırlarda değişiklik gerekmedi. Eğitimde
  görülen her kategorik seviye API'de kabul ediliyor. Bu koşullar sınanıyor: `backend/tests/test_input_warnings.py`.
- Doğrulama kümesinde (2014) kayıtların %5,3'ü en az bir uyarı alıyor; ana kaynak `dti` (2014'te 35'in üstüne izin
  verilmiş). Kaynak: `reports/input_ranges.json` (`any_warning_share.api_33`).

## Gerekçe (SHAP)

`/predict` yanıtındaki `explanation` alanı şu biçimdedir (`backend/app/explain.py`):

```json
{
  "method": "tree_shap",
  "unit": "log_odds",
  "base_value": -2.17,
  "factors": [
    {"feature": "fico", "label": "FICO puanı", "value": "690–694",
     "contribution": 1.25, "direction": "increases_risk"}
  ],
  "summary": ["FICO puanı (690–694) riski artırıyor.", "..."]
}
```

- **Yöntem:** LightGBM ve XGBoost için modelin kendi TreeSHAP hesabı kullanılır (`pred_contrib`); bu, `shap.TreeExplainer` ile aynı sonucu verir ve ayrı bir paket gerektirmez. Lojistik regresyonda katkı, katsayı × değer olarak hesaplanır.
- **Birim:** log-odds. `base_value` ile tüm katkıların toplamı, modelin ham log-odds çıktısına eşittir.
- **Gruplama:** ön işlemenin ürettiği sütunlar (one-hot, türetilmiş sütunlar, eksiklik göstergeleri; ana modelde 68 sütun) anlaşılır değişken gruplarına toplanır: 13 temel grup, büro alanlı modelde ayrıca her kredi raporu alanı kendi grubu (toplam 33 grup); eksiklik göstergesi sütunları (`missingindicator_<alan>`) aynı alanın grubuna eklenir.
- **`factors`:** tüm gruplar, etkisi büyükten küçüğe sıralı. **`summary`:** en etkili **3** gerekçenin Türkçe cümleleri (H6 ölçütü: her başvuruda 3 Türkçe gerekçe). Özete yalnızca değeri başvuruda bilinen gruplar girer; boş bırakılan alanlar ("bilinmiyor") özette yer almaz ama `factors` listesinde katkılarıyla görünür. "Kayıtlı gecikme yok" bilinen bir değerdir, özete girebilir. Sıfır katkılı grup gerekçe sayılmaz.
- **Kalibrasyon:** model dosyasına kalibratör eklenirse gerekçe, içteki ağaç modelinden hesaplanır. Kalibrasyon tekdüze olduğu için katkının yönü değişmez. Ana modelin Platt kalibratörü ağacın ham log-oranını alır; kalibre log-oran bunun doğrusal dönüşümüdür (0,953·f − 0,056), yani katkılar 0,953 ile çarpılarak kalibre log-oran ölçeğine çevrilebilir.
- Sahte modelde `method: "mock_linear"` görünür. Model desteklenmiyorsa ya da gerekçe üretilemezse `explanation: null` döner, tahmin yine de yapılır.
- Gerekçe `predictions.explanation` sütununa da kaydedilir.

## Çalıştırma (depo kökünden)

```bash
pip install -r backend/requirements.txt
cp backend/.env.example .env        # değerleri düzenleyin ve ortam değişkeni olarak yükleyin
uvicorn backend.app.main:app --reload
```

Belgeler: http://localhost:8000/docs

Bir PostgreSQL örneği gerekir (`DATABASE_URL`). Tablolar ilk açılışta otomatik oluşturulur.

## Gösterim için tohum verisi

```bash
python -m backend.db.seed_demo                      # 60 yapay başvuru, son 14 güne yayılmış
python -m backend.db.seed_demo --count 120 --days 30
python -m backend.db.seed_demo --replace            # önceki tohum kayıtlarını silip yeniden ekle
python -m backend.db.seed_demo --clear              # yalnızca tohum kayıtlarını sil
docker compose exec api python -m backend.db.seed_demo   # Compose yığınında
```

- Başvurular betikte üretilir; gerçek kredi verisinden alınmaz, değer aralıkları gösterim için seçilmiştir.
- Tahminler elle yazılmaz; her başvuru `/predict` ile aynı model servisinden geçer. Sahte model yüklüyse kayıtlar
  `is_mock_model=true` olur ve portföy panelinde yalnızca "sahte model tahminlerini dahil et" ile görünür.
- Tohum kayıtlarının `request_id` değeri `tohum-` ile başlar; `--replace` ve `--clear` yalnızca bunları siler.
- Betik yeniden çalıştırılırsa kayıt eklemez (çift kayıt olmaz).
- Tahminler betiğin çalıştığı andaki modelle üretilir; model değişince `--replace` ile yenileyin.

## Yük testi (H7)

H7 ölçütü: tahmin 1 saniyenin altında döner. Ölçüm gerçek modelle, PostgreSQL'li Docker ortamında yapılır.
Ayrı bir Compose projesi kullanıldığı için demo veritabanı kirlenmez:

```bash
API_PORT=8001 WEB_PORT=3001 ALLOW_MOCK_MODEL=0 docker compose -p kredilens-yuk up -d --build --wait db api
PYTHONPATH=. python scripts/load_test.py --base-url http://127.0.0.1:8001
docker compose -p kredilens-yuk down -v
```

Başvurular `seed_demo.generate` ile üretilir. Betik sahte modelle ölçüm yapmaz. Sonuçlar
`reports/load_test/h7_results.json` ve `h7_summary.md` dosyalarına yazılır. Karar tek kullanıcının kayıtlı
tahminlerinin uçtan uca p95 süresine göre verilir. Eş zamanlı düzeyler kapasiteyi gösterir.

## Sınamalar

```bash
pytest backend/tests
```

Sınamalar bellek içi SQLite ve sahte modelle çalışır; PostgreSQL ya da model dosyası gerekmez.

## Örnek istek

```json
POST /predict
{
  "loan_amnt": 10000, "annual_inc": 60000, "dti": 15.5, "emp_length": 5,
  "home_ownership": "RENT", "purpose": "debt_consolidation",
  "fico_range_low": 690, "fico_range_high": 694, "open_acc": 10, "delinq_2yrs": 0,
  "revol_util": 55.0, "inq_last_6mths": 1, "earliest_cr_line": "2005-03-01",
  "application_date": "2014-06-01"
}
```

`grade`, `int_rate`, `installment` ve kredi sonrası alanlar (sızıntı) gönderilirse istek **422** ile reddedilir.
