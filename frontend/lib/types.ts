/** Arka uç yanıt türleri (backend/app/schemas.py ile aynı alan adları). */

export interface HealthResponse {
  status: "ok" | "degraded";
  database: "ok" | "error";
  model_version: string;
  is_mock_model: boolean;
}
