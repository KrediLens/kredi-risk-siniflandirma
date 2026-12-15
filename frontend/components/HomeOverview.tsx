"use client";

import Link from "next/link";
import { formatDateTime, formatDollar, formatInteger, formatPercent } from "@/lib/format";
import { PURPOSE_LABELS } from "@/lib/labels";
import { RISK_FILL, RISK_GROUPS } from "@/lib/risk";
import type { ApplicationList, Purpose, RiskGroup, StatsSummary } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import { CardHeader } from "./PageHero";
import RiskBadge from "./RiskBadge";

/** Risk gruplarının payı halka olarak; sayılar yandaki listede olduğu için süs sayılır. */
function Donut({ total, shares }: { total: number; shares: { group: RiskGroup; share: number }[] }) {
  const r = 52;
  const c = 2 * Math.PI * r;
  const gap = shares.filter((x) => x.share > 0).length > 1 ? 3 : 0;
  const arcs = shares.map((x, i) => ({ ...x, start: shares.slice(0, i).reduce((sum, y) => sum + y.share, 0) }));
  return (
    <div className="relative size-40 shrink-0">
      <svg aria-hidden="true" viewBox="0 0 128 128" className="size-full -rotate-90">
        <circle cx="64" cy="64" r={r} fill="none" stroke="var(--color-soft)" strokeWidth="14" />
        {arcs
          .filter((x) => x.share > 0)
          .map((x) => (
            <circle
              key={x.group}
              cx="64"
              cy="64"
              r={r}
              fill="none"
              stroke={RISK_FILL[x.group]}
              strokeWidth="14"
              strokeDasharray={`${Math.max(x.share * c - gap, 1)} ${c}`}
              strokeDashoffset={-x.start * c}
            />
          ))}
      </svg>
      <p className="absolute inset-0 grid place-content-center text-center">
        <span className="num block text-3xl font-semibold leading-none">{formatInteger(total)}</span>
        <span className="mt-1 block text-xs text-muted">tahmin</span>
      </p>
    </div>
  );
}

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
          <div className="mt-6 flex flex-col items-center gap-6 sm:flex-row sm:gap-8 xl:flex-col 2xl:flex-row">
            <Donut total={s.total} shares={RISK_GROUPS.map((g) => ({ group: g, share: s.groups.find((x) => x.risk_group === g)?.share ?? 0 }))} />
            <dl className="w-full min-w-0 flex-1 divide-y divide-line/70">
              {RISK_GROUPS.map((g) => {
                const row = s.groups.find((x) => x.risk_group === g);
                return (
                  <div key={g} className="flex items-center justify-between gap-4 py-2.5">
                    <dt className="flex items-center gap-2.5 text-sm">
                      <span aria-hidden="true" className="size-2.5 rounded-full" style={{ background: RISK_FILL[g] }} />
                      {g} risk
                    </dt>
                    <dd className="num whitespace-nowrap text-sm">
                      <span className="text-base font-semibold">{formatInteger(row?.count ?? 0)}</span>
                      <span className="ml-2 inline-block w-12 text-right text-muted">{formatPercent(row?.share ?? 0)}</span>
                    </dd>
                  </div>
                );
              })}
            </dl>
          </div>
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
