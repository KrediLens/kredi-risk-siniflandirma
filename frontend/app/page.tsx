import Link from "next/link";
import ApiStatus from "@/components/ApiStatus";

export default function HomePage() {
  return (
    <div className="space-y-8">
      <section>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
          Kredi başvuruları için risk değerlendirmesi
        </h1>
        <p className="mt-3 max-w-3xl text-muted">
          KrediLens, bir kredi başvurusunu yalnızca başvuru anında bilinen bilgilerle Düşük, Orta ya da Yüksek
          risk grubuna ayırır ve sonucun gerekçesini Türkçe açıklar. Kurumun kendi notu, faiz oranı ve kredi
          verildikten sonra oluşan bilgiler modele girdi olarak verilmez.
        </p>
        <Link
          href="/basvuru"
          className="mt-5 inline-flex min-h-11 items-center rounded-md bg-brand px-5 py-2.5 font-semibold text-white hover:bg-brand-dark"
        >
          Yeni başvuru değerlendir
        </Link>
      </section>

      <ApiStatus />

      <section aria-labelledby="nasil-baslik" className="rounded-lg border border-line bg-surface p-5">
        <h2 id="nasil-baslik" className="text-base font-semibold">
          Sonuç nasıl okunur
        </h2>
        <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">
          <li>Model, başvurunun geri ödenmeme olasılığını tahmin eder.</li>
          <li>Olasılık iki eşikle karşılaştırılır ve başvuru üç risk grubundan birine yerleştirilir.</li>
          <li>Gerekçeler, sonucu en çok etkileyen başvuru bilgilerini riski artırma ya da azaltma yönüyle verir.</li>
          <li>Sonuç bir risk değerlendirmesidir; onay ya da red kararı değildir.</li>
        </ul>
      </section>
    </div>
  );
}
