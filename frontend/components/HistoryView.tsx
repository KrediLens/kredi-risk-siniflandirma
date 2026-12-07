"use client";

import Link from "next/link";
import { useState } from "react";
import { formatDateTime, formatDollar, formatInteger, formatPercent } from "@/lib/format";
import { PURPOSE_LABELS } from "@/lib/labels";
import type { ApplicationList, ApplicationListItem, Purpose } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import RiskBadge from "./RiskBadge";
import ScrollRegion from "./ScrollRegion";
import { EmptyState, ErrorState, LoadingState } from "./StateViews";

export const PAGE_SIZE = 20;

const fico = (item: ApplicationListItem) =>
  item.fico_range_low === item.fico_range_high
    ? String(item.fico_range_low)
    : `${item.fico_range_low}–${item.fico_range_high}`;

export default function HistoryView() {
  const [offset, setOffset] = useState(0);
  const { data, error, loading, reload } = useApiData<ApplicationList>(
    `/applications?limit=${PAGE_SIZE}&offset=${offset}`,
  );

  if (error) return <ErrorState error={error} onRetry={reload} title="Başvuru geçmişi alınamadı" />;
  if (!data) return <LoadingState label="Başvurular yükleniyor…" />;

  if (data.total === 0) {
    return (
      <EmptyState title="Henüz kayıtlı başvuru yok">
        <p>
          İlk başvuruyu değerlendirmek için{" "}
          <Link href="/basvuru" className="font-medium text-brand underline">
            Yeni başvuru
          </Link>{" "}
          sayfasını kullanın.
        </p>
      </EmptyState>
    );
  }

  // Yanıtın kendi offset değeri kullanılır: yeni sayfa yüklenirken ekranda eski sayfa durur.
  const first = data.offset + 1;
  const last = data.offset + data.items.length;
  const hasPrevious = data.offset > 0;
  const hasNext = last < data.total;
  const anyMock = data.items.some((i) => i.prediction?.is_mock_model);
  const button =
    "rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-50";

  return (
    <div className="space-y-4">
      {anyMock && (
        <p role="note" className="rounded-md border border-risk-mid/50 bg-amber-50 px-4 py-3 text-sm text-risk-mid">
          <span aria-hidden="true">! </span>
          “Sahte model” yazan satırlar eğitilmiş model olmadan üretildi; olasılıkları gerçek değildir.
        </p>
      )}

      <section aria-labelledby="gecmis-baslik" className="rounded-lg border border-line bg-surface p-6">
        <h2 id="gecmis-baslik" className="sr-only">
          Başvurular
        </h2>
        {data.items.length === 0 ? (
          <p className="text-sm text-muted">Bu sayfada kayıt yok.</p>
        ) : (
          <ScrollRegion label="Başvuru geçmişi tablosu">
            <table className="w-full min-w-[46rem] text-sm" aria-busy={loading}>
              <thead>
                <tr className="border-b border-line text-left text-muted">
                  <th scope="col" className="py-2 pr-4 font-medium">No</th>
                  <th scope="col" className="py-2 pr-4 font-medium">Tarih</th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">Tutar</th>
                  <th scope="col" className="py-2 pr-4 font-medium">Amaç</th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">FICO</th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">Olasılık</th>
                  <th scope="col" className="py-2 pr-4 font-medium">Risk grubu</th>
                  <th scope="col" className="py-2 font-medium">
                    <span className="sr-only">Sonuç</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((item) => (
                  <tr key={item.id} className="border-b border-line/60 align-middle">
                    <th scope="row" className="py-2 pr-4 text-left font-medium tabular-nums">
                      {item.id}
                    </th>
                    <td className="py-2 pr-4 whitespace-nowrap">{formatDateTime(item.created_at)}</td>
                    <td className="py-2 pr-4 text-right tabular-nums whitespace-nowrap">{formatDollar(item.loan_amnt)}</td>
                    <td className="py-2 pr-4">{PURPOSE_LABELS[item.purpose as Purpose] ?? item.purpose}</td>
                    <td className="py-2 pr-4 text-right tabular-nums">{fico(item)}</td>
                    <td className="py-2 pr-4 text-right tabular-nums">
                      {item.prediction ? formatPercent(item.prediction.probability_default) : "—"}
                    </td>
                    <td className="py-2 pr-4">
                      {item.prediction ? (
                        <>
                          <RiskBadge group={item.prediction.risk_group} />
                          {item.prediction.is_mock_model && (
                            <span className="mt-0.5 block text-xs text-risk-mid">Sahte model</span>
                          )}
                        </>
                      ) : (
                        <span className="text-muted">Tahmin yok</span>
                      )}
                    </td>
                    <td className="py-2 text-right">
                      {/* Erişilebilir ad görünen metinle başlar (sesle denetim); hangi başvuru olduğu ek olarak okunur. */}
                      <Link
                        href={`/sonuc/${item.id}`}
                        className="inline-flex min-h-11 items-center rounded-md px-2 py-1 font-medium whitespace-nowrap text-brand underline"
                      >
                        Sonucu aç<span className="sr-only"> (başvuru {item.id})</span>
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </ScrollRegion>
        )}
      </section>

      <nav aria-label="Sayfalama" className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted" aria-live="polite">
          {data.items.length > 0
            ? `${formatInteger(first)}–${formatInteger(last)} arası gösteriliyor; toplam ${formatInteger(data.total)} başvuru.`
            : `Toplam ${formatInteger(data.total)} başvuru.`}
        </p>
        <div className="flex gap-2">
          <button
            type="button"
            className={button}
            disabled={!hasPrevious || loading}
            onClick={() => setOffset(Math.max(0, data.offset - PAGE_SIZE))}
          >
            Önceki
          </button>
          <button
            type="button"
            className={button}
            disabled={!hasNext || loading}
            onClick={() => setOffset(data.offset + PAGE_SIZE)}
          >
            Sonraki
          </button>
        </div>
      </nav>
    </div>
  );
}
