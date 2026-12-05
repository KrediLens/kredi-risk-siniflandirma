"use client";

import { useCallback, useEffect, useState } from "react";
import { apiFetch, ApiError } from "./api";

interface Settled<T> {
  id: string;
  data?: T;
  error?: ApiError;
}

/**
 * Bir GET uç noktasını okur. path değişince ya da reload çağrılınca yeniden ister.
 * Yeni istek sürerken önceki veri ekranda kalır (loading doğru, data eski); böylece süzgeç
 * değişiminde içerik kaybolup geri gelmez. path null ise istek atılmaz.
 */
export function useApiData<T>(path: string | null) {
  const [nonce, setNonce] = useState(0);
  const [settled, setSettled] = useState<Settled<T> | null>(null);
  const id = path === null ? null : `${path}#${nonce}`;

  useEffect(() => {
    if (path === null || id === null) return;
    let cancelled = false;
    apiFetch<T>(path)
      .then((data) => !cancelled && setSettled({ id, data }))
      .catch((e: unknown) => {
        if (cancelled) return;
        const error = e instanceof ApiError ? e : new ApiError("Beklenmeyen bir hata oluştu.", 0, null);
        setSettled({ id, error });
      });
    return () => {
      cancelled = true;
    };
  }, [path, id]);

  const reload = useCallback(() => setNonce((n) => n + 1), []);
  const loading = id !== null && settled?.id !== id;
  return {
    loading,
    data: settled?.data,
    // Hata yalnızca son isteğe aitse gösterilir.
    error: !loading ? settled?.error : undefined,
    reload,
  };
}
