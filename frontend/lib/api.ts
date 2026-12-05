/**
 * KrediLens API istemcisi.
 *
 * Tarayıcı arka uca doğrudan gitmez; aynı kökenli /api/* yoluna istek atar ve Next.js sunucusu
 * isteği arka uca iletir (app/api/[...path]/route.ts). Böylece tarayıcıda CORS gerekmez ve arka ucun
 * adresi yalnızca sunucu tarafında (API_INTERNAL_URL) bilinir.
 */
import type { HealthResponse, LoanApplication, PredictionResponse } from "./types";

const API_BASE = "/api";

/** Arka ucun döndürdüğü ya da bağlantıda oluşan hata. requestId, günlükte aramak için gösterilir. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly requestId: string | null,
    readonly detail?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

/** FastAPI hata gövdesinden ({detail: string | [{loc, msg}]}) okunabilir bir ileti çıkarır. */
function messageFromBody(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    const parts = detail
      .map((d: { loc?: unknown[]; msg?: string }) => {
        const field = Array.isArray(d.loc) ? d.loc.filter((p) => p !== "body").join(".") : "";
        return field ? `${field}: ${d.msg ?? ""}` : (d.msg ?? "");
      })
      .filter(Boolean);
    if (parts.length) return parts.join("; ");
  }
  return `İstek başarısız oldu (HTTP ${status}).`;
}

/** 422 yanıtındaki alan hatalarını {alan: ileti} biçimine çevirir; alanı belli olmayanlar atlanır. */
export function fieldErrorsFrom(error: ApiError): Record<string, string> {
  const detail = (error.detail as { detail?: unknown } | null)?.detail;
  const out: Record<string, string> = {};
  if (!Array.isArray(detail)) return out;
  for (const d of detail as { loc?: unknown[]; msg?: string }[]) {
    const field = Array.isArray(d.loc) ? d.loc.find((p) => p !== "body") : undefined;
    if (typeof field === "string" && d.msg && !(field in out)) out[field] = d.msg;
  }
  return out;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.body ? { "Content-Type": "application/json" } : {}),
        ...init?.headers,
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiError("Sunucuya ulaşılamadı. Bağlantınızı denetleyip yeniden deneyin.", 0, null);
  }

  const requestId = res.headers.get("x-request-id");
  const body: unknown = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(messageFromBody(body, res.status), res.status, requestId, body);
  }
  return body as T;
}

export const api = {
  health: () => apiFetch<HealthResponse>("/health"),
  predict: (application: LoanApplication) =>
    apiFetch<PredictionResponse>("/predict", { method: "POST", body: JSON.stringify(application) }),
  /** Kayıt yazmayan tahmin (simülatör). signal ile önceki istek iptal edilebilir. */
  simulate: (application: LoanApplication, signal?: AbortSignal) =>
    apiFetch<PredictionResponse>("/predict?save=false", { method: "POST", body: JSON.stringify(application), signal }),
};
