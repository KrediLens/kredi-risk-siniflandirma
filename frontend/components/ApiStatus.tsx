"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

type State =
  | { kind: "loading" }
  | { kind: "ok"; health: HealthResponse }
  | { kind: "error"; error: ApiError };

/** Ana sayfadaki servis durumu kutusu: arka uç, veritabanı ve yüklü model. */
export default function ApiStatus() {
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;
    api
      .health()
      .then((health) => !cancelled && setState({ kind: "ok", health }))
      .catch((e: unknown) => {
        if (cancelled) return;
        const error = e instanceof ApiError ? e : new ApiError("Beklenmeyen bir hata oluştu.", 0, null);
        setState({ kind: "error", error });
      });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section aria-labelledby="durum-baslik" className="rounded-lg border border-line bg-surface p-5">
      <h2 id="durum-baslik" className="text-base font-semibold">
        Servis durumu
      </h2>
      <div aria-live="polite" className="mt-3 text-sm">
        {state.kind === "loading" && <p className="text-muted">Denetleniyor…</p>}

        {state.kind === "error" && (
          <p className="text-risk-high">
            <span aria-hidden="true">✕ </span>
            Arka uca ulaşılamıyor: {state.error.message}
            {state.error.requestId && <span className="block text-muted">İstek no: {state.error.requestId}</span>}
          </p>
        )}

        {state.kind === "ok" && (
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
            <dt className="text-muted">Arka uç</dt>
            <dd>{state.health.status === "ok" ? "✓ Çalışıyor" : "! Kısmen çalışıyor"}</dd>
            <dt className="text-muted">Veritabanı</dt>
            <dd>{state.health.database === "ok" ? "✓ Bağlı" : "✕ Bağlanamadı"}</dd>
            <dt className="text-muted">Model sürümü</dt>
            <dd className="break-all">{state.health.model_version}</dd>
            {state.health.is_mock_model && (
              <dd className="col-span-2 mt-2 rounded border border-risk-mid/40 bg-amber-50 px-3 py-2 text-risk-mid">
                ! Sahte (mock) model yüklü: eğitilmiş model dosyası bulunamadı. Gösterilen olasılıklar gerçek
                değildir.
              </dd>
            )}
          </dl>
        )}
      </div>
    </section>
  );
}
