# KrediLens — Kredi Başvurularının Risk Gruplarına Göre Sınıflandırılması

Fırat Üniversitesi Bilgisayar Mühendisliği **Tasarım Dersi** takım projesi (Proje No: 78).

KrediLens, bir kredi başvurusunu **yalnızca başvuru anında bilinen bilgilerle** Düşük / Orta / Yüksek
risk grubuna ayıran, kararının gerekçesini Türkçe açıklayan ve 7 sayfalı bir web uygulamasıyla sunulan
uçtan uca bir makine öğrenmesi sistemidir.

**Araştırma sorusu:** Lending Club verisinde kurulan gradyan artırma modelleri (XGBoost / LightGBM),
kurumun kendi A–G notlarından daha yüksek ayırt etme gücüne (ROC-AUC ≥ 0,70, KS) ulaşıyor mu ve aynı
red oranında ne kadar net parasal etki yaratıyor?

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
- Zamana göre bölme: **eğitim 2007–2013**, **doğrulama 2014**, **test 2015** (test kümesi kilitli; dönem sonunda bir kez açılır)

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
├── docs/               # sızıntı listesi, değişken sözlüğü, model kartı
├── notebooks/          # keşifsel analiz defterleri
├── src/
│   ├── data/           # süzme, sızıntı kontrolü, zamana göre bölme
│   ├── models/         # ön işleme hattı, LR / XGBoost / LightGBM, kalibrasyon
│   └── evaluation/     # ROC-AUC, KS, Brier, net kâr eğrisi, bootstrap
├── backend/            # FastAPI + PostgreSQL
├── frontend/           # Next.js + Tailwind + Recharts (7 sayfa)
├── tests/
├── reports/figures/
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

## Docker ile çalıştırma (web uygulaması)

Üç servis tek komutla ayağa kalkar: PostgreSQL (`db`), FastAPI (`api`) ve Next.js (`web`).

**Başlamadan önce:** kurulum Docker'a 4 GB bellek ayrılmış bir makinede denendi; daha azıyla denenmedi.
İlk derleme, Python paketleri indirildiği için birkaç dakika sürer.

```bash
cp .env.example .env            # portları ya da parolayı değiştirmek isterseniz düzenleyin
docker compose up --build       # arka planda çalıştırmak için: docker compose up --build -d --wait
```

| Adres | İçerik |
|---|---|
| http://localhost:3000 | Web uygulaması |
| http://localhost:8000/docs | API belgeleri |

- **Başlatma sırası:** `api`, veritabanı sağlık denetiminden geçince; `web`, API'nin `/health` yanıtı
  veritabanını "ok" gösterince başlar.
- **Model dosyası:** eğitilmiş model git'e girmez. Dosyayı `models/artifacts/` altına koyun; klasör `api`
  konteynerine salt okunur bağlanır. Dosya yoksa API **sahte modelle** açılır ve arayüz bunu uyarı olarak gösterir.
- **Adresler:** tarayıcı yalnızca web servisiyle konuşur; web servisi API'ye Compose ağı içinden
  `http://api:8000` adresiyle ulaşır (`API_INTERNAL_URL`). Bu yüzden API'de CORS ayarı gerekmez.
- **Veri:** başvurular `pgdata` adlı birimde tutulur ve `docker compose down` sonrasında kalır.
  Sıfırlamak için: `docker compose down -v`.
- **Konteynerde arka uç sınamaları:** `docker compose exec api python -m pytest backend/tests -q -p no:cacheprovider`

Ön yüzü Docker olmadan geliştirmek için: [`frontend/README.md`](frontend/README.md).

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
