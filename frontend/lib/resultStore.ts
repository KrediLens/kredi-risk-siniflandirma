/**
 * Tahmin sonucunun tarayıcı oturumunda saklanması.
 *
 * Arka uçta kayıtlı bir tahmini numarasıyla geri getiren uç nokta henüz yok; sonuç sayfası bu yüzden
 * /predict yanıtını ve gönderilen başvuruyu sessionStorage'dan okur. Sekme kapanınca kayıt silinir.
 */
import type { LoanApplication, PredictionResponse } from "./types";

export interface StoredResult {
  application: LoanApplication;
  result: PredictionResponse;
}

const key = (id: string | number) => `kredilens:sonuc:${id}`;

export function saveResult(entry: StoredResult): void {
  try {
    sessionStorage.setItem(key(entry.result.prediction_id), JSON.stringify(entry));
  } catch {
    // Depolama kapalıysa sonuç sayfası "bulunamadı" durumunu gösterir.
  }
}

/** Ham JSON metnini döndürür (useSyncExternalStore için kararlı değer). */
export function readResultRaw(id: string): string | null {
  try {
    return sessionStorage.getItem(key(id));
  } catch {
    return null;
  }
}

export function parseResult(raw: string | null): StoredResult | null {
  if (!raw) return null;
  try {
    const parsed = JSON.parse(raw) as StoredResult;
    return parsed?.result && parsed?.application ? parsed : null;
  } catch {
    return null;
  }
}
