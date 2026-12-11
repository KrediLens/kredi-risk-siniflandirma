import { PageBody, PageHero } from "@/components/PageHero";
import type { Metadata } from "next";
import ApplicationForm from "@/components/ApplicationForm";
import Glossary from "@/components/Glossary";
import { FORM_TERMS } from "@/lib/glossary";

export const metadata: Metadata = { title: "Yeni başvuru" };

export default function NewApplicationPage() {
  return (
    <>
      <PageHero
        title="Yeni başvuru"
        description={<p>Başvuru anında bilinen bilgileri girin. Değerlendirilen her başvuru kaydedilir.</p>}
      />
      <PageBody>
      <Glossary terms={FORM_TERMS} title="Formdaki terimlerin açıklaması" />
      <ApplicationForm />
      </PageBody>
    </>
  );
}
