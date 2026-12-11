import { PageBody, PageHero } from "@/components/PageHero";
import type { Metadata } from "next";
import HistoryView from "@/components/HistoryView";

export const metadata: Metadata = { title: "Başvuru geçmişi" };

export default function HistoryPage() {
  return (
    <>
      <PageHero
        title="Başvuru geçmişi"
        description={<p>Değerlendirilen başvurular, en yeniden eskiye. Bir satırı açarak sonucu ve gerekçesini görebilirsiniz.</p>}
      />
      <PageBody>
      <HistoryView />
      </PageBody>
    </>
  );
}
