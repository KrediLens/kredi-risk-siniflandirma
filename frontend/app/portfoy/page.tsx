import { PageBody, PageHero } from "@/components/PageHero";
import type { Metadata } from "next";
import PortfolioView from "@/components/PortfolioView";

export const metadata: Metadata = { title: "Portföy paneli" };

export default function PortfolioPage() {
  return (
    <>
      <PageHero
        title="Portföy paneli"
        description={<p>Kaydedilen tahminlerin risk gruplarına ve günlere göre özeti.</p>}
      />
      <PageBody>
      <PortfolioView />
      </PageBody>
    </>
  );
}
