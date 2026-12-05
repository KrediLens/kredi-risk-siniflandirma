import type { Metadata } from "next";
import { Suspense } from "react";
import SimulatorView from "@/components/SimulatorView";
import { LoadingState } from "@/components/StateViews";

export const metadata: Metadata = { title: "Senaryo simülatörü" };

export default function SimulatorPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Senaryo simülatörü</h1>
        <p className="mt-2 max-w-3xl text-muted">
          Bir başvurunun bilgilerini değiştirip olasılığın ve risk grubunun nasıl değiştiğini görün. Buradaki
          denemeler kaydedilmez; başvuru geçmişine ve portföy paneline girmez.
        </p>
      </header>
      {/* Adres parametresi (?basvuru=…) istek anında bilinir; Suspense sayfanın kabuğunun önceden üretilmesini sağlar. */}
      <Suspense fallback={<LoadingState label="Simülatör yükleniyor…" />}>
        <SimulatorView />
      </Suspense>
    </div>
  );
}
