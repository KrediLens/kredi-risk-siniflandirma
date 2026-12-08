"""KrediLens arka uç — tek biçimli hata yanıtları.

Bütün hata yanıtları aynı gövdeyle döner:

    {"detail": <ileti ya da alan hataları listesi>, "request_id": "<istek numarası>"}

- `detail` FastAPI'nin alışılmış biçimidir: metin (404, 503, 500 vb.) ya da alan hataları listesi
  (422; her öğe {"loc": [...], "msg": "...", "type": "..."}). Ön yüz (frontend/lib/api.ts) bu alanı okur;
  biçim değişmedi, yalnızca `request_id` eklendi.
- `request_id`, yanıtın `X-Request-ID` başlığıyla aynıdır ve günlükteki satırları bulmayı sağlar.

İstemci hataları (4xx) günlüğe WARNING, sunucu hataları (5xx) ERROR olarak, istek numarasıyla yazılır.
Beklenmeyen hatalar (500) main.py'deki istek numarası ara katmanında yakalanır ve aynı gövdeyle döner.
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("kredilens.api")


def request_id_of(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


def error_response(request: Request, status_code: int, detail: Any,
                   headers: dict[str, str] | None = None, log_error: bool = True) -> JSONResponse:
    """Tek biçimli hata yanıtı üretir ve hatayı istek numarasıyla günlüğe yazar.
    log_error=False: hata çağıran yerde zaten (ör. yığın iziyle) günlüğe yazılmıştır."""
    rid = request_id_of(request)
    if log_error:
        level = logging.ERROR if status_code >= 500 else logging.WARNING
        summary = detail if isinstance(detail, str) else f"{len(detail)} alan hatası" if isinstance(detail, list) else detail
        log.log(level, "request_id=%s path=%s status=%s hata=%s", rid, request.url.path, status_code, summary)
    response = JSONResponse(status_code=status_code,
                            content=jsonable_encoder({"detail": detail, "request_id": rid}),
                            headers=headers)
    if rid:
        response.headers["X-Request-ID"] = rid
    return response


def field_error(field: str, msg: str) -> list[dict[str, Any]]:
    """Gövdedeki tek bir alana ait 422 hatası; Pydantic'in alan hatalarıyla aynı biçimdedir,
    böylece ön yüz iletiyi ilgili form alanının altında gösterebilir."""
    return [{"loc": ["body", field], "msg": msg, "type": "value_error"}]


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        # Uygulamanın attığı HTTPException'lar ile Starlette'in kendi 404 (bilinmeyen yol) ve 405 yanıtları
        return error_response(request, exc.status_code, exc.detail, getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        # Pydantic hataları "input" (gönderilen değer) ve "ctx" de taşır; ilki gövdeyi geri yansıtır,
        # ikincisi her zaman JSON'a çevrilemez. Yanıtta yalnızca loc, msg ve type kalır.
        errors = [{k: e[k] for k in ("loc", "msg", "type") if k in e} for e in exc.errors()]
        return error_response(request, 422, errors)
