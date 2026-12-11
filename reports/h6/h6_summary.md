# H6 — Açıklanabilirlik: her başvuruda 3 Türkçe gerekçe

Ölçüm: 2026-12-11T19:06:46+00:00 · model `lgbm_bureau20_platt` (sahte model: hayır) · yöntem `tree_shap` · birim log-oran
Başvurular: `seed_demo.generate` (seed 2026), 1000 başvuru, %62,5 büro alanlı. Yapay başvurular; sayılar model başarımı değildir.

**Karar: sağlandı.** 1000 başvurunun 1000'inde gerekçe üretildi; 1000'inde özet tam 3 Türkçe cümle (%100,0). Toplamsallık her başvuruda sağlanıyor (en büyük fark 5.5e-06).

| Ölçüt | Değer |
|---|---:|
| Gerekçe üretilen başvuru | 1000 / 1000 |
| Özette tam 3 cümle | 1000 / 1000 (%100,0) |
| Toplamsallık (taban + katkılar = ham çıktı), en büyük fark | 5.54e-06 |
| Boş alan ilk 3 katkı arasındayken özetten çıkarılan başvuru | 67 |
| Gerekçe süresi p50 / p95 (ms) | 17,00 / 20,02 |

## Özete en sık giren gruplar

Her başvurunun özetindeki 3 grup sayılır (toplam = 3 × başvuru). Yön: o grubun özette riski artırdığı pay.

| Grup | Özette | Başvuru payı | Riski artırıyor |
|---|---:|---:|---:|
| FICO puanı | 649 | %64,9 | %52,5 |
| Yıllık gelir | 630 | %63,0 | %17,6 |
| Kredi tutarının gelire oranı | 441 | %44,1 | %58,1 |
| Kredi amacı | 248 | %24,8 | %71,4 |
| Son 6 aydaki kredi sorgusu | 180 | %18,0 | %85,6 |
| Kredi tutarı | 178 | %17,8 | %98,9 |
| Son 24 ayda açılan hesap | 154 | %15,4 | %83,1 |
| Borç/gelir oranı | 142 | %14,2 | %83,1 |
| Döner kredi kullanım oranı | 87 | %8,7 | %64,4 |
| Açık kredi hesabı sayısı | 38 | %3,8 | %97,4 |
| En eski döner hesabın yaşı (ay) | 30 | %3,0 | %3,3 |
| Toplam kredi kartı limiti | 28 | %2,8 | %100,0 |

## Örnek başvurular

### Örnek 1 — Düşük risk

Batık olasılığı **%7,6** → risk grubu **Düşük** (eşikler düşük 0,1075, yüksek 0,2643).

Girdiler: Kredi tutarı 12.500 $; Yıllık gelir 59.000 $; Borç/gelir oranı %20,8; FICO puanı 730–734; Çalışma süresi 2 yıl; Ev sahipliği ipotekli konut; Kredi amacı kredi kartı borcu; Kredi geçmişi 24 yıl 3 ay; Açık hesap 5; Son 2 yılda gecikme 0; Döner kredi kullanımı %84,9; Son 6 ayda sorgu 0; kredi raporu alanları dolu.

Gerekçe özeti (arayüzde gösterilen):

1. FICO puanı (730–734) riski azaltıyor.
2. Son 24 ayda açılan hesap (8) riski artırıyor.
3. Hesap başına ortalama bakiye (40.808 $) riski azaltıyor.

En etkili 5 grup (log-oran katkısı; taban -2,125):

| Grup | Değer | Katkı |
|---|---|---:|
| FICO puanı | 730–734 | -0,339 |
| Son 24 ayda açılan hesap | 8 | +0,213 |
| Hesap başına ortalama bakiye | 40.808 $ | -0,118 |
| Kredi amacı | kredi kartı borcu | -0,113 |
| Son 12 ayda açılan hesap | 4 | +0,113 |

### Örnek 2 — Orta risk

Batık olasılığı **%15,3** → risk grubu **Orta** (eşikler düşük 0,1075, yüksek 0,2643).

