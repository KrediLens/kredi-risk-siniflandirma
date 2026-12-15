import Link from "next/link";

const STEPS = [
  {
    title: "Başvuruyu girin",
    text: "Yalnızca başvuru anında bilinen bilgiler girilir: tutar, gelir, kredi geçmişi.",
    href: "/basvuru",
    link: "Yeni başvuru",
    icon: <path d="M6 3.5h8l4 4V20.5H6zM9 11h6M9 14.5h6M14 3.5v4h4" />,
  },
  {
    title: "Risk grubunu ve gerekçeyi görün",
    text: "Olasılık iki eşikle Düşük, Orta ya da Yüksek gruba yerleşir; en etkili üç etken Türkçe açıklanır.",
    href: "/gecmis",
    link: "Başvuru geçmişi",
    icon: <path d="M4 19.5h16M7 16v-5M12 16V6M17 16v-8" />,
  },
  {
    title: "Senaryoyu deneyin",
    text: "Değerleri değiştirip sonucun nasıl değiştiğine bakın; simülatör hiçbir şey kaydetmez.",
    href: "/simulator",
    link: "Simülatör",
    icon: <path d="M4 7h16M4 12h16M4 17h16M9 5v4M15 10v4M7 15v4" />,
  },
];

/** Ana sayfadaki üç adımlık kullanım özeti. Simgeler süstür. */
export default function HomeSteps() {
  return (
    <section aria-labelledby="adim-baslik">
      <h2 id="adim-baslik" className="text-[17px] font-semibold tracking-tight">
        Üç adımda değerlendirme
      </h2>
      <ol className="mt-4 grid gap-4 md:grid-cols-3">
        {STEPS.map((s, i) => (
          <li key={s.href} className="card flex flex-col p-6">
            <div className="flex items-center gap-3">
              <span className="grid size-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-petrol-700 to-petrol-500 text-white">
                <svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
                  {s.icon}
                </svg>
              </span>
              <span className="num text-xs font-semibold text-petrol-600">ADIM {i + 1}</span>
            </div>
            <h3 className="mt-4 font-semibold">{s.title}</h3>
            <p className="mt-1.5 flex-1 text-sm text-muted">{s.text}</p>
            <Link href={s.href} className="mt-2 inline-flex min-h-11 items-center gap-1.5 self-start text-sm font-medium text-brand hover:underline">
              {s.link}
              <span aria-hidden="true">→</span>
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}
