import { PageBody, PageHero } from "@/components/PageHero";
import type { Metadata } from "next";
import { Suspense } from "react";
import SimulatorView from "@/components/SimulatorView";
import { LoadingState } from "@/components/StateViews";

export const metadata: Metadata = { title: "Senaryo simülatörü" };

export default function SimulatorPage() {
  return (
    <>
      <PageHero
        title="Senaryo simülatörü"
        description={<p>Bir başvurunun bilgilerini değiştirip olasılığın ve risk grubunun nasıl değiştiğini görün. Buradaki denemeler kaydedilmez; başvuru geçmişine ve portföy paneline girmez.</p>}
      />
      <PageBody>
      {/* Adres parametresi (?basvuru=…) istek anında bilinir; Suspense sayfanın kabuğunun önceden üretilmesini sağlar. */}
      <Suspense fallback={<LoadingState label="Simülatör yükleniyor…" />}>
        <SimulatorView />
      </Suspense>
      </PageBody>
    </>
  );
}
