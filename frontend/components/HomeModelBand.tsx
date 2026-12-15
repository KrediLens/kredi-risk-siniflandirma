"use client";

import Link from "next/link";
import type { TestResults } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";

const fmt = (n: number, d: number) => n.toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d });

/**
 * Ana sayfadaki koyu bant: modelin 2015 test kümesindeki üç ana sonucu (GET /models/test-results) ve
 * sınırlılıklara bağlantı. Sayılar dosyadan gelir; sonuçlar sunulamıyorsa yalnızca metin ve bağlantı kalır.
 */
export default function HomeModelBand() {
  const { data } = useApiData<TestResults>("/models/test-results");
  const h = data?.hypotheses;
  const stats: { value: string; label: string; note: string }[] = [];
  if (h?.H3)
    stats.push({
      value: fmt(h.H3.roc_auc, 3),
      label: "Ayırt etme gücü (ROC-AUC)",
      note: `Hedef ${fmt(h.H3.target, 2)}: ${h.H3.met ? "karşılandı" : "karşılanmadı"}`,
    });
  if (h?.H4?.roc_auc_diff)
    stats.push({
      value: `${h.H4.roc_auc_diff.diff > 0 ? "+" : "−"}${fmt(Math.abs(h.H4.roc_auc_diff.diff), 3)}`,
      label: "Kurum notuna göre fark",
      note: h.H4.supported ? "Model kurumun notunu geçiyor" : "Fark doğrulanmadı",
    });
  if (h?.H5)
    stats.push({
      value: `${fmt(h.H5.ratio, 1)} kat`,
      label: "Yüksek / Düşük batık oranı",
      note: `Ölçüt en az ${fmt(h.H5.required, 0)} kat: ${h.H5.met ? "sağlandı" : "sağlanmadı"}`,
    });

  return (
    <section aria-labelledby="model-bant-baslik" className="hero-band rounded-2xl p-6 sm:p-8">
      <div className="relative z-10">
        <h2 id="model-bant-baslik" className="text-[17px] font-semibold tracking-tight text-white">
          Model bir bakışta
        </h2>
        <p className="mt-1 max-w-2xl text-sm text-white/85">
          {data?.n
            ? `Modelin eğitimde hiç görmediği ${data.n.toLocaleString("tr-TR")} kredilik 2015 test kümesindeki sonuçları.`
            : "Sonuç bir risk değerlendirmesidir; onay ya da red kararı değildir."}
        </p>
        {stats.length > 0 && (
          <dl className="mt-6 grid gap-4 sm:grid-cols-3">
            {stats.map((s) => (
              <div key={s.label} className="rounded-xl border border-white/15 bg-white/10 p-4">
                <dt className="text-xs text-white/85">{s.label}</dt>
                <dd className="num mt-1 text-3xl font-semibold text-white">{s.value}</dd>
                <dd className="mt-1 text-xs text-white/85">{s.note}</dd>
              </div>
            ))}
          </dl>
        )}
        <p className="mt-6 text-sm text-white/85">
          Sonuç bir risk değerlendirmesidir; model her başvuruda aynı güvenilirlikte değildir.{" "}
          <Link href="/modeller#sinirliliklar" className="font-medium text-white underline underline-offset-4">
            Modelin amaçlanan kullanımı ve sınırlılıkları
          </Link>
        </p>
      </div>
    </section>
  );
}
