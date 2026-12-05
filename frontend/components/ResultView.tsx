"use client";

import Link from "next/link";
import { use, useMemo, useSyncExternalStore } from "react";
import { formatDateTime, formatDay, formatDecimal, formatDollar, formatInteger, formatPercent } from "@/lib/format";
import { empLengthLabel, HOME_OWNERSHIP_LABELS, PURPOSE_LABELS } from "@/lib/labels";
import { clearDraft } from "@/lib/formDraft";
import { RESULT_TERMS } from "@/lib/glossary";
import { parseResult, readResultRaw } from "@/lib/resultStore";
import type { LoanApplication } from "@/lib/types";
import ExplanationSection from "./ExplanationSection";
import Glossary from "./Glossary";
import ModelWarnings from "./ModelWarnings";
import PrintButton from "./PrintButton";
import ProbabilityScale from "./ProbabilityScale";
import RiskBadge from "./RiskBadge";

const noopSubscribe = () => () => {};

function applicationRows(a: LoanApplication): [string, string][] {
  return [
    ["Kredi tutarı", formatDollar(a.loan_amnt)],
    ["Kredi amacı", PURPOSE_LABELS[a.purpose]],
    ["Yıllık gelir", formatDollar(a.annual_inc)],
    ["Borç/gelir oranı", `%${formatDecimal(a.dti)}`],
    ["Çalışma süresi", empLengthLabel(a.emp_length)],
    ["Ev sahipliği durumu", HOME_OWNERSHIP_LABELS[a.home_ownership]],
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

export default function ResultView({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  // Sunucuda ve ilk çizimde null; tarayıcıda oturum deposundaki kayıt okunur.
  const raw = useSyncExternalStore(
    noopSubscribe,
    () => readResultRaw(id),
    () => undefined,
  );
  const stored = useMemo(() => parseResult(raw ?? null), [raw]);

  if (raw === undefined) return <p className="text-muted">Sonuç yükleniyor…</p>;

  if (!stored) {
    return (
      <div className="rounded-lg border border-line bg-surface p-6">
        <h1 className="text-xl font-semibold">Sonuç bulunamadı</h1>
        <p className="mt-2 max-w-2xl text-muted">
          {id} numaralı sonuç bu tarayıcı oturumunda yok. Sonuçlar şimdilik yalnızca değerlendirmenin yapıldığı
          sekmede görüntülenebilir.
        </p>
        <Link
          href="/basvuru"
          className="mt-4 inline-block rounded-md bg-brand px-4 py-2 font-semibold text-white hover:bg-brand-dark"
        >
          Yeni başvuru
        </Link>
      </div>
    );
  }

  const { application, result } = stored;
  const low = result.thresholds.low;
  const high = result.thresholds.high;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Başvuru sonucu</h1>
        <p className="mt-1 text-sm text-muted">
          Tahmin no {result.prediction_id} · {formatDateTime(result.created_at)} · Model: {result.model_version}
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
      </section>

      <Glossary terms={RESULT_TERMS} />

      <div className="flex flex-wrap items-center gap-3 print:hidden">
        <PrintButton />
        {/* Form değerleri bu sekmede saklanır: "düzenle" onları korur, "yeni başvuru" siler. */}
        <Link
          href="/basvuru"
          className="rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas"
        >
          Bilgileri düzenle
        </Link>
        <Link
          href="/basvuru"
          onClick={() => clearDraft()}
          className="rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas"
        >
          Yeni başvuru
        </Link>
      </div>
    </div>
  );
}
