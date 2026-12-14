import type { ApiError } from "@/lib/api";

/** Yer tutucunun biçimi: gelecek içeriğin kabaca şekli (düz kart, tablo, sonuç, özet paneli). */
export type SkeletonShape = "card" | "table" | "result" | "panel";

const bar = "rounded bg-line/70 animate-pulse motion-reduce:animate-none";

function Bars({ widths, height = "h-3.5" }: { widths: string[]; height?: string }) {
  return (
    <div className="space-y-3">
      {widths.map((w, i) => (
        <div key={i} className={`${bar} ${height} ${w}`} />
      ))}
    </div>
  );
}

function Skeleton({ shape }: { shape: SkeletonShape }) {
  if (shape === "table") {
    return (
      <div className="space-y-3">
        <div className={`${bar} h-4 w-1/3`} />
        {Array.from({ length: 6 }, (_, i) => (
          <div key={i} className={`${bar} h-9 w-full`} />
        ))}
      </div>
    );
  }
  if (shape === "result") {
    return (
      <div className="space-y-5">
        <div className={`${bar} h-24 w-full`} />
        <Bars widths={["w-2/3", "w-full", "w-5/6"]} />
        <div className="grid gap-4 sm:grid-cols-2">
          <div className={`${bar} h-28`} />
          <div className={`${bar} h-28`} />
        </div>
      </div>
    );
  }
  if (shape === "panel") {
    return (
      <div className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <div className={`${bar} h-20`} />
          <div className={`${bar} h-20`} />
          <div className={`${bar} h-20`} />
        </div>
        <div className={`${bar} h-40 w-full`} />
      </div>
    );
  }
  return <Bars widths={["w-1/2", "w-full", "w-4/5"]} />;
}

/**
 * Veri gelene kadar gösterilen yer tutucu: durum yazıyla söylenir (ekran okuyucu bunu duyurur), altındaki
 * iskelet gelecek içeriğin yerini tutar. İskelet süstür (aria-hidden); hareketi azalt ayarında nabız durur.
 */
export function LoadingState({ label = "Yükleniyor…", shape = "card" }: { label?: string; shape?: SkeletonShape }) {
  return (
    <div role="status" aria-busy="true" className="card p-6">
      <p className="text-sm text-muted">{label}</p>
      <div aria-hidden="true" data-testid="iskelet" className="mt-4">
        <Skeleton shape={shape} />
      </div>
    </div>
  );
}

/** Gösterilecek kayıt olmadığında. */
export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-line bg-surface p-8 text-center">
      <p className="font-semibold">{title}</p>
      {children && <div className="mt-2 text-sm text-muted">{children}</div>}
    </div>
  );
}

/** Arka uç hatası: ne olduğu, istek numarası ve yeniden deneme. */
export function ErrorState({ error, onRetry, title }: { error: ApiError; onRetry: () => void; title: string }) {
  return (
    <div role="alert" className="rounded-lg border border-risk-high/50 bg-risk-high-bg p-6 text-sm text-risk-high">
      <p className="font-semibold">
        <span aria-hidden="true">✕ </span>
        {title}
      </p>
      <p className="mt-1">{error.message}</p>
      {error.requestId && <p className="mt-1 text-muted">İstek no: {error.requestId}</p>}
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 rounded-lg border border-risk-high/60 bg-surface px-3 py-1.5 font-medium hover:bg-risk-high-bg"
      >
        Yeniden dene
      </button>
    </div>
  );
}
