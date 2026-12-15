"use client";

import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

type State =
  | { kind: "loading" }
  | { kind: "ok"; health: HealthResponse }
  | { kind: "error"; error: ApiError };

/** Ana sayfanın üst bandındaki servis durumu şeridi: arka uç, veritabanı ve yüklü model. Koyu zemin için. */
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

  const chip = "inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/10 px-3 py-1";
  return (
    <section aria-labelledby="durum-baslik" className="text-xs print:hidden">
      <h2 id="durum-baslik" className="sr-only">
        Servis durumu
      </h2>
      <div aria-live="polite">
        {state.kind === "loading" && <p className="text-white/80">Servis durumu denetleniyor…</p>}

        {state.kind === "error" && (
          <p className="inline-block rounded-lg bg-white px-3 py-2 text-sm text-risk-high">
            <span aria-hidden="true">✕ </span>
            Arka uca ulaşılamıyor: {state.error.message}
            {state.error.requestId && <span className="block text-muted">İstek no: {state.error.requestId}</span>}
          </p>
        )}

        {state.kind === "ok" && (
          <>
            <dl className="flex flex-wrap gap-2">
              <div className={chip}>
                <dt className="text-white/80">Arka uç</dt>
                <dd className="font-medium text-white">{state.health.status === "ok" ? "✓ Çalışıyor" : "! Kısmen çalışıyor"}</dd>
              </div>
              <div className={chip}>
                <dt className="text-white/80">Veritabanı</dt>
                <dd className="font-medium text-white">{state.health.database === "ok" ? "✓ Bağlı" : "✕ Bağlanamadı"}</dd>
              </div>
              <div className={`${chip} min-w-0`}>
                <dt className="shrink-0 text-white/80">Model sürümü</dt>
                <dd className="num break-all font-medium text-white">{state.health.model_version}</dd>
              </div>
            </dl>
            {state.health.is_mock_model && (
              <p className="mt-3 max-w-2xl rounded-lg border border-risk-mid/40 bg-risk-mid-bg px-3 py-2 text-sm text-risk-mid">
                ! Sahte (mock) model yüklü: eğitilmiş model dosyası bulunamadı. Gösterilen olasılıklar gerçek değildir.
              </p>
            )}
          </>
        )}
      </div>
    </section>
  );
}
