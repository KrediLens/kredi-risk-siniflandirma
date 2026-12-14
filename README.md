# KrediLens — Kredi Başvurularının Risk Gruplarına Göre Sınıflandırılması

Fırat Üniversitesi Bilgisayar Mühendisliği **Tasarım Dersi** takım projesi (Proje No: 78).

KrediLens, bir kredi başvurusunu **yalnızca başvuru anında bilinen bilgilerle** Düşük / Orta / Yüksek
risk grubuna ayıran, kararının gerekçesini Türkçe açıklayan ve 7 sayfalı bir web uygulamasıyla sunulan
uçtan uca bir makine öğrenmesi sistemidir.

**Araştırma sorusu:** Lending Club verisinde kurulan gradyan artırma modelleri (XGBoost / LightGBM),
kurumun kendi A–G notlarından daha yüksek ayırt etme gücüne (ROC-AUC ≥ 0,70, KS) ulaşıyor mu ve aynı
red oranında ne kadar net parasal etki yaratıyor?

![Başvuru sonucu ekranı](docs/kilavuz/05_sonuc.jpg)

## Sonuçlar (test kümesi, 2015)

Dondurulmuş ana model (LightGBM, 33 girdi, Platt kalibrasyonu; `lgbm_bureau20_platt`), seçimlerde hiç
kullanılmamış 283.026 kredilik 2015 kümesinde 10 Aralık 2026'da bir kez ölçüldü.

| Hipotez | Sonuç | Karar |
|---|---|---|
| H3 — ROC-AUC en az 0,70 | 0,6842 [0,6816; 0,6869] | Sağlanmadı |
| H4 — Aynı red oranında (%7,4) kurum notundan daha iyi | ROC-AUC +0,0167 [+0,0144; +0,0192]; net kâr +2,33 $ / 1.000 $ [+1,94; +2,68] | Desteklendi |
| H5 — Yüksek grubun batık oranı Düşük grubunkinin en az 3 katı | 4,38 kat [4,26; 4,51] | Sağlandı |
| H6 — Her başvuruda 3 Türkçe gerekçe | 1.000 / 1.000 başvuruda | Sağlandı |
| H7 — Tek kullanıcıda yanıt süresi (p95) | 88,8 ms | Sağlandı |
| H8 — Tümünü kabule göre net kâr | +2,74 $ / 1.000 $ | Pozitif |

Kalibrasyon hatası (ECE) 0,0139. Köşeli ayraçlar %95 güven aralığıdır.

- Ayrıntılar ve tartışma: [`docs/final_rapor_sonuclar.md`](docs/final_rapor_sonuclar.md) (sayılar
  `reports/test/` çıktısından betikle doldurulur), model kartı: [`docs/model_karti.md`](docs/model_karti.md)
- H6 ve H7 arka ucun kendi ölçümleridir (test kümesi gerekmez):
  [`docs/final_rapor_5_10_h6_h7.md`](docs/final_rapor_5_10_h6_h7.md), `reports/h6/`, `reports/load_test/`

---

## Ekip

| Üye | Rol |
|---|---|
| Dila ALPAY | Arka uç (FastAPI, PostgreSQL, model servisi), modelleme desteği |
| Tunahan ÖZDİL | Veri ve model (veri hazırlama, modelleme, değerlendirme) |
| Furkan COŞKUN | Ön yüz (Next.js), arka uç servisleri, Docker Compose bütünleştirmesi |

Takım kaptanlığı haftalık dönüşümlüdür.

## Veri

