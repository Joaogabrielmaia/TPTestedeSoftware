"""Rotas HTTP e tratamento de erros."""

import logging
import sqlite3
from contextlib import asynccontextmanager
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import FastAPI, Header, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.exceptions import HTTPException
from starlette.routing import Match

from app import database, services
from app.errors import BusinessError
from app.schemas import (
    MAX_ID,
    Appointment,
    AppointmentCreate,
    Availability,
    ErrorResponse,
    Health,
    IsoDate,
    Service,
    Status,
)

logger = logging.getLogger("agendafacil")

STATIC = FilePath(__file__).parent / "static"  # interface web


@asynccontextmanager
async def lifespan(_: FastAPI):
    database.init_db()
    yield


app = FastAPI(
    title="AgendaFácil",
    description="API de agendamentos de uma barbearia (um profissional).",
    version="1.0.0",
    lifespan=lifespan,
)

AppointmentId = Annotated[int, Path(ge=1, le=MAX_ID)]
ServiceId = Annotated[int, Query(ge=1, le=MAX_ID)]


def _errors(*status_codes: int) -> dict:
    """Documenta no Swagger os erros de uma rota. 500 e 503 podem acontecer em qualquer uma."""
    return {code: {"model": ErrorResponse} for code in (*status_codes, 500, 503)}


def _error_response(status_code: int, code: str, message: str, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
        headers=headers,
    )


# Mensagens em português para os erros de formato da entrada
_VALIDATION_MESSAGES = {
    "missing": "campo obrigatório",
    "extra_forbidden": "campo não permitido",
    "int_type": "deve ser um número inteiro",
    "int_parsing": "deve ser um número inteiro",
    "greater_than_equal": "deve ser no mínimo {ge}",
    "less_than_equal": "deve ser no máximo {le}",
    "string_type": "deve ser um texto",
    "string_unicode": "deve ser um texto válido",
    "string_too_short": "mínimo de {min_length} caracteres",
    "string_too_long": "máximo de {max_length} caracteres",
    "string_pattern_mismatch": "use o formato HH:MM",
    "date_parsing": "data inexistente",
    "date_from_datetime_parsing": "data inexistente",
    "literal_error": "valor não permitido",
    "model_attributes_type": "deve ser um objeto JSON",
}


def _describe(problem: dict) -> str:
    context = problem.get("ctx", {})
    if problem["type"] == "value_error":
        return str(context["error"])
    template = _VALIDATION_MESSAGES.get(problem["type"])
    return template.format(**context) if template else problem["msg"]


@app.exception_handler(BusinessError)
async def handle_business_error(_: Request, error: BusinessError):
    return _error_response(error.status_code, error.code, error.message)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(_: Request, error: RequestValidationError):
    if any(item["type"] == "json_invalid" for item in error.errors()):
        message = "O corpo da requisição não é um JSON válido."
        return _error_response(422, "VALIDATION_ERROR", message)
    problems = "; ".join(
        f"{'.'.join(str(part) for part in item['loc'][1:]) or 'corpo'}: {_describe(item)}"
        for item in error.errors()
    )
    return _error_response(422, "VALIDATION_ERROR", f"Dados inválidos. {problems}")


# Erros que o próprio framework levanta, antes de chegar às regras: status -> (código, mensagem)
_HTTP_ERRORS = {
    400: ("INVALID_BODY", "Não foi possível ler o corpo da requisição."),
    404: ("ROUTE_NOT_FOUND", "Rota não encontrada."),
    405: ("METHOD_NOT_ALLOWED", "Método não permitido para esta rota."),
}


def _allowed_methods(request: Request) -> str:
    """Junta os métodos de todas as rotas do mesmo caminho (o Starlette informa só os de uma)."""
    methods = set()
    for route in request.app.routes:
        if route.matches(request.scope)[0] != Match.NONE:
            methods |= route.methods
    return ", ".join(sorted(methods))


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, error: HTTPException):
    code, message = _HTTP_ERRORS.get(error.status_code, ("HTTP_ERROR", str(error.detail)))
    headers = error.headers
    if error.status_code == 405:
        headers = {"Allow": _allowed_methods(request)}
    return _error_response(error.status_code, code, message, headers=headers)


