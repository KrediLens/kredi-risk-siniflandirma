# Final raporu — 4.10 Açıklanabilirlik (H6) (taslak)

> Hazırlayan: Dila ALPAY · 11 Aralık 2026 · `docs/final_rapor_yontem_taslak.md`'deki 4.10 başlığının ("Dila'ya
> kalan") metni. Birleştirmede o başlığın altına olduğu gibi konabilir.
>
> Metin yalnızca depodaki koddan ve model dosyasından yazılmıştır. Her paragrafın sonunda kaynağı yazılıdır.
> Sonuçlar (H6 ölçümü ve örnekler) Bölüm 5.10'dadır (`docs/final_rapor_5_10_h6_h7.md`).

### 4.10 Açıklanabilirlik (H6)

**Amaç.** H6 ölçütü (Hafta 1) her başvuruda 3 Türkçe gerekçedir. Kullanıcıya risk grubunun yanında, bu sonuca en
çok hangi bilgilerin, hangi yönde etki ettiği gösterilir. Gerekçe her tahminde arka uçta hesaplanır, API yanıtında
döner ve tahminle birlikte veritabanına kaydedilir.
*Kaynak: `backend/app/explain.py`, `backend/app/model_service.py`.*

**Yöntem: SHAP değerleri.** Her başvuru için her değişkenin katkısı SHAP değeriyle ölçülür (Lundberg ve Lee,
2017). SHAP, oyun kuramındaki Shapley değerine dayanır ve yerel doğruluk özelliğini taşır: taban değer (modelin eğitim
verisine göre beklenen ham çıktısı) ile o başvurudaki bütün katkıların toplamı, modelin o başvuru için verdiği
çıktıya tam olarak eşittir. Ağaç modellerinde bu değerler TreeSHAP algoritmasıyla yaklaşıklık olmadan, polinom
sürede hesaplanır (Lundberg vd., 2020). Arka uç bunun için LightGBM'in kendi uygulamasını kullanır
(`predict(..., pred_contrib=True)`); sonuç `shap` paketindeki `TreeExplainer`'ın ağaç yolu bağımlı (path-dependent)
hesabıyla aynıdır ve ayrı bir paket gerekmez. Bu hesapta bir değişken "bilinmiyor" sayıldığında ağacın hangi dala
gideceği, eğitim verisinin o dallara düşen payıyla ağırlıklandırılır. Kod XGBoost (`pred_contribs`) ve lojistik
regresyon (katsayı × ön işlenmiş değer) için de aynı biçimde katkı üretir; final sisteminde kullanılan yalnızca
LightGBM yoludur.
*Kaynak: `backend/app/explain.py` (`build_contrib_fn`).*

**Hangi model açıklanır.** Dondurulmuş ana model, kalibratörle sarılmış bir hattır: Platt kalibrasyonu
(`CalibratedClassifierCV`, sigmoid) içinde dondurulmuş ön işleme + LightGBM hattı (218 ağaç). Gerekçe
kalibratörün içindeki LightGBM'den, onun ham çıktısı olan **log-oran** ölçeğinde hesaplanır. Kalibratör
ağacın bu ham log-oran çıktısını (f) girdi olarak alır ve kalibre olasılığı 1 / (1 + exp(a·f + b)) olarak verir;
modeldeki katsayılar a = −0,953, b = 0,056'dır. Başka bir deyişle kalibre log-oran, ham log-oranın doğrusal bir
dönüşümüdür (0,953·f − 0,056). Bu yüzden bir katkının yönü (riski artırıyor / azaltıyor) kalibre olasılıkta da
aynıdır ve her katkı 0,953 ile çarpılarak kalibre log-oran ölçeğine çevrilebilir. Katkılar olasılık puanı olarak
okunamaz: aynı log-oran katkısı, başvurunun başlangıç olasılığına göre olasılıkta farklı büyüklükte bir değişime
karşılık gelir.
*Kaynak: `models/artifacts/lgbm_bureau20_platt.joblib` (kalibratörün katsayıları ve girdisi, ağaç sayısı), `backend/app/explain.py`
(`_unwrap`, `_split_pipeline`); model kartı Bölüm 6.*

**Değişken grupları.** Model 33 girdiyi (13 temel alan, 20 kredi raporu alanı; ayrıca kredi geçmişinin uzunluğunu
hesaplamak için başvuru tarihi) ön işlemeden geçirip 68 sütuna çevirir: kategorik alanlar tek sıcak (one-hot) kodlanır, türetilmiş sütunlar eklenir (FICO ortalaması, kredi
geçmişinin ay cinsinden uzunluğu, tutarın gelire oranı) ve eğitimde eksik değeri olan 18 sütun için eksiklik
göstergesi üretilir. Kullanıcıya sütun değil anlaşılır bilgi göstermek için sütun katkıları 33 değişken grubuna toplanır.
SHAP değerleri toplamsal olduğu için bir grubun katkısı, sütunlarının katkılarının toplamıdır ve yerel doğruluk
korunur:
- Ev sahipliği ve kredi amacının bütün tek sıcak sütunları kendi grubunda toplanır.
- FICO alt ve üst değeri tek bir "FICO puanı" grubudur; ilk kredi tarihi "kredi geçmişinin uzunluğu" grubudur;
  tutar/gelir oranı türetilmiş ayrı bir gruptur.
- Bir alanın eksiklik göstergesi o alanın kendi grubuna eklenir. Böylece boş bırakılmış bir alanın etkisi de o
  alanın satırında, değeri "bilinmiyor" olarak görünür.
- Her kredi raporu alanı kendi grubudur; etiketleri değişken seçimindeki açıklamalarla (`feature_decision.json`)
  aynıdır.
