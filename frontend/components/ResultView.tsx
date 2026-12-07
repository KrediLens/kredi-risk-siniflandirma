"use client";

import Link from "next/link";
import { use } from "react";
import { formatDateTime, formatDay, formatDecimal, formatDollar, formatInteger, formatPercent } from "@/lib/format";
import { empLengthLabel, HOME_OWNERSHIP_LABELS, PURPOSE_LABELS } from "@/lib/labels";
import { formValuesFrom } from "@/lib/applicationForm";
import { BUREAU_SPECS, formatBureau, hasBureauValue } from "@/lib/bureau";
import { clearDraft, replaceDraft } from "@/lib/formDraft";
import { RESULT_TERMS } from "@/lib/glossary";
import type { ApplicationDetail, HomeOwnership, Purpose, StoredApplication } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import ExplanationSection from "./ExplanationSection";
import Glossary from "./Glossary";
import ModelWarnings from "./ModelWarnings";
import PrintButton from "./PrintButton";
import ProbabilityScale from "./ProbabilityScale";
import RiskBadge from "./RiskBadge";
import { EmptyState, ErrorState, LoadingState } from "./StateViews";

function applicationRows(a: StoredApplication): [string, string][] {
  return [
    ["Kredi tutarı", formatDollar(a.loan_amnt)],
    ["Kredi amacı", PURPOSE_LABELS[a.purpose as Purpose] ?? a.purpose],
    ["Yıllık gelir", formatDollar(a.annual_inc)],
    ["Borç/gelir oranı", `%${formatDecimal(a.dti)}`],
    ["Çalışma süresi", empLengthLabel(a.emp_length)],
    ["Ev sahipliği durumu", HOME_OWNERSHIP_LABELS[a.home_ownership as HomeOwnership] ?? a.home_ownership],
    [
      "FICO puanı",
      a.fico_range_low === a.fico_range_high ? String(a.fico_range_low) : `${a.fico_range_low}–${a.fico_range_high}`,
    ],
    ["En eski kredi hesabı", formatDay(a.earliest_cr_line)],
    ["Açık kredi hesabı", formatInteger(a.open_acc)],
    ["Kart limiti kullanım oranı", a.revol_util === null ? "Bilinmiyor" : `%${formatDecimal(a.revol_util)}`],
    ["Son 2 yıldaki gecikme", formatInteger(a.delinq_2yrs)],
    ["Son 6 aydaki kredi sorgusu", formatInteger(a.inq_last_6mths)],
  ];
}

/** Kredi raporu alanları: hiçbiri girilmediyse bölüm gösterilmez; girildiyse 20 alanın hepsi yazılır. */
function bureauRows(a: StoredApplication): [string, string][] {
  return hasBureauValue(a) ? BUREAU_SPECS.map((s) => [s.label, formatBureau(s, a[s.field])]) : [];
}

function NotFound({ id }: { id: string }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-6">
      <h1 className="text-xl font-semibold">Sonuç bulunamadı</h1>
      <p className="mt-2 max-w-2xl text-muted">{id} numaralı başvuru kayıtlı değil.</p>
      <div className="mt-4 flex flex-wrap gap-3">
        <Link href="/gecmis" className="inline-flex min-h-11 items-center rounded-md border border-line bg-surface px-4 py-2 font-medium hover:bg-canvas">
          Başvuru geçmişi
        </Link>
        <Link href="/basvuru" className="inline-flex min-h-11 items-center rounded-md bg-brand px-4 py-2 font-semibold text-white hover:bg-brand-dark">
          Yeni başvuru
        </Link>
      </div>
    </div>
  );
}

