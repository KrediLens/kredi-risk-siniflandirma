/** Ortak düğme ve bağlantı biçimleri. Hepsi en az 44 piksel yüksekliğindedir (dokunma hedefi). */
const base = "inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 text-sm transition-colors";

/** Açık zeminde birincil eylem. */
export const btnPrimary = `${base} bg-brand font-semibold text-white hover:bg-brand-dark`;
/** Açık zeminde ikincil eylem. */
export const btnSecondary = `${base} border border-line bg-surface font-medium text-ink hover:bg-soft`;
/** Koyu (petrol) bantta ikincil eylem. */
export const btnGhostDark = `${base} border border-white/30 bg-white/5 font-medium text-white hover:bg-white/15`;
/** Koyu bantta birincil eylem. */
export const btnSolidDark = `${base} bg-white font-semibold text-petrol-700 hover:bg-soft`;