def _is_lock_error(error: sqlite3.Error) -> bool:
    """Banco ocupado por outra gravação: passa sozinho, vale a pena repetir."""
    return isinstance(error, sqlite3.OperationalError) and "locked" in str(error)


@app.exception_handler(sqlite3.Error)
async def handle_database_error(request: Request, error: sqlite3.Error):
    if not _is_lock_error(error):  # disco, arquivo corrompido, integridade: repetir não resolve
        return await handle_unexpected_error(request, error)
    logger.error("Falha no banco em %s %s: %r", request.method, request.url.path, error)
    return _error_response(
        503,
        "DATABASE_UNAVAILABLE",
        "Não foi possível acessar os dados. Tente novamente em instantes.",
        headers={"Retry-After": "5"},
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, error: Exception):
    logger.error("Erro inesperado em %s %s", request.method, request.url.path, exc_info=error)
    return _error_response(
        500, "INTERNAL_ERROR", "Ocorreu um erro interno ao processar a solicitação."
    )


# Interface web: uma página que consome os mesmos endpoints, fora do Swagger
@app.get("/", include_in_schema=False)
def web_page():
    return FileResponse(STATIC / "index.html", media_type="text/html")


@app.get("/app.js", include_in_schema=False)
def web_script():
    return FileResponse(STATIC / "app.js", media_type="text/javascript")


@app.get("/style.css", include_in_schema=False)
def web_style():
    return FileResponse(STATIC / "style.css", media_type="text/css")


@app.get(
    "/health",
    response_model=Health,
    tags=["Infraestrutura"],
    summary="Verificar se a API está no ar",
    responses=_errors(),
)
def health():
    with database.reading() as connection:
        connection.execute("SELECT 1 FROM services LIMIT 1")
    return {"status": "ok"}


@app.get(
    "/services",
    response_model=list[Service],
    tags=["Serviços"],
    summary="RF01 - Consultar serviços",
    responses=_errors(),
)
def get_services():
    return services.list_services()


@app.post(
    "/appointments",
    response_model=Appointment,
    status_code=201,
    tags=["Agendamentos"],
    summary="RF02 - Realizar agendamento",
    responses=_errors(400, 404, 409, 422),
)
def post_appointment(
    data: AppointmentCreate,
    idempotency_key: Annotated[
        str | None,
        Header(
            alias="Idempotency-Key",
            min_length=1,
            max_length=100,
            description="Opcional (RN14). Repetir o mesmo pedido com a mesma chave devolve "
            "o agendamento já criado, em vez de erro de horário ocupado.",
        ),
    ] = None,
):
    return services.create_appointment(data, idempotency_key)


@app.get(
    "/appointments",
    response_model=list[Appointment],
    tags=["Agendamentos"],
    summary="RF03 - Consultar agendamentos",
    responses=_errors(422),
)
def get_appointments(
    date: IsoDate | None = None,
    status: Status | None = None,
    limit: Annotated[int, Query(ge=1, le=500, description="Máximo de itens (RN13)")] = 100,
    offset: Annotated[int, Query(ge=0, le=MAX_ID)] = 0,
):
    return services.list_appointments(date, status, limit, offset)


# Declarada antes de /appointments/{appointment_id} para "availability" não virar um id.
@app.get(
    "/appointments/availability",
    response_model=Availability,
    tags=["Agendamentos"],
    summary="RF05 - Verificar disponibilidade",
    responses=_errors(404, 422),
)
def get_availability(service_id: ServiceId, date: IsoDate):
    return services.get_availability(service_id, date)


@app.get(
    "/appointments/{appointment_id}",
    response_model=Appointment,
    tags=["Agendamentos"],
    summary="RF03 - Consultar um agendamento",
    responses=_errors(404, 422),
)
def get_appointment(appointment_id: AppointmentId):
    return services.get_appointment(appointment_id)


@app.patch(
    "/appointments/{appointment_id}/cancel",
    response_model=Appointment,
    tags=["Agendamentos"],
    summary="RF04 - Cancelar agendamento",
    responses=_errors(404, 409, 422),
)
def patch_cancel_appointment(appointment_id: AppointmentId):
    return services.cancel_appointment(appointment_id)
