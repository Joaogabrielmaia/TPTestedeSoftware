"""Configurações da aplicação e parâmetros da agenda."""

import os
from datetime import datetime, time
from zoneinfo import ZoneInfo

TIMEZONE = ZoneInfo(os.getenv("APP_TIMEZONE", "America/Sao_Paulo"))

# Agenda de um único profissional (RN08 e RN09).
OPENING_TIME = time(8, 0)
CLOSING_TIME = time(18, 0)
WORKING_WEEKDAYS = frozenset({0, 1, 2, 3, 4, 5})  # segunda (0) a sábado (5)
SLOT_MINUTES = 15
MAX_DAYS_AHEAD = 365  # antecedência máxima (RN11)


def database_path() -> str:
    return os.getenv("DATABASE_PATH", "data/agendafacil.db")


def database_timeout() -> float:
    """Segundos que o SQLite espera por um bloqueio antes de desistir."""
    return float(os.getenv("DATABASE_TIMEOUT", "5"))


def now() -> datetime:
    """Horário local da barbearia, sem informação de fuso."""
    return datetime.now(TIMEZONE).replace(tzinfo=None)
