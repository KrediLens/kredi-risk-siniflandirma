/** KrediLens işareti: üç risk grubunu temsil eden, uzunlukları artan üç çubuk. Süstür. */
export default function BrandMark({ size = 36 }: { size?: number }) {
  return (
    <span
      aria-hidden="true"
      className="grid shrink-0 place-items-center rounded-[10px] bg-gradient-to-br from-[#1b8597] to-petrol-700 shadow-[inset_0_0_0_1px_rgb(255_255_255/0.12)]"
      style={{ width: size, height: size }}
    >
      <svg width={size * 0.56} height={size * 0.56} viewBox="0 0 20 20">
        <rect x="3" y="4" width="6" height="2.6" rx="1.3" fill="#4cd08a" />
        <rect x="3" y="8.7" width="10" height="2.6" rx="1.3" fill="#fba531" />
        <rect x="3" y="13.4" width="14" height="2.6" rx="1.3" fill="#ff5c5c" />
      </svg>
    </span>
  );
}
