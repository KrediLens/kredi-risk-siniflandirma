/**
 * Arka uç vekili: /api/<yol> isteğini API_INTERNAL_URL/<yol> adresine iletir.
 *
 * Adres istek anında ortam değişkeninden okunur; aynı imaj farklı ortamlarda yeniden derlenmeden
 * çalışır. Yalnızca ön yüzün kullandığı uç noktalar iletilir.
 */
const ALLOWED_ROOTS = new Set(["health", "predict", "stats", "models", "applications"]);

function backendBase(): string {
  return (process.env.API_INTERNAL_URL ?? "http://localhost:8000").replace(/\/+$/, "");
}

async function forward(request: Request, ctx: RouteContext<"/api/[...path]">): Promise<Response> {
  const { path } = await ctx.params;
  if (!ALLOWED_ROOTS.has(path[0])) {
    return Response.json({ detail: "Bilinmeyen uç nokta." }, { status: 404 });
  }

  const target = `${backendBase()}/${path.map(encodeURIComponent).join("/")}${new URL(request.url).search}`;
  const headers = new Headers({ Accept: "application/json" });
  const contentType = request.headers.get("content-type");
  if (contentType) headers.set("Content-Type", contentType);
  const requestId = request.headers.get("x-request-id");
  if (requestId) headers.set("X-Request-ID", requestId);

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body: request.method === "GET" ? undefined : await request.text(),
      cache: "no-store",
    });
  } catch {
    return Response.json(
      { detail: "Arka uç servisine ulaşılamadı. Servisin çalıştığını denetleyin." },
      { status: 502 },
    );
  }

  const out = new Headers({
    "Content-Type": upstream.headers.get("content-type") ?? "application/json",
    "Cache-Control": "no-store",
  });
  const upstreamId = upstream.headers.get("x-request-id");
  if (upstreamId) out.set("X-Request-ID", upstreamId);
  return new Response(await upstream.text(), { status: upstream.status, headers: out });
}

export const GET = forward;
export const POST = forward;
