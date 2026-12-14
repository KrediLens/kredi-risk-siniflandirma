import type { Metadata } from "next";
import { Suspense } from "react";
import ResultView from "@/components/ResultView";
import { LoadingState } from "@/components/StateViews";

export const metadata: Metadata = { title: "Başvuru sonucu" };

export default function ResultPage({ params }: PageProps<"/sonuc/[id]">) {
  // params istek anında bilinir; Suspense sayesinde sayfanın kabuğu önceden üretilebilir.
  return (
    <Suspense fallback={<LoadingState label="Sonuç yükleniyor…" shape="result" />}>
      <ResultView params={params} />
    </Suspense>
  );
}
