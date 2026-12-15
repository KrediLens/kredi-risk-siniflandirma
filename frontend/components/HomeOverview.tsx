"use client";

import Link from "next/link";
import { formatDateTime, formatDollar, formatInteger, formatPercent } from "@/lib/format";
import { PURPOSE_LABELS } from "@/lib/labels";
import { RISK_FILL, RISK_GROUPS } from "@/lib/risk";
import type { ApplicationList, Purpose, StatsSummary } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import { CardHeader } from "./PageHero";
import RiskBadge from "./RiskBadge";

/** Ana sayfadaki özet: risk gruplarının dağılımı ve son değerlendirilen başvurular. */
export default function HomeOverview() {
  const stats = useApiData<StatsSummary>("/stats/summary");
  const recent = useApiData<ApplicationList>("/applications?limit=5");
  const s = stats.data;
  const items = recent.data?.items ?? [];

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <section aria-labelledby="ozet-baslik" className="card p-6 sm:p-7">
        <CardHeader
          id="ozet-baslik"
          title="Portföy özeti"
          description={s ? `Kayıtlı ${formatInteger(s.total)} tahminin risk gruplarına dağılımı.` : "Yükleniyor…"}
          aside={
            <Link href="/portfoy" className="inline-flex min-h-11 items-center text-sm font-medium text-brand hover:underline">
              Portföy paneli
            </Link>
          }
        />
        {s && s.total > 0 && (
          <>
            <div aria-hidden="true" className="mt-5 flex h-3 overflow-hidden rounded-full">
              {RISK_GROUPS.map((g) => {
                const share = s.groups.find((x) => x.risk_group === g)?.share ?? 0;
                return <div key={g} style={{ width: `${share * 100}%`, background: RISK_FILL[g] }} />;
              })}
            </div>
            <dl className="mt-5 grid grid-cols-3 gap-3">
              {RISK_GROUPS.map((g) => {
                const row = s.groups.find((x) => x.risk_group === g);
                return (
                  <div key={g} className="rounded-lg bg-soft px-3 py-3">
                    <dt className="flex items-center gap-1.5 text-xs text-muted">
                      <span aria-hidden="true" className="size-2 rounded-full" style={{ background: RISK_FILL[g] }} />
                      <span className="whitespace-nowrap">
                        {g}
                        <span className="max-sm:sr-only"> risk</span>
                      </span>
                    </dt>
                    <dd className="num mt-1 text-xl font-semibold">{formatInteger(row?.count ?? 0)}</dd>
                    <dd className="num text-xs text-muted">{formatPercent(row?.share ?? 0)}</dd>
                  </div>
                );
              })}
            </dl>
          </>
        )}
      </section>

      <section aria-labelledby="son-baslik" className="card p-6 sm:p-7">
        <CardHeader
          id="son-baslik"
          title="Son başvurular"
          aside={
            <Link href="/gecmis" className="inline-flex min-h-11 items-center text-sm font-medium text-brand hover:underline">
              Tümünü gör
            </Link>
          }
        />
        {items.length === 0 ? (
          <p className="mt-3 text-sm text-muted">{recent.loading ? "Yükleniyor…" : "Henüz kayıtlı başvuru yok."}</p>
        ) : (
          <ul className="mt-2 divide-y divide-line/70">
            {items.map((a) => (
              <li key={a.id}>
                <Link
                  href={`/sonuc/${a.id}`}
                  className="-mx-2 flex min-h-11 flex-wrap items-center justify-between gap-x-4 gap-y-1 rounded-lg px-2 py-2.5 hover:bg-soft"
                >
                  <span className="min-w-0">
                    <span className="font-medium">Başvuru {a.id}</span>
                    <span className="block text-xs text-muted">
                      {formatDollar(a.loan_amnt)}, {(PURPOSE_LABELS[a.purpose as Purpose] ?? a.purpose).toLocaleLowerCase("tr-TR")}.{" "}
                      {formatDateTime(a.created_at)}
                    </span>
                  </span>
                  {a.prediction && (
                    <span className="flex items-center gap-3">
                      <span className="num text-sm font-semibold">{formatPercent(a.prediction.probability_default)}</span>
                      <RiskBadge group={a.prediction.risk_group} />
                    </span>
                  )}
                </Link>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
