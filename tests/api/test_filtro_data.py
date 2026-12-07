"""Filtro de agendamentos por data: resultado e uso de índice."""

from contextlib import closing
from datetime import date, timedelta

import pytest

from app import database, repository
from tests.conftest import next_working_day


def test_filtro_por_data_traz_so_o_dia_pedido(client, book):
    day = next_working_day()
    if day.weekday() == 5:  # sábado: o dia seguinte seria domingo
        day += timedelta(days=2)
    for offset, time in ((0, "08:00"), (0, "17:30"), (1, "08:00")):
        assert book(date=(day + timedelta(days=offset)).isoformat(), time=time).status_code == 201

    listed = client.get(f"/appointments?date={day}").json()

    assert [item["starts_at"] for item in listed] == [f"{day}T08:00:00", f"{day}T17:30:00"]


def test_filtro_aceita_a_ultima_data_do_calendario(client):
    response = client.get("/appointments?date=9999-12-31")

    assert (response.status_code, response.json()) == (200, [])


@pytest.mark.parametrize("status", [None, "CONFIRMED"])
def test_filtro_por_data_usa_indice(client, status):
    queries: list[str] = []
    with closing(database.connect()) as connection:
        connection.set_trace_callback(queries.append)
        repository.list_appointments(
            connection, day=date(2030, 1, 7), status=status, limit=100, offset=0
        )
        connection.set_trace_callback(None)
        plan = [row["detail"] for row in connection.execute(f"EXPLAIN QUERY PLAN {queries[-1]}")]

    search = next(line for line in plan if line.startswith(("SEARCH a ", "SCAN a")))
    assert "starts_at>? AND starts_at<?" in search, plan
