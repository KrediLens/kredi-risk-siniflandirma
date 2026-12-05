import type { Metadata } from "next";
import ApplicationForm from "@/components/ApplicationForm";
import Glossary from "@/components/Glossary";
import { FORM_TERMS } from "@/lib/glossary";

export const metadata: Metadata = { title: "Yeni başvuru" };

export default function NewApplicationPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Yeni başvuru</h1>
        <p className="mt-2 max-w-3xl text-muted">
          Başvuru anında bilinen bilgileri girin. Değerlendirilen her başvuru kaydedilir.
        </p>
      </header>
      <Glossary terms={FORM_TERMS} title="Formdaki terimlerin açıklaması" />
      <ApplicationForm />
    </div>
  );
}
