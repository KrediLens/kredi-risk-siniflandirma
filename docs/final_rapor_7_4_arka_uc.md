# Final raporu — 7.4 Gelecek çalışmalar: sistem ve açıklanabilirlik maddeleri (taslak)

> Hazırlayan: Dila ALPAY · 11 Aralık 2026 · `docs/final_rapor_sonuclar.md` 7.4'teki model maddelerine (Tunahan)
> eklenecek arka uç ve açıklanabilirlik maddeleri. O dosya kalıptan üretildiği için elle düzenlenmez; bu maddeler
> birleştirmede listenin sonuna eklenebilir. Her madde, bu projede ölçülen ya da kodda görülen bir sınıra dayanır.

### 7.4 Gelecek çalışmalar (sistem ve açıklanabilirlik)

- **Eş zamanlı kullanım.** API tek bir uvicorn işçisiyle çalışır ve saniyede yaklaşık 17–18 tahmin yapabilir;
  20 eş zamanlı kullanıcıda p95 süresi 1,59 saniyeye çıkmıştır (Bölüm 5.10.2). İşçi sayısının çekirdek sayısına
  göre ayarlanması ya da birden çok API kopyasının bir yük dengeleyicinin arkasında çalıştırılması, ve bunun ayrı
  makinelerde, ağ üzerinden yeniden ölçülmesi.
- **Gerekçelerin kullanıcıyla sınanması.** H6 gerekçe sayısını ölçer; gerekçelerin kredi uzmanı için anlaşılır ve
  yararlı olup olmadığı ölçülmemiştir. Kısa bir kullanıcı çalışmasıyla (gerekçeli ve gerekçesiz ekranda karar
  tutarlılığı, güven, anlama soruları) sınanması.
- **Sıradan bağımsız olasılık katkıları.** Sonuç sayfası katkıları taban olasılıktan başlayan bir şelaleyle
  olasılık puanına çevirir (Bölüm 4.10). Olasılık log-orana göre doğrusal olmadığından bir grubun kaç puan
  tuttuğu ekleme sırasına bağlıdır; ekranda tek bir sıra (mutlak katkı sırası) kullanılır. Puanların bütün
  sıralar üzerinden ortalamasının alınması ya da doğrudan olasılık çıktısı üzerinde SHAP hesaplanması, ve
  hangisinin kullanıcı için daha anlaşılır olduğunun sınanması.
- **"Ne değişirse sonuç değişir" açıklamaları.** SHAP mevcut başvurunun neden bu sonucu aldığını anlatır; risk
  grubunu değiştirecek en küçük girdi değişikliğini göstermez. Karşı olgusal açıklamalar (Wachter vd., 2018) ile,
  değiştirilemeyen alanlar (ör. kredi geçmişinin uzunluğu) dışarıda tutularak eklenmesi.
- **Canlı izleme.** Girdi uyarıları yalnızca günlüğe ve yanıta yazılır; kayıtlı tahminlerdeki skor dağılımı ve
  uyarı oranları izlenmez. Model ekibinin PSI yöntemiyle (Bölüm 4.11) kayıtlı başvurular üzerinde düzenli kayma
  raporu üreten bir uç nokta.
- **Şema göçleri.** API açılırken yalnızca eksik tablolar ve boş bırakılabilir yeni sütunlar eklenir; sütun
  silme, tür değiştirme ya da zorunlu sütun ekleme elle yapılmalıdır. Sürümlü göçler için Alembic'e geçilmesi.
- **Erişim denetimi ve veri koruma.** Arka uçta kimlik doğrulama yoktur; uygulama yerel gösterim için
  tasarlanmıştır. Başvuru verisi kişisel veri olduğundan gerçek kullanımda kullanıcı girişi ve rol tabanlı yetki,
  bağlantının şifrelenmesi, kayıtların saklama süresi ve silinmesi (KVKK) gerekir.
- **Model sürümü yönetimi.** API tek bir model dosyasını açılışta yükler; model değişikliği yeniden başlatma
  gerektirir. Her tahminde model sürümü ve eşikler kaydedildiği için (Bölüm 6.2) birden çok sürümün yan yana
  çalıştırılması ve karşılaştırılması bu kayıtların üzerine kurulabilir.

*Kaynak: `reports/load_test/h7_results.json`, `backend/app/explain.py`, `frontend/lib/waterfall.ts`,
`backend/app/input_warnings.py`, `backend/app/db.py` (`init_db`, `add_missing_columns`), `backend/app/main.py`, `backend/app/model_service.py`.*

**Kaynakça (bu bölüm için).**
- Wachter, S., Mittelstadt, B., Russell, C. (2018). Counterfactual explanations without opening the black box:
  Automated decisions and the GDPR. *Harvard Journal of Law & Technology*, 31(2), 841–887.
