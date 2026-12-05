"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { formatDay, formatInteger, formatPercent } from "@/lib/format";
import { RISK_FILL, RISK_ICON } from "@/lib/risk";
import type { StatsSummary } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import DailyChart from "./DailyChart";
import ScrollRegion from "./ScrollRegion";
import { EmptyState, ErrorState, LoadingState } from "./StateViews";

interface Filters {
  start: string;
  end: string;
  modelVersion: string;
  includeMock: boolean;
}

const NO_FILTERS: Filters = { start: "", end: "", modelVersion: "", includeMock: true };

function toQuery(f: Filters): string {
  const q = new URLSearchParams();
  if (f.start) q.set("start", f.start);
  if (f.end) q.set("end", f.end);
  if (f.modelVersion) q.set("model_version", f.modelVersion);
  if (!f.includeMock) q.set("include_mock", "false");
  const s = q.toString();
  return s ? `?${s}` : "";
}

function Tile({ label, value, note }: { label: string; value: string; note?: string }) {
  return (
    <div className="rounded-lg border border-line bg-surface p-5">
      <p className="text-sm text-muted">{label}</p>
      <p className="mt-1 text-3xl font-semibold">{value}</p>
      {note && <p className="mt-1 text-xs text-muted">{note}</p>}
    </div>
  );
}

