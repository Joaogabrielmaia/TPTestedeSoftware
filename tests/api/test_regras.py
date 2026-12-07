"""Limites das regras de nome e telefone, prazos e dias de atendimento."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import pytest

from tests.conftest import MONDAY_NOON, count_appointments

# ---------------------------------------------------------------- RN01: nome e telefone


@pytest.mark.parametrize(
    "name",
    [
        "..",
        "- -",
        "12345",
        "A",
        "   ",
        "​​",  # só caracteres invisíveis
        "J​",  # uma letra e um invisível
        "a\u0000",
        "ㅤㅤ",  # "letra" coreana que aparece como espaço vazio
    ],
)
def test_rn01_rejeita_nome_sem_duas_letras_visiveis(book, name):
    response = book(client_name=name)

    assert response.status_code == 422
    assert response.json()["error"]["message"].startswith("Dados inválidos. client_name: ")
    assert count_appointments() == 0


def test_rn01_rejeita_nome_com_codificacao_invalida(client, workday):
    body = (
        '{"client_name": "ab\\ud800", "client_phone": "31999990000", '
        f'"service_id": 1, "date": "{workday}", "time": "10:00"}}'
    )

    response = client.post(
        "/appointments", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert count_appointments() == 0


@pytest.mark.parametrize(
    "sent, stored",
    [
        ("Jo", "Jo"),
        ("José Álvares", "José Álvares"),
        ("Maria da Silva Santos", "Maria da Silva Santos"),
        ("Ana-Clara D'Ávila", "Ana-Clara D'Ávila"),
        ("  Maria​ Silva\u0000 ", "Maria Silva"),
        ("Maria\tSilva", "Maria Silva"),
        ("a\u0000b", "ab"),
    ],
)
def test_rn01_aceita_e_limpa_nomes_validos(book, sent, stored):
    response = book(client_name=sent)

    assert response.status_code == 201
    assert response.json()["client_name"] == stored


@pytest.mark.parametrize(
    "phone",
    [
        "0000000000",
        "1111111111",
        "99999999999",
        "00999990000",  # DDD 00
        "10999990000",  # DDD abaixo de 11
        "319999900",  # 9 dígitos
        "319999900000",  # 12 dígitos
        "(31) 99999-0000",
        "31 99999-0000",
        "+5531999990000",
        "31999990000\n",
        "３１９９９９９００００",  # dígitos de largura total
    ],
)
def test_rn01_rejeita_telefone_invalido(book, phone):
    response = book(client_phone=phone)

    assert response.status_code == 422
    assert response.json()["error"]["message"].startswith("Dados inválidos. client_phone: ")
    assert count_appointments() == 0


@pytest.mark.parametrize(
    "phone",
    ["31999990000", "11987654321", "1133334444", "99912345678"],
)
def test_rn01_aceita_celular_e_fixo(book, phone):
    response = book(client_phone=phone)

    assert response.status_code == 201
    assert response.json()["client_phone"] == phone


# ---------------------------------------------------------------- RN10: prazo para cancelar

START = MONDAY_NOON.replace(hour=14)


def book_at_two_pm(book, clock) -> int:
    clock(MONDAY_NOON)
    return book(date=START.date().isoformat(), time="14:00").json()["id"]


def test_rn10_cancela_ate_o_ultimo_minuto_antes_do_inicio(client, book, clock):
    appointment_id = book_at_two_pm(book, clock)
    clock(START - timedelta(minutes=1))

    assert client.patch(f"/appointments/{appointment_id}/cancel").status_code == 200


@pytest.mark.parametrize(
    "now",
    [START, START + timedelta(minutes=1), START + timedelta(days=30)],
    ids=["na hora do inicio", "durante o atendimento", "um mes depois"],
)
def test_rn10_nao_cancela_depois_que_o_atendimento_comecou(client, book, clock, now):
    appointment_id = book_at_two_pm(book, clock)
    clock(now)

    response = client.patch(f"/appointments/{appointment_id}/cancel")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "CANCELLATION_TOO_LATE"
    stored = client.get(f"/appointments/{appointment_id}").json()
    assert (stored["status"], stored["cancelled_at"]) == ("CONFIRMED", None)


def test_rn05_vem_antes_da_rn10_em_agendamento_ja_cancelado(client, book, clock):
    appointment_id = book_at_two_pm(book, clock)
    client.patch(f"/appointments/{appointment_id}/cancel")
    clock(START + timedelta(days=1))

    response = client.patch(f"/appointments/{appointment_id}/cancel")

    assert response.json()["error"]["code"] == "ALREADY_CANCELLED"


# ---------------------------------------------------------------- RN11: antecedência máxima

LAST_DAY = MONDAY_NOON.date() + timedelta(days=365)


def test_rn11_aceita_exatamente_365_dias_de_antecedencia(client, book, clock):
    clock(MONDAY_NOON)

    assert book(date=LAST_DAY.isoformat(), time="17:30").status_code == 201
    url = f"/appointments/availability?service_id=1&date={LAST_DAY}"
    assert client.get(url).status_code == 200


@pytest.mark.parametrize("day", [LAST_DAY + timedelta(days=1), datetime(9000, 1, 6).date()])
def test_rn11_recusa_mais_de_365_dias_de_antecedencia(client, book, clock, day):
    clock(MONDAY_NOON)

    booking = book(date=day.isoformat())
    availability = client.get(f"/appointments/availability?service_id=1&date={day}")

    for response in (booking, availability):
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "TOO_FAR_AHEAD"
    assert count_appointments() == 0


def test_exemplo_do_swagger_funciona_no_dia_em_que_e_lido(client):
    schema = client.get("/openapi.json").json()["components"]["schemas"]["AppointmentCreate"]

    assert client.post("/appointments", json=schema["example"]).status_code == 201


# ---------------------------------------------------------------- RN13: tamanho da listagem


def test_rn13_listagem_devolve_100_por_padrao_e_aceita_limit_e_offset(client, book, clock):
    clock(MONDAY_NOON)
    day = MONDAY_NOON.date()
    created = 0
    while created < 101:
        day += timedelta(days=1)
        if day.weekday() == 6:
            continue
        for hour in range(8, 18):
            assert book(date=day.isoformat(), time=f"{hour:02d}:00").status_code == 201
            created += 1

    assert len(client.get("/appointments").json()) == 100
    assert len(client.get("/appointments?limit=500").json()) == created
    assert len(client.get("/appointments?offset=100").json()) == created - 100
    assert client.get("/appointments?limit=501").status_code == 422


# ---------------------------------------------------------------- RN14: chave de idempotencia

KEY = {"Idempotency-Key": "pedido-123"}


def test_rn14_repetir_o_mesmo_pedido_devolve_o_mesmo_agendamento(book):
    first = book(headers=KEY)
    second = book(headers=KEY)

    assert (first.status_code, second.status_code) == (201, 201)
    assert second.json() == first.json()
    assert count_appointments() == 1


def test_rn14_mesma_chave_com_outro_pedido_e_recusada(book):
    book(headers=KEY)

    response = book(headers=KEY, time="14:00")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert count_appointments() == 1


def test_rn14_sem_chave_o_pedido_repetido_continua_em_conflito(book):
    book()

    assert book().status_code == 409


def test_rn14_pedido_recusado_nao_gasta_a_chave(book):
    assert book(headers=KEY, service_id=999).status_code == 404

    assert book(headers=KEY).status_code == 201


def test_rn14_repeticao_vale_mesmo_depois_do_horario_ter_passado(book, clock):
    clock(MONDAY_NOON)
    payload = {"date": MONDAY_NOON.date().isoformat(), "time": "14:00"}
    first = book(headers=KEY, **payload)
    clock(MONDAY_NOON.replace(hour=15))

    second = book(headers=KEY, **payload)

    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]


def test_rn14_repeticoes_simultaneas_criam_um_unico_agendamento(book):
    with ThreadPoolExecutor(max_workers=20) as pool:
        responses = list(pool.map(lambda _: book(headers=KEY), range(20)))

    assert [r.status_code for r in responses] == [201] * 20
    assert len({r.json()["id"] for r in responses}) == 1
    assert count_appointments() == 1


@pytest.mark.parametrize("value", ["", "x" * 101])
def test_rn14_chave_vazia_ou_longa_demais_e_recusada(book, value):
    response = book(headers={"Idempotency-Key": value})

    assert response.status_code == 422
    assert response.json()["error"]["message"].startswith("Dados inválidos. Idempotency-Key: ")
    assert count_appointments() == 0
