import Link from "next/link";

export interface Crumb {
  href: string;
  label: string;
}

/**
 * Sayfanın üst bandı: konum, başlık, kısa açıklama, eylemler ve isteğe bağlı olarak sayfanın ana sonucu.
 * Altındaki içerik (PageBody) bandın alt kenarına biner. Yazdırmada beyaz zemine döner.
 */
export function PageHero({
  crumbs,
  title,
  description,
  actions,
  children,
}: {
  crumbs?: Crumb[];
  title: React.ReactNode;
  description?: React.ReactNode;
  actions?: React.ReactNode;
  children?: React.ReactNode;
}) {
  return (
    <div className="hero-band -mx-4 -mt-8 px-4 pb-20 pt-7 sm:-mx-8 sm:px-8 lg:-mx-10 lg:px-10 print:m-0 print:p-0 print:pb-4">
      <div className="relative z-10">
        {crumbs && crumbs.length > 0 && (
          <nav aria-label="Konum" className="-mt-2.5 mb-0 text-sm print:hidden">
            <ol className="flex flex-wrap items-center gap-1.5 text-white/80">
              {crumbs.map((c) => (
                <li key={c.href} className="flex items-center gap-1.5">
                  <Link href={c.href} className="inline-flex min-h-11 items-center underline-offset-4 hover:text-white hover:underline">
                    {c.label}
                  </Link>
                  <span aria-hidden="true">/</span>
                </li>
              ))}
            </ol>
          </nav>
        )}
        <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
          <div className="min-w-0 max-w-3xl">
            <h1 className="text-[1.75rem] font-semibold leading-tight tracking-tight sm:text-[2rem]">{title}</h1>
            {description && <div className="mt-2 text-[15px] leading-relaxed text-white/85 print:text-muted">{description}</div>}
          </div>
          {actions && <div className="flex flex-wrap gap-2.5 print:hidden">{actions}</div>}
        </div>
        {children && <div className="mt-7">{children}</div>}
      </div>
    </div>
  );
}

/** Bandın altındaki içerik; bandın alt kenarına biner. */
export function PageBody({ children }: { children: React.ReactNode }) {
  return <div className="relative z-10 -mt-14 space-y-6 print:mt-4">{children}</div>;
}

/** İçerik kartının başlığı ve kısa açıklaması. */
export function CardHeader({
  id,
  title,
  description,
  aside,
}: {
  id: string;
  title: string;
  description?: React.ReactNode;
  aside?: React.ReactNode;
}) {
  return (
    <div className="flex items-start justify-between gap-3">
      <div className="min-w-0">
        <h2 id={id} className="text-[17px] font-semibold tracking-tight text-ink">
          {title}
        </h2>
        {description && <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>}
      </div>
      {/* Bağlantının dokunma alanı 44 px; başlık satırıyla hizalansın diye dikeyde taşması geri alınır. */}
      {aside && <div className="-my-2.5 shrink-0">{aside}</div>}
    </div>
  );
}