export default function PortfolioView() {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const rangeInvalid = filters.start !== "" && filters.end !== "" && filters.start > filters.end;
  const { data, error, loading, reload } = useApiData<StatsSummary>(
    rangeInvalid ? null : `/stats/summary${toQuery(filters)}`,
  );
  // Sürüm listesi süzgeçsiz yanıttan alınır; bir sürüm seçilince öteki seçenekler kaybolmasın.
  const all = useApiData<StatsSummary>("/stats/summary");
  const versions = useMemo(() => Object.keys(all.data?.by_model_version ?? {}).sort(), [all.data]);

  const set = <K extends keyof Filters>(key: K, value: Filters[K]) => setFilters((f) => ({ ...f, [key]: value }));
  const filtered = toQuery(filters) !== "";
  const control = "mt-1 block rounded-md border border-line bg-surface px-3 py-2 text-sm";

  return (
    <div className="space-y-6">
      <form
        aria-label="Süzgeçler"
        onSubmit={(e) => e.preventDefault()}
        className="flex flex-wrap items-end gap-4 rounded-lg border border-line bg-surface p-4"
      >
        <label className="text-sm font-medium">
          Başlangıç
          <input type="date" value={filters.start} onChange={(e) => set("start", e.target.value)} className={control} />
        </label>
        <label className="text-sm font-medium">
          Bitiş
          <input type="date" value={filters.end} onChange={(e) => set("end", e.target.value)} className={control} />
        </label>
        <label className="text-sm font-medium">
          Model sürümü
          <select value={filters.modelVersion} onChange={(e) => set("modelVersion", e.target.value)} className={control}>
            <option value="">Tümü</option>
            {versions.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-h-10 items-center gap-2 text-sm font-medium">
          <input
            type="checkbox"
            checked={filters.includeMock}
            onChange={(e) => set("includeMock", e.target.checked)}
            className="h-6 w-6"
          />
          Sahte model tahminlerini dahil et
        </label>
        {filtered && (
          <button
            type="button"
            onClick={() => setFilters(NO_FILTERS)}
            className="rounded-md px-3 py-2 text-sm font-medium text-brand hover:bg-canvas"
          >
            Süzgeçleri temizle
          </button>
        )}
      </form>

      {rangeInvalid ? (
        <p role="alert" className="rounded-md border border-risk-high/50 bg-red-50 px-4 py-3 text-sm text-risk-high">
          Başlangıç günü bitiş gününden sonra olamaz.
        </p>
      ) : error ? (
        <ErrorState error={error} onRetry={reload} title="Portföy özeti alınamadı" />
      ) : !data ? (
        <LoadingState label="Portföy özeti yükleniyor…" />
      ) : data.total === 0 ? (
        <EmptyState title={filtered ? "Bu süzgeçlere uyan tahmin yok" : "Henüz kayıtlı tahmin yok"}>
          {filtered ? (
            <p>Tarih aralığını genişletin ya da süzgeçleri temizleyin.</p>
          ) : (
            <p>
              İlk başvuruyu{" "}
              <Link href="/basvuru" className="font-medium text-brand underline">
                Yeni başvuru
              </Link>{" "}
              sayfasından değerlendirin.
            </p>
          )}
        </EmptyState>
      ) : (
        <div className={`space-y-6 ${loading ? "opacity-60" : ""}`} aria-busy={loading}>
          <Summary data={data} />
        </div>
      )}
    </div>
  );
}

function Summary({ data }: { data: StatsSummary }) {
  return (
    <>
      {data.mock_predictions > 0 && (
        <p role="note" className="rounded-md border border-risk-mid/50 bg-amber-50 px-4 py-3 text-sm text-risk-mid">
          <span aria-hidden="true">! </span>
          {formatInteger(data.total)} tahminin {formatInteger(data.mock_predictions)} tanesi sahte (mock) modelle
          üretildi; bu tahminlerin olasılıkları gerçek değildir.
        </p>
      )}

      <div className="grid gap-4 sm:grid-cols-3">
        <Tile label="Toplam tahmin" value={formatInteger(data.total)} />
        <Tile
          label="Ortalama geri ödenmeme olasılığı"
          value={data.mean_probability === null ? "—" : formatPercent(data.mean_probability)}
        />
        <Tile
          label="Yüksek risk payı"
          value={formatPercent(data.groups.find((g) => g.risk_group === "Yüksek")?.share ?? 0)}
        />
      </div>

      <section aria-labelledby="grup-baslik" className="rounded-lg border border-line bg-surface p-6">
        <h2 id="grup-baslik" className="text-base font-semibold">
          Risk gruplarına göre dağılım
        </h2>
        <ScrollRegion label="Risk gruplarına göre dağılım tablosu" className="mt-3">
          <table className="w-full min-w-[32rem] text-sm">
            <thead>
              <tr className="border-b border-line text-left text-muted">
                <th scope="col" className="py-2 pr-4 font-medium">Risk grubu</th>
                <th scope="col" className="w-2/5 py-2 pr-4 font-medium">Pay</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Tahmin</th>
                <th scope="col" className="py-2 text-right font-medium">Ortalama olasılık</th>
              </tr>
            </thead>
            <tbody>
              {data.groups.map((g) => (
                <tr key={g.risk_group} className="border-b border-line/60">
                  <th scope="row" className="py-2 pr-4 text-left font-medium">
                    <span aria-hidden="true" className="mr-1.5 inline-block w-4 text-center">
                      {RISK_ICON[g.risk_group]}
                    </span>
                    {g.risk_group}
                  </th>
                  <td className="py-2 pr-4">
                    <div className="flex items-center gap-2">
                      <div aria-hidden="true" className="h-4 flex-1">
                        <div
                          className="h-full rounded-r"
                          style={{ width: `${g.share * 100}%`, background: RISK_FILL[g.risk_group] }}
                        />
                      </div>
                      <span className="w-14 text-right tabular-nums">{formatPercent(g.share)}</span>
                    </div>
                  </td>
                  <td className="py-2 pr-4 text-right tabular-nums">{formatInteger(g.count)}</td>
                  <td className="py-2 text-right tabular-nums">
                    {g.mean_probability === null ? "—" : formatPercent(g.mean_probability)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </ScrollRegion>
        <p className="mt-3 text-xs text-muted">
          Risk grubu, tahminin yapıldığı andaki eşiklerle kaydedilir; eşikler değiştiyse eski kayıtlar model sürümü ya
          da tarih süzgeciyle ayrılabilir.
        </p>
      </section>

      <section aria-labelledby="gun-baslik" className="rounded-lg border border-line bg-surface p-6">
        <h2 id="gun-baslik" className="text-base font-semibold">
          Günlere göre tahmin sayısı
        </h2>
        <p className="mb-3 text-xs text-muted">Günler eşgüdümlü evrensel saate (UTC) göredir.</p>
        <DailyChart daily={data.daily} />
        <details className="mt-3">
          <summary className="cursor-pointer py-1 text-sm font-medium text-brand">Tablo olarak göster</summary>
          <ScrollRegion label="Günlere göre tahmin sayısı tablosu" className="mt-2">
            <table className="w-full min-w-[28rem] text-sm">
              <thead>
                <tr className="border-b border-line text-left text-muted">
                  <th scope="col" className="py-1.5 pr-4 font-medium">Gün</th>
                  {data.groups.map((g) => (
                    <th key={g.risk_group} scope="col" className="py-1.5 pr-4 text-right font-medium">
                      {g.risk_group}
                    </th>
                  ))}
                  <th scope="col" className="py-1.5 text-right font-medium">Toplam</th>
                </tr>
              </thead>
              <tbody>
                {data.daily.map((d) => (
                  <tr key={d.date} className="border-b border-line/60">
                    <th scope="row" className="py-1.5 pr-4 text-left font-normal">{formatDay(d.date)}</th>
                    {data.groups.map((g) => (
                      <td key={g.risk_group} className="py-1.5 pr-4 text-right tabular-nums">
                        {formatInteger(d.counts[g.risk_group] ?? 0)}
                      </td>
                    ))}
                    <td className="py-1.5 text-right font-medium tabular-nums">{formatInteger(d.total)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollRegion>
        </details>
      </section>

      {Object.keys(data.by_model_version).length > 0 && (
        <section aria-labelledby="surum-baslik" className="rounded-lg border border-line bg-surface p-6">
          <h2 id="surum-baslik" className="text-base font-semibold">
            Model sürümüne göre tahmin sayısı
          </h2>
          <dl className="mt-3 grid gap-x-8 gap-y-1 text-sm sm:grid-cols-2">
            {Object.entries(data.by_model_version).map(([version, count]) => (
              <div key={version} className="flex justify-between gap-4 border-b border-line/60 py-1">
                <dt className="break-all text-muted">{version}</dt>
                <dd className="font-medium tabular-nums">{formatInteger(count)}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
    </>
  );
}
