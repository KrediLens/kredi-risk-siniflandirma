import type { InputWarning } from "@/lib/types";

/**
 * Arka ucun girdi denetimi (input_warnings): eğitim verisinin olağan aralığı dışındaki değerler. Uyarı tahmini
 * engellemez. Üç durum vardır: uyarı var; denetim yapıldı ve uyarı yok; denetim yapılamadı
 * (input_warnings_checked: false, aralık tablosu yüklenememiş). Son durumda "hepsi olağan" denmez.
 */
export default function InputWarnings({ warnings, checked }: { warnings: InputWarning[]; checked?: boolean }) {
  if (warnings.length > 0) {
    return (
      <ul className="mt-2 space-y-2">
        {warnings.map((w) => (
          <li key={w.field} className="rounded-lg border border-risk-mid/30 bg-risk-mid-bg px-3.5 py-2.5 text-sm text-[#7a4203]">
            <span aria-hidden="true" className="font-semibold">! </span>
            {w.message}
          </li>
        ))}
      </ul>
    );
  }
  if (checked === false) {
    return (
      <p className="mt-2 rounded-lg border border-line bg-soft px-3.5 py-2.5 text-sm">
        <span aria-hidden="true" className="font-semibold">? </span>
        Girdi denetimi yapılamadı: olağan aralık tablosu yüklenemedi. Girdilerin eğitim verisindeki aralıkta olup
        olmadığı bilinmiyor.
      </p>
    );
  }
  return (
    <p className="mt-1 text-sm text-muted">
      <span aria-hidden="true" className="text-risk-low">✓ </span>
      Tüm girdiler eğitim verisindeki olağan aralıkta.
    </p>
  );
}