Girdiler: Kredi tutarı 33.500 $; Yıllık gelir 57.000 $; Borç/gelir oranı %18,0; FICO puanı 685–689; Çalışma süresi 3 yıl; Ev sahipliği kiracı; Kredi amacı borç birleştirme; Kredi geçmişi 20 yıl 10 ay; Açık hesap 2; Son 2 yılda gecikme 0; Döner kredi kullanımı %74,4; Son 6 ayda sorgu 4; kredi raporu alanları dolu.

Gerekçe özeti (arayüzde gösterilen):

1. Son 6 aydaki kredi sorgusu (4) riski artırıyor.
2. Kredi tutarının gelire oranı (0,59) riski artırıyor.
3. Son 24 ayda açılan hesap (1) riski azaltıyor.

En etkili 5 grup (log-oran katkısı; taban -2,125):

| Grup | Değer | Katkı |
|---|---|---:|
| Son 6 aydaki kredi sorgusu | 4 | +0,375 |
| Kredi tutarının gelire oranı | 0,59 | +0,193 |
| Son 24 ayda açılan hesap | 1 | -0,170 |
| En yeni kredi kartından bu yana geçen ay | 40 ay | -0,136 |
| FICO puanı | 685–689 | +0,121 |

### Örnek 3 — Yüksek risk

Batık olasılığı **%31,8** → risk grubu **Yüksek** (eşikler düşük 0,1075, yüksek 0,2643).

Girdiler: Kredi tutarı 27.000 $; Yıllık gelir 25.000 $; Borç/gelir oranı %12,6; FICO puanı 675–679; Çalışma süresi 2 yıl; Ev sahipliği ipotekli konut; Kredi amacı borç birleştirme; Kredi geçmişi 7 yıl 2 ay; Açık hesap 21; Son 2 yılda gecikme 0; Döner kredi kullanımı %90,2; Son 6 ayda sorgu 3; kredi raporu alanları dolu.

Gerekçe özeti (arayüzde gösterilen):

1. Kredi tutarının gelire oranı (1,08) riski artırıyor.
2. Yıllık gelir (25.000 $) riski artırıyor.
3. Son 6 aydaki kredi sorgusu (3) riski artırıyor.

En etkili 5 grup (log-oran katkısı; taban -2,125):

| Grup | Değer | Katkı |
|---|---|---:|
| Kredi tutarının gelire oranı | 1,08 | +0,449 |
| Yıllık gelir | 25.000 $ | +0,342 |
| Son 6 aydaki kredi sorgusu | 3 | +0,204 |
| FICO puanı | 675–679 | +0,188 |
| Döner kredi kullanım oranı | %90,2 | +0,171 |

### Örnek 4 — kredi raporu alanları boş (Orta risk)

Batık olasılığı **%12,4** → risk grubu **Orta** (eşikler düşük 0,1075, yüksek 0,2643).

Girdiler: Kredi tutarı 22.000 $; Yıllık gelir 152.000 $; Borç/gelir oranı %20,1; FICO puanı 675–679; Çalışma süresi 10 yıl ve üzeri; Ev sahipliği ipotekli konut; Kredi amacı kredi kartı borcu; Kredi geçmişi 6 yıl 3 ay; Açık hesap 21; Son 2 yılda gecikme 0; Döner kredi kullanımı %88,8; Son 6 ayda sorgu 1; kredi raporu alanları boş.

Gerekçe özeti (arayüzde gösterilen):

1. Döner kredi kullanım oranı (%88,8) riski artırıyor.
2. Kredi amacı (kredi kartı borcu) riski azaltıyor.
3. Yıllık gelir (152.000 $) riski azaltıyor.

En etkili 5 grup (log-oran katkısı; taban -2,125):

| Grup | Değer | Katkı |
|---|---|---:|
| Döner kredi kullanım oranı | %88,8 | +0,209 |
| Kredi amacı | kredi kartı borcu | -0,195 |
| Yıllık gelir | 152.000 $ | -0,190 |
| FICO puanı | 675–679 | +0,184 |
| Kredi tutarının gelire oranı | 0,14 | -0,107 |

Model dosyası SHA-256: `1ee6396a42f9c56f71077a1dac080e9d2f5de9343a3de3beb7ad1a469139eb8c` · kod: `aa46a493ec21` · Python 3.14.6
