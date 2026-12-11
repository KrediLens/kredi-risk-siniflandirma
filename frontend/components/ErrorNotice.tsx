import type { ApiError } from "@/lib/api";

/** Arka uç hatası: ne olduğu ve günlükte aramak için istek numarası. */
export default function ErrorNotice({ error, title = "İşlem tamamlanamadı" }: { error: ApiError; title?: string }) {
  return (
    <div role="alert" className="rounded-lg border border-risk-high/50 bg-risk-high-bg px-4 py-3 text-sm text-risk-high">
      <p className="font-semibold">
        <span aria-hidden="true">✕ </span>
        {title}
      </p>
      <p className="mt-1">{error.message}</p>
      {error.requestId && <p className="mt-1 text-muted">İstek no: {error.requestId}</p>}
    </div>
  );
}
