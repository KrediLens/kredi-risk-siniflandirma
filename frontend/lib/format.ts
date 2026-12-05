/** Sayı ve tarih biçimleri (Türkçe yerel ayar). */
const percent1 = new Intl.NumberFormat("tr-TR", { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 });
const integer = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 });
const dateTime = new Intl.DateTimeFormat("tr-TR", { dateStyle: "long", timeStyle: "short" });
const dateOnly = new Intl.DateTimeFormat("tr-TR", { dateStyle: "long" });

/** 0–1 arası oranı "%12,3" biçiminde yazar. */
export const formatPercent = (ratio: number) => percent1.format(ratio);
export const formatInteger = (n: number) => integer.format(n);
export const formatDecimal = (n: number) => decimal.format(n);
export const formatDollar = (n: number) => `${integer.format(n)} $`;
export const formatDateTime = (iso: string) => dateTime.format(new Date(iso));
/** YYYY-AA-GG biçimindeki günü saat dilimi kaydırmadan yazar. */
export const formatDay = (day: string) => dateOnly.format(new Date(`${day}T12:00:00`));
