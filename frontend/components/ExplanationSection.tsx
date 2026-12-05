import type { Explanation, ExplanationFactor } from "@/lib/types";

/** Önce gösterilen etken sayısı; kalanı "tüm etkenler" altında açılır. */
const TOP_FACTORS = 5;

/**
 * FICO tek puan olarak gönderildiği için arka uç aralığı "692–692" biçiminde yazar; iki ucu aynı olan
 * aralık tek sayı olarak gösterilir.
 */
function tidy(text: string): string {
  return text.replace(/(\d+)–\1(?!\d)/g, "$1");
}

function FactorRow({ factor, maxAbs }: { factor: ExplanationFactor; maxAbs: number }) {
  const increases = factor.direction === "increases_risk";
  // Çubuk yalnızca yönü ve göreli büyüklüğü verir. Katkı log-odds birimindedir; yüzde değildir ve sayı olarak yazılmaz.
  const width = maxAbs > 0 ? Math.max((Math.abs(factor.contribution) / maxAbs) * 100, 2) : 0;
  return (
    <li className="grid grid-cols-1 gap-x-4 gap-y-1 py-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] sm:items-center">
      <div className="text-sm">
        <span className="font-medium">{factor.label}</span>
        <span className="text-muted"> · {tidy(factor.value)}</span>
        <span className={`block text-xs font-medium ${increases ? "text-risk-high" : "text-risk-low"}`}>
          <span aria-hidden="true">{increases ? "▲ " : "▼ "}</span>
          {increases ? "Riski artırıyor" : "Riski azaltıyor"}
        </span>
      </div>
      {/* Ortadaki çizgi sıfırdır: azaltan etkenler sola, artıranlar sağa uzar. */}
      <div aria-hidden="true" className="relative h-3 rounded bg-canvas">
        <div className="absolute inset-y-0 left-1/2 w-px bg-muted" />
        <div
          className={`absolute inset-y-0 ${increases ? "left-1/2 rounded-r bg-red-300" : "right-1/2 rounded-l bg-green-300"}`}
          style={{ width: `${width / 2}%` }}
        />
      </div>
    </li>
  );
}

export default function ExplanationSection({ explanation }: { explanation: Explanation | null }) {
  return (
    <section aria-labelledby="gerekce-baslik" className="rounded-lg border border-line bg-surface p-6">
      <h2 id="gerekce-baslik" className="text-base font-semibold">
        Sonucun gerekçesi
      </h2>

      {!explanation || explanation.factors.length === 0 ? (
        <p className="mt-3 text-sm text-muted">
          Bu tahmin için gerekçe üretilemedi. Risk grubu ve olasılık bundan etkilenmez.
        </p>
      ) : (
        <ExplanationBody explanation={explanation} />
      )}
    </section>
  );
}

function ExplanationBody({ explanation }: { explanation: Explanation }) {
  const maxAbs = Math.max(...explanation.factors.map((f) => Math.abs(f.contribution)));
  const top = explanation.factors.slice(0, TOP_FACTORS);
  const rest = explanation.factors.slice(TOP_FACTORS);

  return (
    <>
      {explanation.summary.length > 0 && (
        <ol className="mt-3 list-decimal space-y-1 pl-5 text-sm">
          {explanation.summary.map((sentence) => (
            <li key={sentence}>{tidy(sentence)}</li>
          ))}
        </ol>
      )}

      <h3 className="mt-6 text-sm font-semibold">Etkenlerin yönü ve göreli büyüklüğü</h3>
      <p className="mt-1 text-xs text-muted">
        Çubuk uzunluğu etkenleri birbiriyle karşılaştırmak içindir; yüzde ya da olasılık değildir. Sola uzanan
        çubuk riski azaltan, sağa uzanan riski artıran etkendir.
      </p>
      <ul className="mt-2 divide-y divide-line/60">
        {top.map((f) => (
          <FactorRow key={f.feature} factor={f} maxAbs={maxAbs} />
        ))}
      </ul>

      {rest.length > 0 && (
        <details className="mt-2 print:hidden">
          <summary className="cursor-pointer py-1 text-sm font-medium text-brand">
            Diğer {rest.length} etkeni göster
          </summary>
          <ul className="mt-1 divide-y divide-line/60">
            {rest.map((f) => (
              <FactorRow key={f.feature} factor={f} maxAbs={maxAbs} />
            ))}
          </ul>
        </details>
      )}
      {/* Yazdırmada kapalı bölüm açılamaz; kalan etkenler ayrıca basılır. */}
      {rest.length > 0 && (
        <ul className="hidden divide-y divide-line/60 border-t border-line/60 print:block">
          {rest.map((f) => (
            <FactorRow key={f.feature} factor={f} maxAbs={maxAbs} />
          ))}
        </ul>
      )}

      <p className="mt-4 text-xs text-muted">
        Gerekçeler modelin bu başvuru için hesabını açıklar; nedensellik göstermez.
        {explanation.method === "mock_linear" && " Sahte model kullanıldığı için bu gerekçeler gerçek değildir."}
      </p>
    </>
  );
}
