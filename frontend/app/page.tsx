import Link from "next/link";
import ApiStatus from "@/components/ApiStatus";
import HomeOverview from "@/components/HomeOverview";
import { PageBody, PageHero } from "@/components/PageHero";
import { btnGhostDark, btnSolidDark } from "@/lib/ui";

export default function HomePage() {
  return (
    <>
      <PageHero
        title="Kredi başvuruları için risk değerlendirmesi"
        description={
          <p>
            KrediLens bir başvuruyu yalnızca başvuru anında bilinen bilgilerle Düşük, Orta ya da Yüksek risk grubuna
            ayırır ve sonucun gerekçesini açıklar. Kurumun kendi notu, faiz oranı ve kredi verildikten sonra oluşan
            bilgiler modele girmez.
          </p>
        }
        actions={
          <>
            <Link href="/gecmis" className={btnGhostDark}>
              Başvuru geçmişi
            </Link>
            <Link href="/basvuru" className={btnSolidDark}>
              Yeni başvuru değerlendir
            </Link>
          </>
        }
      />
      <PageBody>
        <HomeOverview />
        <div className="grid gap-6 lg:grid-cols-2">
          <section aria-labelledby="nasil-baslik" className="card p-6 sm:p-7">
            <h2 id="nasil-baslik" className="text-[17px] font-semibold tracking-tight">
              Sonuç nasıl okunur
            </h2>
            <ol className="mt-4 space-y-3 text-sm">
              {[
                "Model, başvurunun geri ödenmeme olasılığını tahmin eder.",
                "Olasılık iki eşikle karşılaştırılır ve başvuru üç risk grubundan birine yerleştirilir.",
                "Gerekçeler, sonucu en çok etkileyen bilgileri riski artırma ya da azaltma yönüyle verir.",
                "Sonuç bir risk değerlendirmesidir; onay ya da red kararı değildir.",
              ].map((t, i) => (
                <li key={t} className="flex gap-3">
                  <span className="num grid size-6 shrink-0 place-items-center rounded-full bg-soft text-xs font-semibold text-petrol-600">
                    {i + 1}
                  </span>
                  <span className="pt-0.5 text-ink/90">{t}</span>
                </li>
              ))}
            </ol>
            <p className="mt-5 border-t border-line/70 pt-4 text-sm text-muted">
              Model her başvuruda aynı güvenilirlikte değildir.{" "}
              <Link href="/modeller#sinirliliklar" className="font-medium text-brand underline">
                Modelin amaçlanan kullanımı ve sınırlılıkları
              </Link>
            </p>
          </section>
          <ApiStatus />
        </div>
      </PageBody>
    </>
  );
}
