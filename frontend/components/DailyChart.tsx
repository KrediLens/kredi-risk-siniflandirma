"use client";

import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatInteger } from "@/lib/format";
import { RISK_FILL, RISK_GROUPS } from "@/lib/risk";
import type { DailyCounts } from "@/lib/types";

const shortDay = new Intl.DateTimeFormat("tr-TR", { day: "numeric", month: "short" });
const longDay = new Intl.DateTimeFormat("tr-TR", { dateStyle: "long" });
const asDate = (day: string) => new Date(`${day}T12:00:00`);

interface TooltipEntry {
  dataKey?: string | number;
  value?: number | string;
  color?: string;
}

function DayTooltip({ active, payload, label }: { active?: boolean; payload?: TooltipEntry[]; label?: string | number }) {
  if (!active || !payload?.length || typeof label !== "string") return null;
  const total = payload.reduce((sum, p) => sum + Number(p.value ?? 0), 0);
  return (
    <div className="rounded-md border border-line bg-surface px-3 py-2 text-sm shadow-md">
      <p className="text-muted">{longDay.format(asDate(label))}</p>
      <p className="font-semibold">{formatInteger(total)} tahmin</p>
      <ul className="mt-1 space-y-0.5">
        {[...payload].reverse().map((p) => (
          <li key={String(p.dataKey)} className="flex items-center gap-2">
            <span aria-hidden="true" className="inline-block h-0.5 w-3" style={{ background: p.color }} />
            <span className="font-semibold tabular-nums">{formatInteger(Number(p.value ?? 0))}</span>
            <span className="text-muted">{String(p.dataKey)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Günlere göre tahmin sayısı, risk grubuna göre yığılmış sütunlar. Aynı veri sayfada tablo olarak da vardır. */
export default function DailyChart({ daily }: { daily: DailyCounts[] }) {
  const rows = daily.map((d) => ({ date: d.date, ...Object.fromEntries(RISK_GROUPS.map((g) => [g, d.counts[g] ?? 0])) }));
  return (
    <div>
      <ul aria-hidden="true" className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
        {RISK_GROUPS.map((g) => (
          <li key={g} className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-sm" style={{ background: RISK_FILL[g] }} />
            {g}
          </li>
        ))}
      </ul>
      <div className="h-64" role="img" aria-label="Günlere göre tahmin sayısı; risk grubuna göre yığılmış sütun grafik. Değerler aşağıdaki tabloda.">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={rows} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
            <CartesianGrid vertical={false} stroke="#e7e7e7" />
            <XAxis
              dataKey="date"
              tickFormatter={(d: string) => shortDay.format(asDate(d))}
              tick={{ fill: "#55617a", fontSize: 12 }}
              tickLine={false}
              axisLine={{ stroke: "#c2c2c2" }}
              minTickGap={16}
            />
            <YAxis
              allowDecimals={false}
              tick={{ fill: "#55617a", fontSize: 12 }}
              tickLine={false}
              axisLine={false}
              width={36}
            />
            <Tooltip content={<DayTooltip />} cursor={{ fill: "#16202e", fillOpacity: 0.05 }} />
            {RISK_GROUPS.map((g) => (
              // Beyaz kenar çizgisi, yığındaki parçalar arasındaki 2 px yüzey boşluğudur.
              <Bar key={g} dataKey={g} stackId="g" fill={RISK_FILL[g]} stroke="#ffffff" strokeWidth={2} maxBarSize={24} isAnimationActive={false} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
