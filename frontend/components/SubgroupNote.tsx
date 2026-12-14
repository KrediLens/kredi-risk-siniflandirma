import Link from "next/link";

/**
 * Modelin daha zayıf kaldığı alt gruptaki başvurular için not.
 * Sayılar model ekibinin alt grup analizinden (2014 doğrulama verisi) alınmıştır; arka uç bu analizi sunmadığı
 * için burada sabittir. Kaynak: docs/model_karti.md Bölüm 10.3 madde 3, reports/tables/subgroup.csv.
 * Model dosyası değişirse (yeni dondurma) bu sayılar da yeniden okunmalıdır.
 */
const NOTES: Record<string, { title: string; body: string }> = {
  small_business: {
    title: "Küçük işletme kredilerinde model daha az güvenilir",
    body:
      "2014 doğrulama verisinde bu amaçla verilen 1.634 kredide modelin ayırt etme gücü geneldekinden düşüktür " +
      "(ROC-AUC 0,597) ve Yüksek risk grubunun batık oranı Düşük grubun 3 katına ulaşmamıştır (2,3 kat). " +
      "Bu başvurunun risk grubu daha temkinli okunmalıdır.",
  },
};

export default function SubgroupNote({ purpose }: { purpose: string }) {
  const note = NOTES[purpose];
  if (!note) return null;
  return (
    <div role="note" data-testid="alt-grup-notu" className="rounded-lg border border-risk-mid/50 bg-risk-mid-bg px-4 py-3 text-sm text-risk-mid">
      <p className="font-semibold">{note.title}</p>
      <p className="mt-1">
        {note.body}{" "}
        <Link href="/modeller#sinirliliklar" className="font-medium underline">
          Modelin sınırlılıkları
        </Link>
      </p>
    </div>
  );
}
