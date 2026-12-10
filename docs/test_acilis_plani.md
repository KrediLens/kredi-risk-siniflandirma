# KrediLens — Test kümesi açılış planı (T6.2)

> Hazırlayan: Tunahan ÖZDİL · Hazırlanma: 7 Aralık 2026 · Açılış öncesi güncelleme: 10 Aralık 2026 (T8.2, Bölüm 2.1)
> Durum: **test kümesi kapalı**
> Bu plan, 2015 test kümesinin (`data/locked/test_2015.parquet`) **tek seferlik** açılışının nasıl yapılacağını
> açılıştan önce sabitler. Açılıştan sonra bu plan değiştirilmez; sapmalar ayrı bir bölümde gerekçesiyle yazılır.

## 1. Neden önceden yazılıyor
Test kümesi yalnızca bir kez açılır. Hangi modelin, hangi eşiklerin, hangi ölçütlerin ve hangi karar kurallarının
kullanılacağı açılıştan **önce** dondurulur. Böylece test sonucu görüldükten sonra seçim yapılması (ve sonucun
iyimser çıkması) engellenir. Raporlardaki hedef sayılar (ör. ROC-AUC 0,70) tutturulmaya çalışılmaz; ne çıkarsa o
raporlanır.

## 2. Dondurulmuş olanlar
Kaynak: `reports/freeze/freeze_manifest.json` (SHA-256'sı model kartında ve `docs/model_karti.md` Bölüm 9'da).