- Kaynak: [All Lending Club loan data (Kaggle)](https://www.kaggle.com/datasets/wordsforthewise/lending-club) — `accepted_2007_to_2018Q4.csv.gz`
- Kapsam: **36 ay vadeli**, **2007–2015** arasında verilmiş, sonucu kesinleşmiş (**Fully Paid / Charged Off**) krediler
- Hedef: `loan_status` → Fully Paid = 0, Charged Off = 1
- Zamana göre bölme: **eğitim 2007–2013**, **doğrulama 2014**, **test 2015** (test kümesi model dondurulana
  kadar kilitli tutuldu ve 10 Aralık 2026'da tek seferde açıldı; açılış planı: [`docs/test_acilis_plani.md`](docs/test_acilis_plani.md))

> Ham veri ve Parquet çıktıları GitHub boyut sınırını aştığı için **depoya eklenmez**; ekibin Drive
> klasöründe tutulur. `data/raw/` altına elle indirilir.

### Sızıntı kuralı

Modele yalnızca **beyaz listedeki** sütunlar girer (`src/data/leakage.py`). Şu sütunlar hiçbir koşulda
modele verilmez:

- **Kurumun risk değerlendirmesi:** `grade`, `sub_grade`, `int_rate`, `installment`
  (`grade` yalnızca H4 karşılaştırması için `data/benchmark/` altında ayrı tutulur)
- **Kredi sonrası oluşan sütunlar:** ödeme, tahsilat, son FICO, hardship / settlement alanları vb.

Ayrıntılı liste ve gerekçeler: [`docs/sizinti_listesi.md`](docs/sizinti_listesi.md)

## Depo yapısı

```
kredi-risk-siniflandirma/
├── data/
│   ├── raw/            # Kaggle ham dosyası (git'e girmez)
│   ├── processed/      # train_2007_2013.parquet, valid_2014.parquet (git'e girmez)
│   ├── locked/         # test_2015.parquet — dönem sonuna kadar açılmaz (git'e girmez)
│   └── benchmark/      # id + grade, yalnızca H4 karşılaştırması (git'e girmez)
├── docs/               # sızıntı listesi, model kartı, final raporu bölümleri, kullanım kılavuzu
│   └── kilavuz/        # kılavuzun ekran görüntüleri
├── models/artifacts/   # dondurulmuş model + model_card.json (git'e girmez, elle konur)
├── notebooks/          # keşifsel analiz defterleri
├── src/
│   ├── data/           # süzme, sızıntı kontrolü, zamana göre bölme
│   ├── models/         # ön işleme hattı, LR / XGBoost / LightGBM, kalibrasyon
│   └── evaluation/     # ROC-AUC, KS, Brier, net kâr eğrisi, bootstrap
├── backend/            # FastAPI + PostgreSQL
├── frontend/           # Next.js + Tailwind + Recharts (7 sayfa)
├── scripts/            # başlatma, yedek, H6 / H7 ölçüm betikleri
├── tests/
├── reports/            # ölçütler, test sonuçları (test/), H6 (h6/) ve H7 (load_test/) çıktıları
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Kurulum

```bash
git clone https://github.com/KrediLens/kredi-risk-siniflandirma.git
cd kredi-risk-siniflandirma
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Web uygulaması

Yedi sayfa: ana sayfa, yeni başvuru, başvuru sonucu (risk grubu, olasılık, gerekçe şelalesi, model güvenilirliği),
başvuru geçmişi, senaryo simülatörü, portföy paneli ve model karşılaştırma. Her sayfanın ekran görüntüsü, kullanımı
ve sık yapılan hatalar: **[`docs/kullanim_kilavuzu.md`](docs/kullanim_kilavuzu.md)**.

| Sonucun gerekçesi | Senaryo simülatörü |
|---|---|
| ![Gerekçe şelalesi](docs/kilavuz/06_sonuc_gerekce.jpg) | ![Simülatör](docs/kilavuz/09_simulator_degisiklik.jpg) |

## Docker ile çalıştırma (web uygulaması)

Üç servis tek komutla ayağa kalkar: PostgreSQL (`db`), FastAPI (`api`) ve Next.js (`web`).

**Başlamadan önce:** kurulum Docker'a 4 GB bellek ayrılmış bir makinede denendi; daha azıyla denenmedi.
İlk derleme, Python paketleri indirildiği için birkaç dakika sürer.

```bash
scripts/baslat.sh               # derler, arka planda başlatır, hazır olunca adresleri yazar
scripts/baslat.sh --tohum       # ayrıca gösterim için yapay başvuruları ekler
docker compose down             # durdurur (veriler kalır)
```

Betik `.env` yoksa `.env.example`'dan oluşturur (portları ya da parolayı değiştirmek için düzenleyin) ve
`docker compose up --build -d --wait` çalıştırır. Aynı işi elle yapmak için:

```bash
cp .env.example .env
docker compose up --build       # arka planda: docker compose up --build -d --wait
```

> **Derleme "additional privileges requested: pass --allow=fs.read=..." diyerek duruyorsa:** depo yolunda
> Türkçe karakter (ü, ğ, ö, ş, ç, İ) vardır ve kabuk klasöre bu harflerin ayrışık yazımıyla girmiştir (macOS).
> `scripts/baslat.sh` bunu kendisi düzeltir; `docker compose` komutunu elle çalıştıracaksanız önce klasöre
> bileşik yazımla yeniden girin:
> `cd "$(pwd | iconv -f UTF-8-MAC -t UTF-8)"`

> **Windows'ta OneDrive'a koymayın:** Depo OneDrive ile eşitlenen bir klasördeyse (ör. Masaüstü ya da Belgeler)
> OneDrive dosyaları bulutta tutabilir ve Docker derlemesi `invalid file request` hatasıyla durur. Depoyu eşitlenmeyen
> bir klasöre kopyalayın (ör. `C:\Projeler\kredi-risk-siniflandirma`). Betiği Git Bash ile çalıştırın.

| Adres | İçerik |
|---|---|
| http://localhost:3000 | Web uygulaması |
| http://localhost:8000/docs | API belgeleri |

- **Başlatma sırası:** `api`, veritabanı sağlık denetiminden geçince; `web`, API'nin `/health` yanıtı
  veritabanını "ok" gösterince başlar.
- **Model dosyası:** eğitilmiş model git'e girmez. `lgbm_bureau20_platt.joblib` ve `model_card.json` dosyalarını
  `models/artifacts/` altına koyun; klasör `api` konteynerine salt okunur bağlanır. Dosya yoksa API **sahte modelle**
  (`mock-0`) açılır ve arayüz bunu uyarı olarak gösterir. Gösterimde yanlışlıkla sahte modelle çalışmamak için
  `.env` içinde `ALLOW_MOCK_MODEL=0` yapın: model dosyası yoksa API hiç açılmaz. Karttaki eşikler yalnızca kartın
  `model_sha256` değeri model dosyasıyla eşleşirse kullanılır.
- **API işçi sayısı:** API varsayılan olarak tek süreçle çalışır; istekler sırayla işlenir. Eş zamanlı kullanıcı
  çoksa `.env` içinde `API_WORKERS` artırılabilir (ör. `4`). Her işçi modeli ayrı yükler, bellek kullanımı
  işçi sayısıyla artar. Veritabanı şeması işçiler başlamadan önce tek süreçte hazırlanır.
- **Adresler:** tarayıcı yalnızca web servisiyle konuşur; web servisi API'ye Compose ağı içinden
  `http://api:8000` adresiyle ulaşır (`API_INTERNAL_URL`). Bu yüzden API'de CORS ayarı gerekmez.
- **Veri:** başvurular `pgdata` adlı birimde tutulur ve `docker compose down` sonrasında kalır.
  Sıfırlamak için: `docker compose down -v`.
- **Konteynerde arka uç sınamaları:** `docker compose exec -e ALLOW_MOCK_MODEL=1 api python -m pytest backend/tests -q -p no:cacheprovider`
  (sınamaların bir kısmı sahte modelle çalışır; `.env` içinde `ALLOW_MOCK_MODEL=0` iken bu değişken verilmezse başarısız olurlar)
- **Aynı bilgisayarda ikinci bir kopya:** Compose proje adı sabittir (`kredilens`); deponun ikinci bir kopyası aynı
  konteynerleri ve aynı veritabanı birimini kullanır. Ayrı tutmak için: `COMPOSE_PROJECT_NAME=<ad> scripts/baslat.sh`

Ön yüzü Docker olmadan geliştirmek için: [`frontend/README.md`](frontend/README.md).

Gösterimde geçmiş ve portföy panelinin dolu açılması için yapay başvurular eklenebilir (ayrıntı:
`backend/README.md`); sunum akışı ve canlı gösterim adımları:
[`docs/sunum_akisi.md`](docs/sunum_akisi.md)):

```bash
docker compose exec api python -m backend.db.seed_demo
```

### Veritabanı yedeği

```bash
scripts/backup_db.sh                                   # backups/kredilens_<UTC zamanı>.dump
scripts/restore_db.sh backups/kredilens_<zaman>.dump   # onay sorar; --yes ile sormaz
```

- Yedek, Compose yığınındaki PostgreSQL'den `pg_dump` (custom biçim) ile alınır; uygulama çalışırken alınabilir.
- **Geri yükleme mevcut başvuru ve tahminleri siler**, yerine yedektekileri koyar. Tek işlemdir: yedek bozuksa
  ya da yükleme yarıda kalırsa veritabanı değişmez. Yükleme sırasında API durdurulur, sonra yeniden başlatılır.
- Boş bir veritabanına da yüklenir (ör. `docker compose down -v` sonrası).
- Yedek dosyaları başvuru kayıtlarını içerir; `backups/` klasörü git'e girmez.

## Veri hazırlama (İP 2)

```bash
# 1) Kaggle dosyasını data/raw/ altına koyun
# 2) Süzme + sızıntı ayıklama + zamana göre bölme
python -m src.data.prepare_data --raw data/raw/accepted_2007_to_2018Q4.csv.gz --out data

# 3) Sızıntı testleri
pytest tests/ -q
```

Betik aynı girdiyle her çalıştırmada aynı çıktıyı üretir ve kayıt sayılarını `data/prep_summary.json`
dosyasına yazar.

## Sürekli bütünleştirme (CI)

`.github/workflows/ci.yml`, `frontend/`, `backend/`, `src/`, `tests/`, bağımlılık ya da Compose dosyaları değişen her PR'da ve
`main`'e her gönderimde çalışır:

| İş | Ne yapar |
|---|---|
| Ön yüz | `npm ci`, lint, tür denetimi, üretim derlemesi |
| Python | `pytest backend/tests` ve `pytest tests` (Python 3.12; veri ve model dosyası gerektirmez) |
| Uçtan uca | Compose yığınını (PostgreSQL + API + web) başlatır, Playwright senaryolarını üç tarayıcı ayarında koşturur |

- Model dosyası depoda olmadığı için CI'da API **sahte modelle** açılır; senaryolar beklenen değerleri arka ucun
  yanıtından okuduğu için bu durumda da geçerlidir.
- Hata olursa servis günlükleri iş çıktısına yazılır, Playwright raporu 7 gün saklanan bir eklenti olarak yüklenir.
- Depo özel olduğu için koşular Actions dakika kotasından düşer.

## Tek komutla eğitim ve sınama

`run_pipeline.sh`, depodaki eğitim betiklerini sırayla çalıştırır ve ardından sınamaları koşturur:
veri hazırlama (gerekirse) → lojistik regresyon → XGBoost / LightGBM → Optuna araması ve ayarlı eğitim →
ek büro değişkenleri → kalibrasyon → `tests/` ve `backend/tests/`.

```bash
./run_pipeline.sh plan     # hiçbir şey çalıştırmadan adımları ve eksik ön koşulları yazar
./run_pipeline.sh          # hepsi
./run_pipeline.sh train    # yalnızca eğitim adımları
./run_pipeline.sh test     # yalnızca sınamalar (veri gerekmez)
```

| Değişken | Varsayılan | Anlamı |
|---|---|---|
| `PYTHON` | `.venv/bin/python`, yoksa `python3` | Kullanılacak yorumlayıcı (3.10 ya da üstü) |
| `RAW` | `data/raw/accepted_2007_to_2018Q4.csv` | Ham Kaggle dosyası |
| `TUNE` | `1` | `0`: Optuna araması ve ayarlı eğitim atlanır |
| `TRIALS` | `10` | Model başına Optuna deneme sayısı |
| `EXT_FEATURES` | `1` | `0`: ek büro değişkenleri atlanır, 13 değişkenli model kalibre edilir |
| `N_BOOT` | `1000` | Güven aralıkları için yeniden örnekleme sayısı |
| `N_JOBS` | `4` | Çekirdek sayısı |

Örnek: `TRIALS=5 EXT_FEATURES=0 ./run_pipeline.sh train`

- Betik ilk hatada durur. Her adımın çıktısı ve süre özeti `logs/pipeline_<zaman>/` altına yazılır (git'e girmez).
- `data/processed/` hazırsa veri hazırlama, `data/interim/` hazırsa aday değişken çıkarma adımı atlanır;
  ham dosya yalnızca bu iki adım için gerekir.
- **Eğitim adımları `reports/` altındaki izlenen dosyaları yeniden üretir.** Çalıştırmadan sonra
  `git status reports/` ile neyin değiştiğine bakın; istemediğiniz değişikliği commit'lemeyin.
- **Eski işlenmiş veri:** `data/processed/` altındaki dosyalar büro sütunları eklenmeden önce hazırlanmışsa
  betik başlamadan durur ve eksik sütunları yazar. Eski dosyaları kaldırıp ham veriyle yeniden çalıştırın
  (betik veri silmez) ya da `EXT_FEATURES=0` ile 13 değişkenli akışı kullanın.
- Kilitli test kümesini (`data/locked/`) okuyan hiçbir adım yoktur.

## Değerlendirme ölçütleri

ROC-AUC, KS istatistiği, Yüksek risk sınıfının duyarlılığı, Brier puanı, model ile kurum notu
arasındaki farkın %95 bootstrap güven aralığı (1.000 yeniden örnekleme), SHAP ile gerekçe.

## Teknoloji

| Katman | Araçlar |
|---|---|
| Veri ve model | Python, pandas, pyarrow, scikit-learn, XGBoost, LightGBM, Optuna, SHAP |
| Arka uç | FastAPI, PostgreSQL |
| Ön yüz | Next.js, Tailwind, Recharts |
| Çalıştırma | Docker Compose, GitHub |

## Çalışma kuralları

- `main` dalına doğrudan push yok; her iş bir dalda (`feature/ip2-veri-hazirlama` gibi) yapılır ve PR ile birleşir.
- Test kümesini (`data/locked/`) okuyan kod dönem sonuna kadar `main`'e giremez.
- Ön işleme parametreleri (doldurma, kırpma, seyrek kategori eşikleri) **yalnızca eğitim kümesinden** öğrenilir.
- Veri dosyası, model ağırlığı ve `.env` commit'lenmez.
