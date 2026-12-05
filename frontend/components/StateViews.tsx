import type { ApiError } from "@/lib/api";

/** Veri gelene kadar gösterilen yer tutucu. */
export function LoadingState({ label = "Yükleniyor…" }: { label?: string }) {
  return (
    <div role="status" className="rounded-lg border border-line bg-surface p-6 text-sm text-muted">
      {label}
    </div>
  );
}

/** Gösterilecek kayıt olmadığında. */
export function EmptyState({ title, children }: { title: string; children?: React.ReactNode }) {
  return (
    <div className="rounded-lg border border-dashed border-line bg-surface p-8 text-center">
      <p className="font-semibold">{title}</p>
      {children && <div className="mt-2 text-sm text-muted">{children}</div>}
    </div>
  );
}

/** Arka uç hatası: ne olduğu, istek numarası ve yeniden deneme. */
export function ErrorState({ error, onRetry, title }: { error: ApiError; onRetry: () => void; title: string }) {
  return (
    <div role="alert" className="rounded-lg border border-risk-high/50 bg-red-50 p-6 text-sm text-risk-high">
      <p className="font-semibold">
        <span aria-hidden="true">✕ </span>
        {title}
      </p>
      <p className="mt-1">{error.message}</p>
      {error.requestId && <p className="mt-1 text-muted">İstek no: {error.requestId}</p>}
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 rounded-md border border-risk-high/60 bg-surface px-3 py-1.5 font-medium hover:bg-red-100"
      >
        Yeniden dene
      </button>
    </div>
  );
}
