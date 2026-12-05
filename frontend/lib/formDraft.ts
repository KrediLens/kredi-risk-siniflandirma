/**
 * Başvuru formundaki değerlerin tarayıcı oturumunda saklanması.
 *
 * Sonuç sayfasından geri dönüldüğünde ya da sayfa yenilendiğinde girilen değerler kaybolmasın diye
 * tutulur. Yalnızca bu sekmede yaşar; sekme kapanınca silinir. Sunucuya gönderilmez.
 */
import { EMPTY_FORM, type FormValues } from "./applicationForm";

const KEY = "kredilens:basvuru-taslak";
const VERSION_KEY = "kredilens:basvuru-taslak-surum";
const CLEARED_EVENT = "kredilens:taslak-silindi";

/**
 * Taslak her silindiğinde ya da dışarıdan değiştirildiğinde artan sürüm. Next.js önceki sayfayı durumuyla birlikte bellekte tutabildiği için
 * form, yalnızca ilk açılışta değil sürüm değiştiğinde de (ör. sonuç sayfasındaki "Yeni başvuru") yeniden kurulur.
 */
export function readDraftVersion(): string {
  try {
    return sessionStorage.getItem(VERSION_KEY) ?? "0";
  } catch {
    return "0";
  }
}

export function subscribeDraftVersion(onChange: () => void): () => void {
  window.addEventListener(CLEARED_EVENT, onChange);
  return () => window.removeEventListener(CLEARED_EVENT, onChange);
}

export function readDraftRaw(): string | null {
  try {
    return sessionStorage.getItem(KEY);
  } catch {
    return null;
  }
}

/** Saklanan metni form değerlerine çevirir; bilinmeyen alanları atar, eksikleri boş bırakır. */
export function parseDraft(raw: string | null): FormValues {
  if (!raw) return EMPTY_FORM;
  try {
    const parsed = JSON.parse(raw) as Record<string, unknown>;
    const values: Record<string, string> = { ...EMPTY_FORM };
    for (const field of Object.keys(EMPTY_FORM)) {
      if (typeof parsed?.[field] === "string") values[field] = parsed[field] as string;
    }
    return values as unknown as FormValues;
  } catch {
    return EMPTY_FORM;
  }
}

export function saveDraft(values: FormValues): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(values));
  } catch {
    // Depolama kapalıysa değerler yalnızca sayfa açıkken korunur.
  }
}

/** Sürümü artırır: açık (ya da bellekte tutulan) form, taslağın güncel hâliyle yeniden kurulur. */
function bumpVersion(): void {
  sessionStorage.setItem(VERSION_KEY, String(Number(readDraftVersion()) + 1));
  window.dispatchEvent(new Event(CLEARED_EVENT));
}

export function clearDraft(): void {
  try {
    sessionStorage.removeItem(KEY);
    bumpVersion();
  } catch {
    // yok sayılır
  }
}

/** Taslağı verilen değerlerle değiştirir ve formu yeniden kurar (kayıtlı bir başvuruyu düzenlemek için). */
export function replaceDraft(values: FormValues): void {
  try {
    sessionStorage.setItem(KEY, JSON.stringify(values));
    bumpVersion();
  } catch {
    // yok sayılır
  }
}
