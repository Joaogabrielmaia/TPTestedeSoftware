"""Formatos de entrada e saída da API."""

import re
import unicodedata
from datetime import date, datetime, timedelta
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app import config

MAX_ID = 2**63 - 1  # maior inteiro aceito pelo SQLite

Status = Literal["CONFIRMED", "CANCELLED"]


def _require_iso_date(value: object) -> object:
    """Sem isto, o Pydantic aceitaria timestamps e textos com hora como data (RN12)."""
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("use o formato AAAA-MM-DD")
    return value


IsoDate = Annotated[date, BeforeValidator(_require_iso_date)]

# Caracteres que o Unicode trata como letras, mas aparecem como um espaço vazio
_BLANK_LETTERS = frozenset(map(chr, (0x115F, 0x1160, 0x3164, 0xFFA0)))
# Categorias de controle, formatação (ex.: espaço de largura zero) e sem caractere definido
_INVISIBLE_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cn"})


def _clean_name(value: object) -> object:
    """Remove o que não aparece na tela antes de validar o nome (RN01)."""
    if not isinstance(value, str):
        return value
    visible = (
        " " if char.isspace() else char
        for char in unicodedata.normalize("NFC", value)
        if char.isspace()
        or (char not in _BLANK_LETTERS and unicodedata.category(char) not in _INVISIBLE_CATEGORIES)
    )
    return "".join(visible).strip()


class Health(BaseModel):
    status: Literal["ok"]


class Service(BaseModel):
    id: int
    name: str
    description: str
    price: float
    duration_minutes: int


def _add_example(schema: dict) -> None:
    """Exemplo do Swagger com data calculada, para nunca vencer (RN03 e RN11)."""
    day = config.now().date() + timedelta(days=7)
    while day.weekday() not in config.WORKING_WEEKDAYS:
        day += timedelta(days=1)
    schema["example"] = {
        "client_name": "Maria Silva",
        "client_phone": "31999990000",
        "service_id": 1,
        "date": day.isoformat(),
        "time": "10:00",
    }


class AppointmentCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",  # RN12: nenhum campo além dos documentados
        json_schema_extra=_add_example,
    )

    client_name: Annotated[
        str, BeforeValidator(_clean_name), StringConstraints(min_length=2, max_length=100)
    ]
    client_phone: str = Field(description="Somente números: DDD e telefone (10 ou 11 dígitos)")
    service_id: int = Field(strict=True, ge=1, le=MAX_ID)  # recusa true, "1" e 1.0
    date: IsoDate
    time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$", description="HH:MM")

    @field_validator("client_name")
    @classmethod
    def require_letters(cls, value: str) -> str:
        if any(unicodedata.category(char) == "Cs" for char in value):  # metade de um caractere
            raise ValueError("o nome tem caracteres inválidos")
        if sum(char.isalpha() for char in value) < 2:
            raise ValueError("o nome precisa ter pelo menos 2 letras")
        return value

    @field_validator("client_phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        if not re.fullmatch(r"[0-9]{10,11}", value):
            raise ValueError("o telefone deve ter somente números: DDD e 10 ou 11 dígitos")
        if int(value[:2]) < 11:
            raise ValueError("o DDD deve estar entre 11 e 99")
        if len(set(value)) == 1:
            raise ValueError("o telefone não pode repetir um único dígito")
        return value


class Appointment(BaseModel):
    id: int
    client_name: str
    client_phone: str
    service_id: int
    service_name: str
    starts_at: datetime
    ends_at: datetime
    status: Status
    created_at: datetime
    cancelled_at: datetime | None


class Availability(BaseModel):
    date: date
    service_id: int
    duration_minutes: int
    available_times: list[str]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
