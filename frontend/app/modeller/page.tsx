import { PageBody, PageHero } from "@/components/PageHero";
import type { Metadata } from "next";
import Glossary from "@/components/Glossary";
import ModelLimits from "@/components/ModelLimits";
import ModelsView from "@/components/ModelsView";
import { MODEL_TERMS } from "@/lib/glossary";

export const metadata: Metadata = { title: "Model karşılaştırma" };

export default function ModelsPage() {
  return (
    <>
      <PageHero
        title="Model karşılaştırma"
        description={<p>Eğitilen modellerin ölçütleri. Sayılar ölçüt dosyasından okunur; bu sayfada yeniden hesaplanmaz.</p>}
      />
      <PageBody>
      <Glossary terms={MODEL_TERMS} title="Ölçütlerin açıklaması" />
      <ModelsView />
      <ModelLimits />
      </PageBody>
    </>
  );
}