| Öğe | Değer |
|---|---|
| Model | `lgbm_bureau20_platt` (LightGBM, 33 girdi + Platt; kalibratör doğrulama A'da uyduruldu) |
| Model dosyası SHA-256 | `1ee6396a42f9c56f71077a1dac080e9d2f5de9343a3de3beb7ad1a469139eb8c` |
| Eşikler | p < 0,1075 → Düşük · 0,1075 ≤ p < 0,2643 → Orta · p ≥ 0,2643 → Yüksek (red) |
| Kayıp oranı (LGD) | 0,5212 — eğitimdeki batık kredilerde gerçekleşen anapara kaybı |
| Protokol kodu | `src/evaluation/{metrics,profit,compare,monetary,grade_benchmark,freeze}.py`, `src/data/{leakage,prepare_data,eval_columns}.py`, `src/models/preprocessing.py` |
| Veri | eğitim, doğrulama, kurum notu ve parasal değerlendirme dosyaları (özetleri manifestoda) |
| Kilitli test dosyası | açılmadı; yalnızca boyut ve değişiklik zamanı manifestoda |
| Git etiketi | `model-v1-frozen` (ilk dondurma, `2db9b10`); geçerli: `model-v1.1-frozen` (T8.2 yeniden dondurmasından sonra, `567ea6f`) |

Dondurulmuş dosyalarda değişiklik gerekirse (ör. hata düzeltmesi) açılıştan **önce**
`python -m src.evaluation.freeze --refreeze "<gerekçe>"` ile yeniden dondurulur; eski kayıt manifestoda kalır.

### 2.1 Açılış öncesi güncelleme (T8.2, 10 Aralık 2026)
Test kümesi hâlâ kapalıyken, Tunahan'ın T8.2 kararlarıyla (CLAUDE.md, T8.2 "Kararlar") plan şu noktalarda
güncellendi. Bu güncelleme açılıştan **önce** yapıldığı için Bölüm 8'e (sapmalar) girmez.

1. **`final_test.py` açılıştan önce yazıldı ve donduruldu** (karar d). Bölüm 4.2'deki "açılışta yalnızca yeni dosya
   eklenir" adımı bu dosya için geçersizdir: açılışta **hiçbir kod dosyası eklenmez ya da değiştirilmez**.
   - Kuru çalıştırma yalnızca doğrulamada: `python -m src.evaluation.final_test --dry-run`. Ana model ve tablolar
     doğrulama B'de, çeyrekler 2014'te hesaplanır; sonuçlar `reports/final_test_dryrun/` altına yazılır ve önceki
     görevlerin ölçüt dosyalarıyla karşılaştırılır (12 denetim, tolerans 1e-9).
   - Test yolu üç kilitle korunur: (i) `--open-test --confirm "TEST KÜMESİNİ AÇ"` tam metni, (ii) `freeze --verify`
     uyuşmazsa çalışmaz, (iii) `reports/test/test_results.json` varsa ikinci kez çalışmaz. Kilitler test dosyası
     okunmadan önce denetlenir.
   - Test dosyası okunduktan sonra açılış öncesi veri denetimleri (Bölüm 3'e ek): 283.026 kayıt, bütün krediler
     2015, yinelenen `id` yok, eğitim/doğrulamayla ortak `id` yok (tam sayı olarak karşılaştırılır). Biri
     sağlanmazsa betik durur.
2. **H2 kolları** (karar a): mevcut dosyalarla, yeniden eğitim yok — lojistik regresyon (`baseline_logreg.joblib`,
   13 girdi), LightGBM (`lgbm_unweighted.joblib`, 13 girdi) ve ana model (33 girdi). Kolların SHA-256'ları
   manifestoda (`h2_arms`); kollar arası fark girdi sayısını da içerir.
3. **Dondurulan kod genişletildi:** `final_test.py`, `stability.py` (çeyrek yöntemi, T7.1) ve `psi.py` (skor PSI'ı,
   referans 2014 Ç1 kutuları, T7.2) protokol koduna eklendi.
4. **H4'te kurum notu `grade` (A–G)** (karar b); dondurulmuş karşılaştırma protokolü değişmedi.
5. **Test parasal dosyası** (karar c): açılış oturumunda `final_test.py` içindeki kilitli adımda
   `eval_columns.extract` ile yalnızca test kimlikleri için `data/benchmark/monetary_test.parquet` olarak üretilir.
   Bu dosya hiçbir model girdisine eklenmez.
6. **Çıktılar:** `reports/test/` altında `t01`–`t10` tabloları (`make_figures.py` test sözleşmesi),
   `test_results.json` (H2, H3, H4, H5, H8, kalibrasyon, Bölüm 4'teki raporlanan ölçütler; Yüksek grup duyarlılığı
   dahil) ve `verify_log.txt`. Ardından `python -m src.reporting.make_figures --source test`.
7. **Ön koşul 1'e ek:** T8.2 main'e birleşmiş ve yeniden dondurma kaydı manifestoda olmalı.
8. **Çökme kuralı:** test dosyası okunduktan sonra, `test_results.json` yazılmadan betik çökerse Bölüm 5'teki kural
   geçerlidir: yalnızca çökmeye yol açan hata düzeltilir, yeniden dondurulur ve olay Bölüm 8'e yazılır.

## 3. Ön koşullar (hepsi sağlanmadan açılmaz)
1. T6.2, Hafta 7 görevleri (T7.1–T7.5) ve T8.2 main'e birleşmiş; `model-v1.1-frozen` etiketi uzak depoda
   (T8.2 yeniden dondurmasından sonraki commit'e; eski `model-v1-frozen` etiketi kayıt olarak kalır).
2. `python -m src.evaluation.freeze --verify` → çıkış kodu 0 ("Dondurulmuş hâlle uyuşuyor").
3. `python -m pytest tests` → tüm sınamalar geçiyor.
4. Arka uç dondurulmuş modeli kullanıyor (`MODEL_PATH` = `lgbm_bureau20_platt.joblib`; Dila).
5. Tunahan oturumda açıkça **"TEST KÜMESİNİ AÇ"** yazmış.

## 4. Açılış adımları (CLAUDE.md'de T9.1; tek oturumda, bu sırayla)
1. **Denetim kaydı:** `freeze --verify` çıktısı `reports/test/verify_log.txt` dosyasına yazılır.
2. **Yalnızca yeni dosya eklenir:** dondurulmuş dosyalara dokunulmaz. Eklenecekler *(güncellendi: `final_test.py`
   açılıştan önce yazıldı ve donduruldu, açılışta yalnızca parasal dosya üretilir; bkz. Bölüm 2.1)*:
   - `src/evaluation/final_test.py`: test kümesini açıkça okuyan tek modül. Dondurulmuş fonksiyonları içe aktarır
     (`profit`, `compare`, `monetary`, `metrics`); kendi seçim/ayar adımı yoktur.
   - 2015 kredileri için parasal sütunlar, `src/data/eval_columns.extract` ile
     `data/benchmark/monetary_test.parquet` dosyasına çıkarılır (yalnızca test kimlikleri).
3. **Tek çalıştırma:** model ve eşikler kartta yazan hâliyle uygulanır. Hiçbir parametre testte yeniden seçilmez
   (eşik, kalibrasyon, LGD, değişken kümesi dahil).
4. **Hesaplananlar** (hepsi `reports/test/` altına JSON/CSV, şekiller 150 dpi):

   | Ölçüm | Tanım | Karar kuralı |
   |---|---|---|
   | **H3** | ROC-AUC, 1.000 yeniden örneklemeyle %95 aralık | ROC-AUC nokta değeri ≥ 0,70 → sağlandı |
   | KS, Brier, ECE, Yüksek grup duyarlılığı | `metrics.evaluate`; duyarlılık = batıkların Yüksek gruba düşen payı | raporlanır |
   | **H4** | `compare.py` protokolü: aynı red oranında model − kurum notu; 1.000 eşli örneklem; DeLong | ROC-AUC farkının **ve** net kâr farkının %95 alt ucu > 0 **ve** DeLong tek yönlü p < 0,05 → desteklenir |
   | **H5** | Yüksek / Düşük grup batık oranı (dondurulmuş eşiklerle); %95 aralık | oran ≥ 3 → sağlandı |
   | Parasal etki | `monetary.py`: tümünü kabul / model / kurum notu, kaçınılan kayıp, vazgeçilen gelir | raporlanır |
   | Gruplar | pay, gözlenen batık oranı, ortalama kalibre olasılık | raporlanır |

5. **Final şekil ve tablolar:** T7.5 betiği (`src/reporting/make_figures.py`) test sonuçlarıyla yeniden çalıştırılır.
6. **Kayıt:** sonuçlar, git commit karması ve manifesto SHA-256'sı ile birlikte `reports/test/test_results.json`
   dosyasına yazılır; CLAUDE.md'de T9.1 işaretlenir.

## 5. Açılıştan sonra yasak olanlar
- Modeli, eşikleri, kalibrasyonu, LGD'yi ya da değişken kümesini testteki sonuca göre değiştirmek.
- Testi ikinci kez farklı ayarlarla çalıştırıp "daha iyi" sonucu raporlamak.
- Karar kurallarını (Bölüm 4 tablosu) sonradan yumuşatmak.

Çalıştırmayı **çökerten** bir hata çıkarsa yalnızca o hata düzeltilir; düzeltme ayrı bir commit olarak yazılır ve
"Sapmalar" bölümüne eklenir. Sonucu değiştirebilecek her düzeltmede iki sonuç da raporlanır.

## 6. Doğrulamadaki provaya göre beklentiler (açık yazılır, hedeflenmez)
- **H3 büyük olasılıkla sağlanmayacak:** doğrulamada ROC-AUC A'da 0,677, B'de 0,681
  (`reports/compare_metrics.json`, `reports/calibration_metrics.json`). Testte bunun 0,70'e çıkması beklenmez;
  sonuç olduğu gibi raporlanır.
- **H4 (prova):** model, aynı red oranında kurum notunu ROC-AUC, KS ve net kâr farkında A'da ve B'de geçti
  (`reports/compare_metrics.json`). Ancak B'deki kâr farkı iyimserdir, çünkü eşikler B'de seçildi.
- **H5 (prova):** B'de oran 4,47 (`reports/profit_metrics.json`).
- **Red politikasının kendisi:** doğrulama A'da (eşik seçimine girmedi) model politikası, tümünü kabul etmeye göre
  1.000 $ başına −0,50 $ getirdi, %95 aralık [−1,15; +0,12] (`reports/monetary_metrics.json`). Kâr eğrisi tepe
  çevresinde düz olduğundan testte de reddetmenin tümünü kabule üstünlüğü gösterilemeyebilir. H4 bu karşılaştırmayı
  değil, aynı red oranında kurum notuyla karşılaştırmayı ölçer.
- **Zaman kayması:** batık oranı 2014'te A'dan B'ye arttı (%13,22 → %14,13); 2015'te kalibrasyonun kayması
  beklenir. ECE ve ortalama tahmin / gözlenen oran bu yüzden ayrıca raporlanır.

## 7. Görev paylaşımı
*(Tunahan'ın kısmı CLAUDE.md'den; Dila ve Furkan için yazılanlar öneridir, takımla teyit edilecek.)*
- **Tunahan:** dondurma, `final_test.py`, tek çalıştırma, sonuç dosyaları, final şekiller.
- **Dila:** arka uçta dondurulmuş modelin kullanılması (`MODEL_PATH`), `final_test.py` PR incelemesi.
- **Furkan:** test sonuçlarının ön yüzdeki model sayfasına yansıtılması (ölçüt dosyası biçimi değişirse).

## 8. Sapmalar
Açılış 10 Aralık 2026'da yapıldı: `python -m src.evaluation.final_test --open-test --confirm "TEST KÜMESİNİ AÇ"`,
tek çalıştırma, 15:38–15:53 (912 sn), çıkış kodu 0. Çalışan kod `b272f75`; dondurulmuş hâl `model-v1.1-frozen`
(`567ea6f`) ile aynı; `freeze --verify` açılıştan önce ve sonra uyuştu (`reports/test/verify_log.txt`,
`reports/test/run_log.txt`). Okuma sonrası veri denetimleri geçti (283.026 kayıt, hepsi 2015, yinelenen ve
eğitim/doğrulamayla ortak `id` yok).

**Sapma yok.** Model, eşikler, kalibratör, kayıp oranı ve karar kuralları değişmedi; çıktılar düzenlenmedi,
ikinci çalıştırma yapılmadı. Yalnızca kayıt notu: açılış anında `feature/tunahan-acilis-etiket` dalı (ön koşul 1'deki
etiket adının belgelere yazılması, `b272f75`) henüz main'e birleşmemişti; etiketin kendisi uzak depoda vardı ve
çalışan kod bu dalın ucuydu. Sonuç sayılarını etkilemez.