*Kaynak: `backend/app/explain.py` (`FEATURE_GROUPS`, `feature_group`, `GROUP_LABELS`); sütun ve grup sayıları
model dosyasının ön işleme çıktısından.*

**Türkçe gerekçe metni.** Her grup için kullanıcının girdiği değer Türkçe biçimde yazılır (ör. "12.500 $",
"%15,5", "730–734", "24 yıl 3 ay", "kiracı"). Gruplar mutlak katkıya göre sıralanır. Özet (`summary`), katkısı
sıfır olmayan ve değeri başvuruda **bilinen** gruplardan mutlak katkısı en büyük üç tanesinin cümlesidir. Cümle
kalıbı sabittir: "⟨değişken⟩ (⟨değer⟩) riski artırıyor." ya da "… riski azaltıyor.". Boş bırakılmış alanlar
("bilinmiyor", gelir 0 iken tutar/gelir oranı için "hesaplanamadı") özete alınmaz: model eksikliğin kendisinden de
öğrenir, ama "X (bilinmiyor) riski azaltıyor" cümlesi kullanıcıya başvurunun bir özelliği gibi okunur. "Son
gecikmeden bu yana geçen ay" alanının boş olması veri kümesinde "kayıtlı gecikme yok" anlamına geldiği için bu
değer bilinen sayılır ve özete girebilir. Yanıttaki tam liste (`factors`) her zaman bütün grupları, boş alanlar
dahil, katkı ve yönleriyle içerir; taban değer ile bu katkıların toplamı modelin çıktısına eşit kalır.
*Kaynak: `backend/app/explain.py` (`display_values`, `Explainer.explain`, `TOP_K = 3`); `backend/README.md`
("Gerekçe" bölümü).*

**Olasılık ölçeğinde gösterim.** Gerekçeye taban değerin kalibre olasılığı da eklenir (`base_probability`; bütün
değişkenler ortalama bir başvurudaki gibiyken modelin vereceği olasılık). Platt kalibratörü log-oranda doğrusal
olduğu için, taban olasılık ile son olasılık arasındaki bütün ara olasılıklar katkılardan tam olarak hesaplanabilir:
katkılar ortak bir k = (logit(p) − logit(p₀)) / Σkatkı katsayısıyla kalibre log-orana çevrilir ve taban değerden
başlayarak sırayla eklenir. Sonuç sayfası bunu bir şelale olarak gösterir: başlangıç olasılığı, mutlak etkisi en
büyük beş grubun her birinin olasılığı kaç puan değiştirdiği, kalan grupların toplam etkisi ve son olasılık. Puanlar
toplanınca son olasılığa tam ulaşılır. Ancak olasılık log-orana göre doğrusal olmadığından, bir grubun kaç puan
tuttuğu kendinden önce eklenen gruplara bağlıdır; ekranda bu sıra mutlak katkı sırasıdır ve kullanıcıya not olarak
yazılır. Taban olasılık Platt (sigmoid) kalibratöründe ya da kalibratörsüz modelde (doğrudan lojistik fonksiyonla)
hesaplanır; izotonik ya da çok katlı kalibrasyonda dönüşüm log-oranda doğrusal olmadığından boş döner ve ekranda
yalnızca göreli çubuklar gösterilir. Bu alandan önce kaydedilmiş tahminlere taban olasılık,
okunurken aynı modelle eklenir.
*Kaynak: `backend/app/model_service.py` (`margin_to_probability`, `with_base_probability`), `backend/app/history.py`,
`frontend/lib/waterfall.ts` (`buildWaterfall`), `backend/tests/test_base_probability.py`.*

**Hata durumu.** Gerekçe tahmini engellemez: gerekçe hesaplanamazsa (ör. desteklenmeyen model türü ya da beklenmeyen
bir hata) olasılık ve risk grubu yine döner, `explanation` alanı boş gelir ve hata günlüğe yazılır.
*Kaynak: `backend/app/model_service.py` (`ModelService.predict`).*

**Doğrulama.** Birim sınamaları şunları denetler: LightGBM, XGBoost ve lojistik regresyonda toplamsallık (taban +
katkılar = ham çıktı), kalibratörlü modelde içteki ağacın açıklanması, sütunların doğru gruba toplanması, Türkçe
değer biçimleri, boş alanların ve sıfır katkıların özete girmemesi, gerekçe hatasında tahminin sürmesi ve gerçek
model varsa çeşitli başvurularda üç bilinen gerekçe. Gerçek modelle 1.000 başvuruluk ölçüm ve örnek gerekçeler
Bölüm 5.10'dadır.
*Kaynak: `backend/tests/test_explain.py`, `scripts/h6_explanations.py`.*

**Kaynakça (bu bölüm için).**
- Lundberg, S. M., Lee, S.-I. (2017). A unified approach to interpreting model predictions. *Advances in Neural
  Information Processing Systems 30*, 4765–4774.
- Lundberg, S. M., Erion, G., Chen, H., DeGrave, A., Prutkin, J. M., Nair, B., Katz, R., Himmelfarb, J., Bansal, N.,
  Lee, S.-I. (2020). From local explanations to global understanding with explainable AI for trees. *Nature
  Machine Intelligence*, 2(1), 56–67.
- Ke, G., Meng, Q., Finley, T., Wang, T., Chen, W., Ma, W., Ye, Q., Liu, T.-Y. (2017). LightGBM: A highly efficient
  gradient boosting decision tree. *Advances in Neural Information Processing Systems 30*, 3146–3154.
- Platt, J. (1999). Probabilistic outputs for support vector machines and comparisons to regularized likelihood
  methods. *Advances in Large Margin Classifiers*, 61–74.
