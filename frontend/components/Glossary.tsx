import type { Term } from "@/lib/glossary";

/** Sayfadaki terimlerin açıklamaları; kapalı gelir, yazdırmada yer almaz. */
export default function Glossary({ terms, title = "Terimlerin açıklaması" }: { terms: Term[]; title?: string }) {
  return (
    <details className="rounded-lg border border-line bg-surface px-5 py-3 print:hidden">
      <summary className="cursor-pointer py-1 text-sm font-medium text-brand">{title}</summary>
      <dl className="mt-2 space-y-3 pb-2 text-sm">
        {terms.map((t) => (
          <div key={t.term}>
            <dt className="font-semibold">{t.term}</dt>
            <dd className="mt-0.5 max-w-3xl text-muted">{t.description}</dd>
          </div>
        ))}
      </dl>
    </details>
  );
}
