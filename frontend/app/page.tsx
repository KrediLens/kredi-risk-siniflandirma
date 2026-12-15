import Link from "next/link";
import ApiStatus from "@/components/ApiStatus";
import HomeModelBand from "@/components/HomeModelBand";
import HomeOverview from "@/components/HomeOverview";
import HomeSteps from "@/components/HomeSteps";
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
      >
        <ApiStatus />
      </PageHero>
      <PageBody>
        <HomeOverview />
        <HomeSteps />
        <HomeModelBand />
      </PageBody>
    </>
  );
}
