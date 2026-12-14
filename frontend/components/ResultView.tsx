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
import { btnGhostDark, btnPrimary, btnSecondary, btnSolidDark } from "@/lib/ui";
import ExplanationSection from "./ExplanationSection";
import Glossary from "./Glossary";
import ModelReliability from "./ModelReliability";
import ModelWarnings from "./ModelWarnings";
import { CardHeader, PageBody, PageHero } from "./PageHero";
import PortfolioPosition from "./PortfolioPosition";
import PrintButton from "./PrintButton";
import ProbabilityScale from "./ProbabilityScale";
import RiskBadge from "./RiskBadge";
import SubgroupNote from "./SubgroupNote";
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
    <>
      <PageHero title="Sonuç bulunamadı" description={`${id} numaralı başvuru kayıtlı değil.`} />
      <PageBody>
        <div className="card flex flex-wrap gap-3 p-6">
          <Link href="/gecmis" className={btnSecondary}>
            Başvuru geçmişi
          </Link>
          <Link href="/basvuru" className={btnPrimary}>
            Yeni başvuru
          </Link>
        </div>
      </PageBody>
    </>
  );
}

function InfoList({ rows, testId }: { rows: [string, string][]; testId?: string }) {
  return (
    <dl className="mt-3 grid gap-x-10 text-sm sm:grid-cols-2" data-testid={testId}>
      {rows.map(([label, value]) => (
        <div key={label} className="flex justify-between gap-4 border-b border-line/70 py-2">
          <dt className="text-muted">{label}</dt>
          <dd className="num text-right font-medium">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

/** Sonuç, kayıtlı başvurudan okunur (GET /applications/{id}); bağlantı başka sekmede ve sonradan da açılır. */
export default function ResultView({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const numeric = /^\d+$/.test(id);
  const { data, error, loading, reload } = useApiData<ApplicationDetail>(numeric ? `/applications/${id}` : null);

  if (!numeric || error?.status === 404) return <NotFound id={id} />;
  if (error) return <ErrorState error={error} onRetry={reload} title="Sonuç alınamadı" />;
  if (loading || !data) return <LoadingState label="Sonuç yükleniyor…" shape="result" />;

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
  const high = result.thresholds.high;
  const hasThresholds = typeof low === "number" && typeof high === "number";
  const bureau = bureauRows(application);
  const purpose = PURPOSE_LABELS[application.purpose as Purpose] ?? application.purpose;
  const fico =
    application.fico_range_low === application.fico_range_high
      ? String(application.fico_range_low)
      : `${application.fico_range_low}–${application.fico_range_high}`;
  const facts: [string, string][] = [
    ["Yıllık gelir", formatDollar(application.annual_inc)],
    ["FICO puanı", fico],
    ["Borç/gelir oranı", `%${formatDecimal(application.dti)}`],
    ["Kart kullanımı", application.revol_util === null ? "Bilinmiyor" : `%${formatDecimal(application.revol_util)}`],
  ];

  return (
    <>
      <PageHero
        crumbs={[{ href: "/gecmis", label: "Başvuru geçmişi" }]}
        title="Başvuru sonucu"
        description={
          <p>
            Başvuru no {data.id}. {formatDateTime(result.created_at)} tarihinde değerlendirildi;{" "}
            {formatDollar(application.loan_amnt)} kredi, amaç: {purpose.toLocaleLowerCase("tr-TR")}.
          </p>
        }
        actions={
          <>
            <PrintButton className={btnGhostDark} />
            {/* "Düzenle" formu bu başvurunun değerleriyle açar; "yeni başvuru" boş form açar. */}
            <Link href="/basvuru" onClick={() => replaceDraft(formValuesFrom(application))} className={btnGhostDark}>
              Bilgileri düzenle
            </Link>
            <Link href={`/simulator?basvuru=${data.id}`} className={btnSolidDark}>
              Simülatörde aç
            </Link>
          </>
        }
      >
        <section
          aria-labelledby="sonuc-baslik"
          className="grid gap-x-10 gap-y-7 rounded-2xl border border-white/15 bg-petrol-900/25 p-6 backdrop-blur-sm lg:grid-cols-[15rem_minmax(0,1fr)] xl:grid-cols-[15rem_minmax(0,1fr)_17rem] print:border-line print:bg-transparent"
        >
          <h2 id="sonuc-baslik" className="sr-only">
            Risk değerlendirmesi
          </h2>
          <div>
            <p className="text-sm text-white/85 print:text-muted">Geri ödenmeme olasılığı</p>
            <p className="num mt-1 text-[3.25rem] font-semibold leading-none tracking-tight">
              {formatPercent(result.probability_default)}
            </p>
            <div className="mt-4">
              <RiskBadge group={result.risk_group} size="lg" />
            </div>
            <p className="mt-4 text-xs leading-relaxed text-white/80 print:text-muted">
              Bu sonuç bir risk değerlendirmesidir; onay ya da red kararı değildir.
            </p>
          </div>
          <div className="self-center">
            {hasThresholds && (
              <ProbabilityScale probability={result.probability_default} low={low} high={high} tone="dark" />
            )}
          </div>
          <dl className="grid grid-cols-2 gap-px self-center overflow-hidden rounded-xl bg-white/10 lg:col-span-2 xl:col-span-1 print:bg-line">
            {facts.map(([label, value]) => (
              <div key={label} className="bg-petrol-800/40 px-4 py-3 print:bg-surface">
                <dt className="text-xs text-white/80 print:text-muted">{label}</dt>
                <dd className="num mt-0.5 text-lg font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
        </section>
      </PageHero>

      <PageBody>
        <ModelWarnings isMock={result.is_mock_model} provisional={result.thresholds_provisional} />
        <SubgroupNote purpose={application.purpose} />

        <ExplanationSection explanation={result.explanation} probability={result.probability_default} />

        <div className="grid gap-6 xl:grid-cols-2">
          <ModelReliability
            modelVersion={result.model_version}
            warnings={data.input_warnings ?? []}
            checked={data.input_warnings_checked}
          />
          {hasThresholds && !result.is_mock_model ? (
            <PortfolioPosition
              id={data.id}
              probability={result.probability_default}
              modelVersion={result.model_version}
              low={low}
              high={high}
            />
          ) : null}
        </div>

        <section aria-labelledby="girdi-baslik" className="card p-6 sm:p-7">
          <CardHeader id="girdi-baslik" title="Girilen bilgiler" description={`Model: ${result.model_version}`} />
          <InfoList rows={applicationRows(application)} />
          {bureau.length > 0 ? (
            <>
              <h3 className="mt-6 text-sm font-semibold">Kredi raporu bilgileri</h3>
              <InfoList rows={bureau} testId="kredi-raporu-girdileri" />
            </>
          ) : (
            <p className="mt-4 text-sm text-muted">Kredi raporu bilgisi girilmedi.</p>
          )}
        </section>

        <Glossary terms={RESULT_TERMS} />

        <div className="flex flex-wrap items-center justify-between gap-3 print:hidden">
          <div className="flex flex-wrap gap-3">
            <Link href="/gecmis" className={btnSecondary}>
              Başvuru geçmişi
            </Link>
            <Link href="/basvuru" onClick={() => clearDraft()} className={btnPrimary}>
              Yeni başvuru
            </Link>
          </div>
          {data.request_id && <p className="num text-xs text-muted">İstek kimliği: {data.request_id}</p>}
        </div>
      </PageBody>
    </>
  );
}
