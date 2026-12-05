/**
 * Dar ekranda yatay kayan içerik (geniş tablolar). Klavyeyle kaydırılabilmesi için odaklanabilir bir
 * bölgedir ve ekran okuyucuya adıyla duyurulur. `relative`: içindeki mutlak konumlu öğeler (ör. sr-only
 * metinler) bölgeyle birlikte kırpılır; aksi hâlde bölgenin dışına taşıp bütün sayfayı genişletirler.
 */
export default function ScrollRegion({ label, className = "", children }: { label: string; className?: string; children: React.ReactNode }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className={`relative overflow-x-auto ${className}`}>
      {children}
    </div>
  );
}
