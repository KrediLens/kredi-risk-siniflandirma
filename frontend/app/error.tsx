"use client"; // Hata sınırları istemci bileşeni olmak zorundadır.

import { useEffect } from "react";

/** Sayfa çizilirken beklenmeyen bir hata olursa gösterilir; ayrıntı konsola yazılır, kullanıcıya gösterilmez. */
export default function ErrorPage({ error, retry }: { error: unknown; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);

  return (
    <div role="alert" className="rounded-lg border border-risk-high/50 bg-risk-high-bg p-6 text-risk-high">
      <h1 className="text-xl font-semibold">
        <span aria-hidden="true">✕ </span>Sayfa gösterilemedi
      </h1>
      <p className="mt-2 max-w-2xl text-sm">
        Beklenmeyen bir hata oluştu. Girdiğiniz bilgiler bu sekmede saklanır; yeniden deneyebilirsiniz.
      </p>
      <button
        type="button"
        onClick={() => retry()}
        className="mt-4 rounded-md border border-risk-high/60 bg-surface px-4 py-2 text-sm font-medium hover:bg-risk-high-bg"
      >
        Yeniden dene
      </button>
    </div>
  );
}
