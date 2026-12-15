import { formatPercent } from "@/lib/format";
import type { Explanation, ExplanationFactor } from "@/lib/types";
import { buildWaterfall, type WaterfallStep } from "@/lib/waterfall";
import { CardHeader } from "./PageHero";

/** Önce gösterilen etken sayısı; kalanı "tüm etkenler" altında açılır. */
const TOP_FACTORS = 5;

/**
 * FICO tek puan olarak gönderildiği için arka uç aralığı "692–692" biçiminde yazar; iki ucu aynı olan
 * aralık tek sayı olarak gösterilir.
 */
function tidy(text: string): string {
  return text.replace(/(\d+)–\1(?!\d)/g, "$1");
}

/** Olasılık farkı, yüzde puan olarak: "+1,3 puan". */
function points(delta: number): string {
  const v = Math.abs(delta * 100).toLocaleString("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
  return `${delta >= 0 ? "+" : "−"}${v} puan`;
}

function Direction({ increases }: { increases: boolean }) {
  return (
    <span className={`block text-xs font-medium ${increases ? "text-risk-high" : "text-risk-low"}`}>
      <span aria-hidden="true">{increases ? "▲ " : "▼ "}</span>
      {increases ? "Riski artırıyor" : "Riski azaltıyor"}
    </span>
  );
}

function FactorRow({ factor, maxAbs }: { factor: ExplanationFactor; maxAbs: number }) {
  const increases = factor.direction === "increases_risk";
  // Çubuk yalnızca yönü ve göreli büyüklüğü verir. Katkı log-odds birimindedir; yüzde değildir ve sayı olarak yazılmaz.
  const width = maxAbs > 0 ? Math.max((Math.abs(factor.contribution) / maxAbs) * 100, 2) : 0;
  return (
    <li className="grid grid-cols-1 gap-x-6 gap-y-1 py-2.5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] sm:items-center">
      <div className="text-sm">
        <span className="font-medium">{factor.label}</span>
        {" "}
        <span className="whitespace-nowrap text-muted">· {tidy(factor.value)}</span>
        <Direction increases={increases} />
      </div>
      {/* Ortadaki çizgi sıfırdır: azaltan etkenler sola, artıranlar sağa uzar. */}
      <div aria-hidden="true" className="relative h-2.5 rounded-full bg-soft">
        <div className="absolute -inset-y-1 left-1/2 w-px bg-muted/60" />
        <div
          className={`absolute inset-y-0 ${increases ? "left-1/2 rounded-r-full bg-[#d02f2f]/75" : "right-1/2 rounded-l-full bg-[#1f8a4c]/75"}`}
          style={{ width: `${width / 2}%` }}
        />
      </div>
    </li>
  );
}

/**
 * Şelale: taban olasılıktan başlar, her etken olasılığı bir miktar artırır ya da azaltır, son satır modelin
 * olasılığıdır. Çubuklar ortak bir olasılık ekseninde; her satırda değişim puan olarak yazılır.
 */
function Waterfall({ steps, base, probability }: { steps: WaterfallStep[]; base: number; probability: number }) {
  const values = [base, probability, ...steps.flatMap((s) => [s.from, s.to])];
  // Kenar payı adımların kapladığı aralığa göre: sabit bir pay küçük değişimlerde çubukları ortada sıkıştırıyordu.
  const span = Math.max(...values) - Math.min(...values);
  const pad = Math.max(span * 0.06, 0.002);
  const lo = Math.max(0, Math.min(...values) - pad);
  const hi = Math.max(...values) + pad;
  const x = (p: number) => ((p - lo) / (hi - lo)) * 100;
  const row = "grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 gap-y-1.5 py-2.5 sm:grid-cols-[minmax(0,19rem)_minmax(0,1fr)_5.5rem] sm:items-center";

  return (
    <div>
      <h3 className="sr-only">Olasılığın adım adım oluşumu</h3>
      <ol className="divide-y divide-line/70">
        <li className={row}>
          <div className="text-sm">
            <span className="font-medium">Başlangıç</span>
            <span className="block text-xs text-muted">Tüm etkenler ortalamadayken</span>
          </div>
          <div aria-hidden="true" className="relative col-span-2 h-6 sm:col-span-1">
            <div className="absolute inset-y-0 w-0.5 -translate-x-1/2 rounded bg-petrol-600" style={{ left: `${x(base)}%` }} />
          </div>
          <span className="num col-start-2 row-start-1 text-right text-sm font-semibold sm:col-start-3">{formatPercent(base)}</span>
        </li>
        {steps.map((s) => {
          const increases = s.to >= s.from;
          const left = x(Math.min(s.from, s.to));
          const width = Math.max(Math.abs(x(s.to) - x(s.from)), 0.6);
          return (
            <li key={s.key} className={row}>
              <div className="min-w-0 text-sm">
                <span className="font-medium">{s.label}</span>
                {s.value && (
                  <>
                    {" "}
                    <span className="whitespace-nowrap text-muted">· {tidy(s.value)}</span>
                  </>
                )}
                <Direction increases={increases} />
              </div>
              <div aria-hidden="true" className="relative col-span-2 h-6 sm:col-span-1">
                <div
                  className={`absolute inset-y-1 rounded ${increases ? "bg-[#d02f2f]" : "bg-[#1f8a4c]"}`}
                  style={{ left: `${left}%`, width: `${width}%` }}
                />
              </div>
              <span
                className={`num col-start-2 row-start-1 text-right text-sm font-semibold sm:col-start-3 ${
                  increases ? "text-risk-high" : "text-risk-low"
                }`}
              >
                {points(s.to - s.from)}
              </span>
            </li>
          );
        })}
        <li className={row}>
          <div className="text-sm font-semibold">Bu başvurunun olasılığı</div>
          <div aria-hidden="true" className="relative col-span-2 h-6 sm:col-span-1">
            <div className="absolute inset-y-0 w-0.5 -translate-x-1/2 rounded bg-ink" style={{ left: `${x(probability)}%` }} />
          </div>
          {/* Sayı sayfanın üstünde zaten yazılı; burada tekrar metin olarak yazılmaz (CSS ile gösterilir). */}
          <span
            data-deger={formatPercent(probability)}
            className="num col-start-2 row-start-1 text-right text-sm font-semibold after:content-[attr(data-deger)] sm:col-start-3"
          />
        </li>
      </ol>
    </div>
  );
}

export default function ExplanationSection({
  explanation,
  probability,
}: {
  explanation: Explanation | null;
  /** Modelin olasılığı; verilirse ve taban olasılık biliniyorsa şelale çizilir. */
  probability?: number;
}) {
  return (
    <section aria-labelledby="gerekce-baslik" className="card p-6 sm:p-7">
      <CardHeader
        id="gerekce-baslik"
        title="Sonucun gerekçesi"
        description="Olasılık, modelin başlangıç değerinden başlayıp her etkenle artıp azalarak oluşur."
      />
      {!explanation || explanation.factors.length === 0 ? (
        <p className="mt-4 text-sm text-muted">
          Bu tahmin için gerekçe üretilemedi. Risk grubu ve olasılık bundan etkilenmez.
        </p>
      ) : (
        <ExplanationBody explanation={explanation} probability={probability} />
      )}
    </section>
  );
}

function ExplanationBody({ explanation, probability }: { explanation: Explanation; probability?: number }) {
  const maxAbs = Math.max(...explanation.factors.map((f) => Math.abs(f.contribution)));
  const top = explanation.factors.slice(0, TOP_FACTORS);
  const rest = explanation.factors.slice(TOP_FACTORS);
  const steps = probability === undefined ? null : buildWaterfall(explanation, probability, TOP_FACTORS);

  return (
    <>
      {explanation.summary.length > 0 && (
        <ol className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
          {explanation.summary.map((sentence, i) => (
            <li key={sentence} className="flex gap-3 rounded-lg bg-soft px-3.5 py-2.5">
              <span className="num font-semibold text-petrol-600">{i + 1}.</span>
              <span>{tidy(sentence)}</span>
            </li>
          ))}
        </ol>
      )}

      {steps && probability !== undefined ? (
        <div className="mt-6">
          <Waterfall steps={steps} base={explanation.base_probability as number} probability={probability} />
          <p className="mt-2 text-xs text-muted">
            Puanlar olasılıktaki değişimdir; etkenler bu sırayla eklendiğinde geçerlidir. Toplamları başlangıçtan bu
            başvurunun olasılığına ulaşır.
          </p>
        </div>
      ) : (
        <>
          <h3 className="mt-6 text-sm font-semibold">Etkenlerin yönü ve göreli büyüklüğü</h3>
          <p className="mt-1 text-xs text-muted">
            Çubuk uzunluğu etkenleri birbiriyle karşılaştırmak içindir; yüzde ya da olasılık değildir. Sola uzanan
            çubuk riski azaltan, sağa uzanan riski artıran etkendir.
          </p>
          <ul className="mt-2 divide-y divide-line/70">
            {top.map((f) => (
              <FactorRow key={f.feature} factor={f} maxAbs={maxAbs} />
            ))}
          </ul>
        </>
      )}

      {rest.length > 0 && (
        <details className="mt-3 border-t border-line/70 print:hidden">
          <summary className="cursor-pointer text-sm font-medium text-brand">Diğer {rest.length} etkeni göster</summary>
          <p className="text-xs text-muted">Çubuklar yönü ve göreli büyüklüğü gösterir.</p>
          <ul className="mt-1 divide-y divide-line/70">
            {rest.map((f) => (
              <FactorRow key={f.feature} factor={f} maxAbs={maxAbs} />
            ))}
          </ul>
        </details>
      )}
      {/* Yazdırmada kapalı bölüm açılamaz; kalan etkenler ayrıca basılır. */}
      {rest.length > 0 && (
        <ul className="hidden divide-y divide-line/70 border-t border-line/70 print:block">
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
