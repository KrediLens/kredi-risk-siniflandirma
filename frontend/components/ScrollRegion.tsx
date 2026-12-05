/**
 * Dar ekranda yatay kayan içerik (geniş tablolar). Klavyeyle kaydırılabilmesi için odaklanabilir bir
 * bölgedir ve ekran okuyucuya adıyla duyurulur.
 */
export default function ScrollRegion({ label, className = "", children }: { label: string; className?: string; children: React.ReactNode }) {
  return (
    <div role="region" aria-label={label} tabIndex={0} className={`overflow-x-auto ${className}`}>
      {children}
    </div>
  );
}
