import type { ApiError } from "@/lib/api";

/** Veri gelene kadar gösterilen yer tutucu. */
export function LoadingState({ label = "Yükleniyor…" }: { label?: string }) {
  return (
    <div role="status" className="card p-6 text-sm text-muted">
      {label}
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
