import HashAnchor from "./HashAnchor";
import { CardHeader } from "./PageHero";

/**
 * Model kartının "amaçlanan kullanım, kullanım dışı durumlar ve sınırlılıklar" bölümünün arayüzdeki özeti.
 * Metin docs/model_karti.md Bölüm 10'dan (kart sürümü 3) alınmıştır; sayılar o bölümde kaynaklarıyla yazılıdır.
 * Arka uç model kartının bu bölümünü sunmadığı için metin burada sabittir.
 */
const INTENDED = [
  "36 ay vadeli bireysel kredi başvurusunun geri ödenmeme olasılığını, yalnızca başvuru anında bilinen 33 girdiyle tahmin eder ve başvuruyu Düşük, Orta ya da Yüksek risk grubuna ayırır.",
  "Çıktı bir karar değil, risk değerlendirmesidir: kredi uzmanının kararına girdi olarak tasarlanmıştır.",
  "Ders projesidir; gerçek kredi kararında kullanılmak üzere doğrulanmamış ve denetlenmemiştir.",
];

const OUT_OF_SCOPE = [
  "İnsan incelemesi olmadan otomatik onay ya da red.",
  "Reddedilmiş başvurular: model yalnızca onaylanıp sonuçlanmış kredilerden öğrendi.",
  "60 ay vadeli krediler, sonuçlanmamış krediler ve başka kurum ya da ürünler.",
  "2007–2015 dışındaki dönemler ve ABD dışındaki başvurular.",
  "Faiz ya da fiyat belirleme.",
];

const LIMITS: [string, string][] = [
  ["Ayırt etme gücü sınırlı", "2015 test kümesinde ROC-AUC 0,684; dönem hedefi olan 0,70 karşılanmadı."],
  [
    "Alt gruplarda zayıflık",
    "2014 doğrulama verisinde küçük işletme kredilerinde ROC-AUC 0,597; bu grupta Yüksek grubun batık oranı Düşük grubun 3 katına ulaşmıyor (2,3 kat). Sağlık amaçlı kredilerde 0,635, yıllık geliri 48.000 $ altında olanlarda 0,648.",
  ],
  [
    "Olasılıklar 2015'te iyimser",
    "Test kümesinde ortalama tahmin %13,5, gözlenen batık oranı %14,9: model riski ortalamada 1,4 puan düşük tahmin ediyor.",
  ],
  [
    "Düşük grup kuralı testte sağlanmadı",
    "Düşük eşik, Düşük grubun batık oranı %7'nin altında kalsın diye seçildi; 2015 testinde bu oran %7,5.",
  ],
  [
    "Yalnızca onaylanmış krediler",
    "Reddedilen başvurular veride yok; tahminler başvuran kitlenin tamamına genellenemez. Veri yalnızca ABD'dendir.",
  ],
  [
    "Adalet ölçümü yapılamadı",
    "Veride ırk, cinsiyet, yaş gibi korunan özellikler yok; gruplar arası adalet ölçütleri hesaplanamadı.",
  ],
  [
    "Eğitim aralığı dışındaki girdiler",
    "Model eğitimde görmediği büyüklükteki değerlerde dışdeğerleme yapmaz; bu tahminler daha belirsizdir ve sonuç sayfasında uyarıyla gösterilir.",
  ],
];

function BulletList({ items }: { items: string[] }) {
  return (
    <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-ink/90">
      {items.map((t) => (
        <li key={t}>{t}</li>
      ))}
    </ul>
  );
}

export default function ModelLimits() {
  return (
    <section id="sinirliliklar" aria-labelledby="sinir-baslik" className="card scroll-mt-6 p-6 sm:p-7">
      <HashAnchor id="sinirliliklar" />
      <CardHeader
        id="sinir-baslik"
        title="Amaçlanan kullanım ve sınırlılıklar"
        description="Model kartının özeti. Sonuçlar bu sınırlılıklarla birlikte okunmalıdır."
      />
      <div className="mt-5 grid gap-6 lg:grid-cols-2">
        <div>
          <h3 className="text-sm font-semibold">Ne için tasarlandı</h3>
          <BulletList items={INTENDED} />
        </div>
        <div>
          <h3 className="text-sm font-semibold">Ne için kullanılmamalı</h3>
          <BulletList items={OUT_OF_SCOPE} />
        </div>
      </div>
      <h3 className="mt-6 text-sm font-semibold">Sınırlılıklar</h3>
      <dl className="mt-2 grid gap-x-10 text-sm md:grid-cols-2">
        {LIMITS.map(([title, body]) => (
          <div key={title} className="border-b border-line/70 py-3">
            <dt className="font-medium">{title}</dt>
            <dd className="mt-1 text-muted">{body}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 text-xs text-muted">Kaynak: model kartı (docs/model_karti.md), Bölüm 10; kart sürümü 3.</p>
    </section>
  );
}
