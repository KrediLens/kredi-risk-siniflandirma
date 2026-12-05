import type { Metadata } from "next";
import Glossary from "@/components/Glossary";
import ModelsView from "@/components/ModelsView";
import { MODEL_TERMS } from "@/lib/glossary";

export const metadata: Metadata = { title: "Model karşılaştırma" };

export default function ModelsPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Model karşılaştırma</h1>
        <p className="mt-2 max-w-3xl text-muted">
          Eğitilen modellerin ölçütleri. Sayılar ölçüt dosyasından okunur; bu sayfada yeniden hesaplanmaz.
        </p>
      </header>
      <Glossary terms={MODEL_TERMS} title="Ölçütlerin açıklaması" />
      <ModelsView />
    </div>
  );
}