/** Sonuç, kayıtlı başvurudan okunur (GET /applications/{id}); bağlantı başka sekmede ve sonradan da açılır. */
export default function ResultView({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const numeric = /^\d+$/.test(id);
  const { data, error, loading, reload } = useApiData<ApplicationDetail>(numeric ? `/applications/${id}` : null);

  if (!numeric || error?.status === 404) return <NotFound id={id} />;
  if (error) return <ErrorState error={error} onRetry={reload} title="Sonuç alınamadı" />;
  if (loading || !data) return <LoadingState label="Sonuç yükleniyor…" />;

  const { application, prediction: result } = data;
  if (!result) {
    return (
      <EmptyState title="Bu başvurunun kayıtlı bir tahmini yok">
        <p>
          {id} numaralı başvuru kayıtlı, ancak tahmini bulunmuyor.{" "}
          <Link href="/basvuru" className="font-medium text-brand underline">
            Yeni başvuru
          </Link>
        </p>
      </EmptyState>
    );
  }
  const low = result.thresholds.low;
  const bureau = bureauRows(application);
  const high = result.thresholds.high;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Başvuru sonucu</h1>
        <p className="mt-1 text-sm text-muted">
          Başvuru no {data.id} · {formatDateTime(result.created_at)} · Model: {result.model_version}
        </p>
      </header>

      <ModelWarnings isMock={result.is_mock_model} provisional={result.thresholds_provisional} />

      <section aria-labelledby="sonuc-baslik" className="rounded-lg border border-line bg-surface p-6">
        <h2 id="sonuc-baslik" className="sr-only">
          Risk değerlendirmesi
        </h2>
        <div className="flex flex-wrap items-center gap-x-8 gap-y-4">
          <RiskBadge group={result.risk_group} size="lg" />
          <p>
            <span className="block text-sm text-muted">Geri ödenmeme olasılığı</span>
            <span className="text-3xl font-semibold tabular-nums">{formatPercent(result.probability_default)}</span>
          </p>
        </div>
        {typeof low === "number" && typeof high === "number" && (
          <ProbabilityScale probability={result.probability_default} low={low} high={high} />
        )}
        <p className="mt-4 text-sm text-muted">
          Bu sonuç bir risk değerlendirmesidir; onay ya da red kararı değildir.
        </p>
      </section>

      <ExplanationSection explanation={result.explanation} />

      <section aria-labelledby="girdi-baslik" className="rounded-lg border border-line bg-surface p-6">
        <h2 id="girdi-baslik" className="text-base font-semibold">
          Girilen bilgiler
        </h2>
        <dl className="mt-3 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2">
          {applicationRows(application).map(([label, value]) => (
            <div key={label} className="flex justify-between gap-4 border-b border-line/60 py-1">
              <dt className="text-muted">{label}</dt>
              <dd className="text-right font-medium">{value}</dd>
            </div>
          ))}
        </dl>
        {bureau.length > 0 ? (
          <>
            <h3 className="mt-5 text-sm font-semibold">Kredi raporu bilgileri</h3>
            <dl className="mt-2 grid gap-x-8 gap-y-2 text-sm sm:grid-cols-2" data-testid="kredi-raporu-girdileri">
              {bureau.map(([label, value]) => (
                <div key={label} className="flex justify-between gap-4 border-b border-line/60 py-1">
                  <dt className="text-muted">{label}</dt>
                  <dd className="text-right font-medium">{value}</dd>
                </div>
              ))}
            </dl>
          </>
        ) : (
          <p className="mt-4 text-sm text-muted">Kredi raporu bilgisi girilmedi.</p>
        )}
      </section>

      <Glossary terms={RESULT_TERMS} />

      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <PrintButton />
        {/* "Düzenle" formu bu başvurunun değerleriyle açar; "yeni başvuru" boş form açar. */}
        <Link
          href="/basvuru"
          onClick={() => replaceDraft(formValuesFrom(application))}
          className="inline-flex min-h-11 items-center rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas"
        >
          Bilgileri düzenle
        </Link>
        <Link
          href={`/simulator?basvuru=${data.id}`}
          className="inline-flex min-h-11 items-center rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas"
        >
          Simülatörde aç
        </Link>
        <Link
          href="/gecmis"
          className="inline-flex min-h-11 items-center rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas"
        >
          Başvuru geçmişi
        </Link>
        <Link
          href="/basvuru"
          onClick={() => clearDraft()}
          className="inline-flex min-h-11 items-center rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas"
        >
          Yeni başvuru
        </Link>
      </div>
    </div>
  );
}
