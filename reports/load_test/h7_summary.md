# H7 — Yanıt süresi ve yük testi

Ölçüm: 2026-12-11T18:57:07+00:00 · model `lgbm_bureau20_platt` (sahte model: hayır) · PostgreSQL · Docker
Başvurular: `seed_demo.generate` (seed 2026), 64.9 % büro alanlı.

**Karar: sağlandı.** Tek kullanıcıda kayıtlı tahminin uçtan uca p95 süresi 88,8 ms (eşik 1000 ms), 0 hata. p95, 20 eş zamanlı kullanıcıda 1 sn'yi aşıyor.

Süreler milisaniye. Uçtan uca: istemcinin ölçtüğü süre. Sunucu: API'nin `X-Process-Time-Ms` başlığı.

| Aşama | Eş zamanlı | İstek | Hata | İstek/sn | Uçtan uca p50 | p95 | p99 | en çok | Sunucu p50 | Sunucu p95 | < 1 sn |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Tek kullanıcı, kayıtlı | 1 | 500 | 0 | 16,7 | 55,0 | 88,8 | 116,9 | 140,8 | 51,5 | 82,2 | %100,0 |
| Tek kullanıcı, kayıtsız | 1 | 200 | 0 | 18,7 | 47,0 | 85,5 | 95,1 | 165,9 | 43,6 | 76,8 | %100,0 |
| Eş zamanlı, kayıtlı | 5 | 400 | 0 | 17,7 | 276,5 | 384,1 | 451,6 | 521,0 | 252,0 | 353,6 | %100,0 |
| Eş zamanlı, kayıtlı | 10 | 400 | 0 | 17,5 | 583,6 | 744,1 | 786,9 | 846,4 | 535,3 | 687,4 | %100,0 |
| Eş zamanlı, kayıtlı | 20 | 400 | 0 | 17,3 | 1 181,8 | 1 586,0 | 1 754,3 | 1 894,3 | 1 086,6 | 1 469,9 | %23,2 |

Ortam: Windows-11-10.0.26300-SP0, 12 mantıksal çekirdek, Docker 29.10.1; istemci Python 3.14.6. İstemci ve sunucu aynı bilgisayarda; ağ gecikmesi yerel döngü kadardır.
Model dosyası SHA-256: `1ee6396a42f9c56f71077a1dac080e9d2f5de9343a3de3beb7ad1a469139eb8c` · kod: `aa46a493ec21`
