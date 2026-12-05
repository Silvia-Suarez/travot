"""Uniform error body: {"error": {"code": "snake_case", "message": "texto en español"}}."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger(__name__)

_DEFAULTS: dict[int, tuple[str, str]] = {
    400: ("bad_request", "La solicitud no es válida."),
    404: ("not_found", "No encontramos lo que buscas."),
    405: ("method_not_allowed", "Método no permitido."),
    409: ("conflict", "La operación no es posible en el estado actual."),
    422: ("validation_error", "Los datos enviados no son válidos."),
    429: ("rate_limited", "Demasiadas solicitudes. Intenta de nuevo más tarde."),
    500: ("internal_error", "Ocurrió un error inesperado. Intenta de nuevo."),
}


class APIError(Exception):
    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers


def error_body(code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message}}


def _resp(status: int, code: str, message: str, headers: dict | None = None) -> JSONResponse:
    return JSONResponse(error_body(code, message), status_code=status, headers=headers)


_FIELD_NAMES = {
    "origin": "origen",
    "currency": "moneda",
    "budget_total": "presupuesto",
    "spending": "nivel de gasto",
    "dates": "fechas",
    "destination": "destino",
    "travelers": "viajeros",
    "lodging_types": "tipo de hospedaje",
    "travel_styles": "estilo de viaje",
    "meals": "comidas",
    "message": "mensaje",
    "option_id": "opción",
    "q": "búsqueda",
}


def _validation_message(exc: RequestValidationError) -> str:
    fields: list[str] = []
    for err in exc.errors():
        loc = [str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path")]
        name = next((_FIELD_NAMES[p] for p in loc if p in _FIELD_NAMES), None)
        if name and name not in fields:
            fields.append(name)
    if not fields:
        return _DEFAULTS[422][1]
    return f"Revisa estos campos: {', '.join(fields)}."


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(APIError)
    async def _api_error(_: Request, exc: APIError) -> JSONResponse:
        return _resp(exc.status_code, exc.code, exc.message, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        return _resp(422, "validation_error", _validation_message(exc))

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code, message = _DEFAULTS.get(exc.status_code, ("error", "Ocurrió un error."))
        return _resp(exc.status_code, code, message, getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return _resp(500, *_DEFAULTS[500])
