import type { Metadata } from "next";
import { Suspense } from "react";
import ResultView from "@/components/ResultView";

export const metadata: Metadata = { title: "Başvuru sonucu" };

export default function ResultPage({ params }: PageProps<"/sonuc/[id]">) {
  // params istek anında bilinir; Suspense sayesinde sayfanın kabuğu önceden üretilebilir.
  return (
    <Suspense fallback={<p className="text-muted">Sonuç yükleniyor…</p>}>
      <ResultView params={params} />
    </Suspense>
  );
}
