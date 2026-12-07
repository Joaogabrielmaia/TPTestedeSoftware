"""Fixtures compartilhadas: cada teste usa um banco novo e vazio de agendamentos."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app import config, database
from app.main import app

MONDAY_NOON = datetime(2030, 1, 7, 12, 0)  # segunda-feira, ao meio-dia


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    # raise_server_exceptions=False: o teste recebe a resposta 500 como um cliente real.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def next_working_day(days_ahead: int = 7):
    """Data futura em que a barbearia atende, para os testes não vencerem."""
    day = config.now().date() + timedelta(days=days_ahead)
    while day.weekday() not in config.WORKING_WEEKDAYS:
        day += timedelta(days=1)
    return day


@pytest.fixture
def workday():
    return next_working_day().isoformat()


@pytest.fixture
def clock(monkeypatch):
    """Fixa o "agora" da aplicação: clock(momento) devolve o próprio momento."""

    def _set(moment):
        monkeypatch.setattr(config, "now", lambda: moment)
        return moment

    return _set


@pytest.fixture
def book(client, workday):
    """Atalho para solicitar um agendamento válido, alterando só o necessário."""

    def _book(headers=None, **overrides):
        payload = {
            "client_name": "Maria Silva",
            "client_phone": "31999990000",
            "service_id": 1,
            "date": workday,
            "time": "10:00",
        } | overrides
        return client.post("/appointments", json=payload, headers=headers)

    return _book


def count_appointments() -> int:
    """Consulta o banco diretamente, sem passar pela API."""
    with database.reading() as connection:
        return connection.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]


def stored_appointments() -> list[dict]:
    """Registros lidos direto do banco, na ordem em que foram criados."""
    with database.reading() as connection:
        rows = connection.execute("SELECT * FROM appointments ORDER BY id").fetchall()
    return [dict(row) for row in rows]
