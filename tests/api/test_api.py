"""Testes de API que complementam o BDD: limites de cada regra e concorrência."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import date, timedelta

import pytest

from app import config, repository
from tests.conftest import MONDAY_NOON, count_appointments, next_working_day


def error_code(response) -> str:
    return response.json()["error"]["code"]


def test_rf01_lista_servicos_com_nome_descricao_preco_e_duracao(client):
    response = client.get("/services")

    assert response.status_code == 200
    assert len(response.json()) == 5
    assert {"name", "description", "price", "duration_minutes"} <= response.json()[0].keys()


def test_rf02_confirma_e_persiste_o_agendamento(client, book):
    created = book(client_phone="31999990000")

    assert created.status_code == 201
    assert created.json()["status"] == "CONFIRMED"
    assert created.json()["client_phone"] == "31999990000"
    assert client.get(f"/appointments/{created.json()['id']}").json() == created.json()


@pytest.mark.parametrize(
    "overrides",
    [
        {"client_name": ""},
        {"client_name": "   "},
        {"client_phone": ""},
        {"client_phone": "123"},
        {"client_phone": "telefone"},
        {"client_name": None},
        {"client_phone": None},
        {"time": "25:00"},
        {"time": "10:00:00"},
        {"date": "31/12/2030"},
        {"service_id": 0},
        {"service_id": 10**30},
    ],
)
def test_rn01_rejeita_dados_invalidos_sem_gravar(book, overrides):
    response = book(**overrides)

    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"
    assert count_appointments() == 0


@pytest.mark.parametrize("field", ["client_name", "client_phone", "service_id", "date", "time"])
def test_rn01_rejeita_campo_obrigatorio_ausente(client, workday, field):
    payload = {
        "client_name": "Maria Silva",
        "client_phone": "31999990000",
        "service_id": 1,
        "date": workday,
        "time": "10:00",
    }
    del payload[field]

    assert client.post("/appointments", json=payload).status_code == 422


def test_rn02_rejeita_servico_nao_cadastrado(book):
    response = book(service_id=999)

    assert response.status_code == 404
    assert error_code(response) == "SERVICE_NOT_FOUND"
    assert count_appointments() == 0


def test_rn03_rejeita_data_passada(book):
    yesterday = (config.now().date() - timedelta(days=1)).isoformat()

    response = book(date=yesterday)

    assert response.status_code == 422
    assert error_code(response) == "PAST_DATE"
    assert count_appointments() == 0


@pytest.mark.parametrize("time", ["11:00", "12:00"])  # já passou e exatamente agora
def test_rn03_rejeita_horario_de_hoje_que_nao_e_futuro(book, clock, time):
    today = clock(MONDAY_NOON).date().isoformat()

    response = book(date=today, time=time)

    assert response.status_code == 422
    assert error_code(response) == "PAST_DATE"
    assert count_appointments() == 0


def test_rn03_aceita_o_proximo_horario_de_hoje(book, clock):
    today = clock(MONDAY_NOON).date().isoformat()

    assert book(date=today, time="12:15").status_code == 201


def test_rf05_disponibilidade_de_hoje_so_oferece_horarios_futuros(client, clock):
    today = clock(MONDAY_NOON).date().isoformat()

    response = client.get(f"/appointments/availability?service_id=1&date={today}")

    times = response.json()["available_times"]
    assert times[0] == "12:15"
    assert all(time > "12:00" for time in times)


@pytest.mark.parametrize(
    "service_id, time, expected_status",
    [
        (3, "09:00", 201),  # 09:00-10:00 termina quando o existente começa
        (3, "09:15", 409),  # invade o início
        (1, "10:00", 409),  # mesmo horário
        (4, "10:45", 409),  # dentro do intervalo
        (1, "10:45", 409),  # invade o fim
        (3, "09:45", 409),  # envolve o início
        (1, "11:00", 201),  # começa quando o existente termina
    ],
)
def test_rn04_considera_a_duracao_dos_servicos(book, service_id, time, expected_status):
    assert book(service_id=3, time="10:00").status_code == 201  # 10:00 às 11:00

    assert book(service_id=service_id, time=time).status_code == expected_status


def test_rn04_apenas_um_de_vinte_pedidos_simultaneos_e_confirmado(book):
    with ThreadPoolExecutor(max_workers=20) as pool:
        statuses = list(pool.map(lambda _: book().status_code, range(20)))

    assert statuses.count(201) == 1
    assert statuses.count(409) == 19
    assert count_appointments() == 1


def test_rn05_cancelamento_inexistente_ou_repetido(client, book):
    assert error_code(client.patch("/appointments/999/cancel")) == "APPOINTMENT_NOT_FOUND"

    appointment_id = book().json()["id"]
    assert client.patch(f"/appointments/{appointment_id}/cancel").status_code == 200
    second = client.patch(f"/appointments/{appointment_id}/cancel")

    assert second.status_code == 409
    assert error_code(second) == "ALREADY_CANCELLED"


def test_rn06_cancelamento_libera_o_horario(client, book):
    appointment_id = book().json()["id"]
    cancelled = client.patch(f"/appointments/{appointment_id}/cancel")

    assert cancelled.json()["status"] == "CANCELLED"
    assert cancelled.json()["cancelled_at"] is not None
    assert book().status_code == 201


@pytest.mark.parametrize(
    "service_id, time, expected_status",
    [
        (1, "08:00", 201),
        (1, "17:30", 201),
        (1, "07:45", 422),
        (1, "17:45", 422),
        (5, "23:45", 422),
    ],
)
def test_rn08_horario_de_funcionamento(book, service_id, time, expected_status):
    response = book(service_id=service_id, time=time)

    assert response.status_code == expected_status
    if expected_status == 422:
        assert error_code(response) == "OUTSIDE_BUSINESS_HOURS"


def test_rn08_domingo_tem_a_mesma_resposta_ao_agendar_e_ao_consultar(client, book):
    day = next_working_day()
    sunday = (day + timedelta(days=6 - day.weekday())).isoformat()

    booking = book(date=sunday)
    availability = client.get(f"/appointments/availability?service_id=1&date={sunday}")

    for response in (booking, availability):
        assert response.status_code == 422
        assert response.json()["error"] == {
            "code": "CLOSED_DAY",
            "message": "A barbearia não abre aos domingos.",
        }
    assert count_appointments() == 0


def test_rn08_data_extrema_nao_gera_erro_interno(book):
    response = book(date=date.max.isoformat(), time="23:45", service_id=5)

    assert response.status_code == 422


def test_rn09_horario_deve_ser_multiplo_de_15_minutos(book):
    assert error_code(book(time="10:10")) == "INVALID_TIME_STEP"


def test_rf03_filtra_por_data_e_status(client, book, workday):
    first = book(time="09:00").json()["id"]
    book(time="11:00")
    client.patch(f"/appointments/{first}/cancel")

    assert len(client.get("/appointments").json()) == 2
    assert len(client.get(f"/appointments?date={workday}").json()) == 2
    cancelled = client.get("/appointments?status=CANCELLED").json()
    assert [item["id"] for item in cancelled] == [first]
    assert client.get("/appointments?limit=1&offset=1").json()[0]["id"] != first
    assert client.get("/appointments?status=OUTRO").status_code == 422


def test_rf03_agendamento_inexistente(client):
    assert error_code(client.get("/appointments/999")) == "APPOINTMENT_NOT_FOUND"


def test_rf05_disponibilidade_exclui_horarios_em_conflito(client, book, workday):
    url = f"/appointments/availability?service_id=1&date={workday}"
    all_times = client.get(url).json()["available_times"]
    assert (all_times[0], all_times[-1], len(all_times)) == ("08:00", "17:30", 39)

    book(time="10:00")  # corte: 10:00 às 10:30
    free = client.get(url).json()["available_times"]

    assert not {"09:45", "10:00", "10:15"} & set(free)
    assert {"09:30", "10:30"} <= set(free)


def test_rf05_valida_servico_e_data(client, workday):
    unknown = client.get(f"/appointments/availability?service_id=999&date={workday}")
    past = client.get("/appointments/availability?service_id=1&date=2000-01-03")

    assert error_code(unknown) == "SERVICE_NOT_FOUND"
    assert error_code(past) == "PAST_DATE"


def test_dados_continuam_apos_reiniciar_a_aplicacao(client, book):
    from fastapi.testclient import TestClient

    appointment_id = book().json()["id"]
    with TestClient(client.app) as restarted:  # executa a inicialização novamente
        assert restarted.get(f"/appointments/{appointment_id}").status_code == 200
        assert len(restarted.get("/services").json()) == 5


def test_swagger_e_saude(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize(
    "overrides, field",
    [
        ({"service_id": True}, "service_id"),
        ({"service_id": "1"}, "service_id"),
        ({"service_id": 1.0}, "service_id"),
        ({"service_id": 1.5}, "service_id"),
        ({"date": 1893456000}, "date"),
        ({"date": "1893456000"}, "date"),
        ({"date": "2030-01-07T00:00:00"}, "date"),
        ({"date": "2030-01-07T10:00:00Z"}, "date"),
        ({"date": "2030-1-7"}, "date"),
        ({"date": " 2030-01-07"}, "date"),
        ({"date": "2030-02-31"}, "date"),
        ({"time": 1000}, "time"),
        ({"time": "9:00"}, "time"),
        ({"time": "10:00Z"}, "time"),
        ({"time": "10:00" + chr(10)}, "time"),
        ({"status": "CANCELLED"}, "status"),
        ({"id": 999}, "id"),
        ({"client_email": "a@b.com"}, "client_email"),
    ],
)
def test_rn12_rejeita_tipo_formato_ou_campo_nao_documentado(book, overrides, field):
    response = book(**overrides)

    assert response.status_code == 422
    assert error_code(response) == "VALIDATION_ERROR"
    message = response.json()["error"]["message"]
    assert message.startswith(f"Dados inválidos. {field}: ")
    assert "Input" not in message  # mensagem em português
    assert count_appointments() == 0


@pytest.mark.parametrize("value", ["1893456000", "2030-01-07T00:00:00"])
@pytest.mark.parametrize(
    "url", ["/appointments?date=", "/appointments/availability?service_id=1&date="]
)
def test_rn12_consultas_tambem_exigem_data_aaaa_mm_dd(client, url, value):
    response = client.get(url + value)

    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Dados inválidos. date: use o formato AAAA-MM-DD"


def test_consultas_continuam_enquanto_outra_conexao_grava(client):
    """Modo WAL: uma escrita em andamento não bloqueia as leituras."""
    with closing(sqlite3.connect(config.database_path(), isolation_level=None)) as other:
        assert other.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
        other.execute("BEGIN EXCLUSIVE")

        assert client.get("/services").status_code == 200

        other.execute("ROLLBACK")


@pytest.mark.parametrize(
    "error, status, code",
    [
        (sqlite3.OperationalError("database is locked"), 503, "DATABASE_UNAVAILABLE"),
        (sqlite3.OperationalError("database table is locked"), 503, "DATABASE_UNAVAILABLE"),
        (sqlite3.OperationalError("disk I/O error"), 500, "INTERNAL_ERROR"),
        (sqlite3.IntegrityError("FOREIGN KEY constraint failed"), 500, "INTERNAL_ERROR"),
        (sqlite3.DatabaseError("database disk image is malformed"), 500, "INTERNAL_ERROR"),
    ],
)
def test_so_bloqueio_do_banco_manda_tentar_de_novo(client, monkeypatch, error, status, code):
    def broken(*args):
        raise error

    monkeypatch.setattr(repository, "list_services", broken)

    response = client.get("/services")

    assert response.status_code == status
    assert response.json()["error"]["code"] == code
    assert ("Retry-After" in response.headers) == (status == 503)
    assert str(error) not in response.text
