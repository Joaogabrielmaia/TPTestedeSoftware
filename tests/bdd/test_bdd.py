"""Automação dos cenários escritos em Gherkin (pasta features)."""

from datetime import datetime, timedelta

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from app import config
from tests.conftest import MONDAY_NOON, count_appointments, next_working_day, stored_appointments

scenarios("features")

# Frase de negócio usada no Gherkin -> resposta exata esperada da API
REFUSALS = {
    "o horário não está disponível": (409, "TIME_UNAVAILABLE", "O horário não está disponível."),
    "esse horário já passou": (
        422,
        "PAST_DATE",
        "Não é permitido agendar para uma data ou horário que já passou.",
    ),
    "o serviço não está cadastrado": (
        404,
        "SERVICE_NOT_FOUND",
        "O serviço informado não está cadastrado.",
    ),
    "o agendamento já foi cancelado": (
        409,
        "ALREADY_CANCELLED",
        "Este agendamento já foi cancelado.",
    ),
    "o agendamento não foi encontrado": (
        404,
        "APPOINTMENT_NOT_FOUND",
        "Agendamento não encontrado.",
    ),
    "não é mais possível cancelar": (
        422,
        "CANCELLATION_TOO_LATE",
        "Só é possível cancelar antes do início do atendimento.",
    ),
    "o atendimento precisa estar dentro do horário de funcionamento": (
        422,
        "OUTSIDE_BUSINESS_HOURS",
        "O atendimento é de segunda a sábado, das 08:00 às 18:00.",
    ),
    "a barbearia não abre aos domingos": (422, "CLOSED_DAY", "A barbearia não abre aos domingos."),
    "os horários começam de 15 em 15 minutos": (
        422,
        "INVALID_TIME_STEP",
        "O horário deve começar em múltiplos de 15 minutos.",
    ),
}
CLIENT_FIELDS = {"nome": "client_name", "telefone": "client_phone"}
SITUATIONS = {"confirmado": "CONFIRMED", "cancelado": "CANCELLED"}


@pytest.fixture
def context():
    """Informações trocadas entre os passos de um cenário."""
    return {"service_id": 1}


def availability(client, context, workday) -> list[str]:
    response = client.get(
        "/appointments/availability",
        params={"service_id": context["service_id"], "date": workday},
    )
    assert response.status_code == 200
    return response.json()["available_times"]


# ---------------------------------------------------------------- Dado


@given(
    parsers.parse('que existe o serviço "{name}" cadastrado com duração de {duration:d} minutos')
)
def registered_service(client, context, name, duration):
    service = next(s for s in client.get("/services").json() if s["name"] == name)
    assert service["duration_minutes"] == duration
    context["service_id"] = service["id"]


@given(parsers.parse('que o horário das "{time}" está disponível'))
def time_is_free(client, context, workday, time):
    assert time in availability(client, context, workday)


@given(parsers.parse('que existe um agendamento ativo às "{time}"'))
def active_appointment(book, context, time):
    response = book(service_id=context["service_id"], time=time)
    assert response.status_code == 201
    context["appointment_id"] = response.json()["id"]


@given("que o agendamento já foi cancelado")
def already_cancelled(client, clock, context):
    response = client.patch(f"/appointments/{context['appointment_id']}/cancel")
    assert response.status_code == 200
    context["cancelled_at"] = stored_appointments()[0]["cancelled_at"]
    # Uma hora depois: se o segundo pedido regravar a data, a diferença aparece
    clock(config.now() + timedelta(hours=1))


@given(parsers.parse('que agora são "{time}" de um dia de atendimento'))
def current_time(clock, context, time):
    hour, minute = map(int, time.split(":"))
    context["today"] = clock(MONDAY_NOON.replace(hour=hour, minute=minute)).date().isoformat()


@given("que o atendimento já começou")
def appointment_started(client, clock, context):
    stored = client.get(f"/appointments/{context['appointment_id']}").json()
    clock(datetime.fromisoformat(stored["starts_at"]))


# ---------------------------------------------------------------- Quando


@when(parsers.parse('o cliente "{name}" solicita um agendamento para hoje às "{time}"'))
def request_appointment_today(book, context, name, time):
    context["response"] = book(
        client_name=name,
        service_id=context["service_id"],
        date=context["today"],
        time=time,
    )


@when(parsers.parse('o cliente "{name}" solicita um agendamento para as "{time}"'))
def request_appointment(book, context, name, time):
    context["response"] = book(client_name=name, service_id=context["service_id"], time=time)


@when(parsers.parse('o cliente "{name}" solicita um agendamento para uma data passada'))
def request_past_appointment(book, context, name):
    yesterday = (config.now().date() - timedelta(days=1)).isoformat()
    context["response"] = book(client_name=name, service_id=context["service_id"], date=yesterday)


@when(parsers.parse('o cliente "{name}" solicita um agendamento para um domingo'))
def request_on_sunday(book, context, name):
    day = next_working_day()
    sunday = (day + timedelta(days=6 - day.weekday())).isoformat()
    context["response"] = book(client_name=name, service_id=context["service_id"], date=sunday)


@when("o cliente solicita um agendamento para um serviço que não existe")
def request_unknown_service(book, context):
    context["response"] = book(service_id=999)


@when(parsers.re(r'é solicitado um agendamento com nome "(?P<name>.*)" e telefone "(?P<phone>.*)"'))
def request_with_client_data(book, context, name, phone):
    context["response"] = book(
        client_name=name, client_phone=phone, service_id=context["service_id"]
    )


@when("o cliente solicita o cancelamento do agendamento")
def cancel(client, context):
    context["response"] = client.patch(f"/appointments/{context['appointment_id']}/cancel")


@when("o cliente solicita o cancelamento de um agendamento que não existe")
def cancel_unknown(client, context):
    context["response"] = client.patch("/appointments/999/cancel")


@when("o cliente consulta os serviços")
def query_services(client, context):
    context["response"] = client.get("/services")


@when("o barbeiro consulta os agendamentos")
def query_appointments(client, context):
    context["response"] = client.get("/appointments")


@when("o cliente consulta a disponibilidade para esse serviço")
def query_availability(client, context, workday):
    context["times"] = availability(client, context, workday)


# ---------------------------------------------------------------- Então


@then("o sistema deve confirmar o agendamento")
def appointment_confirmed(context):
    assert context["response"].status_code == 201
    context["appointment_id"] = context["response"].json()["id"]


@then("o sistema deve confirmar o cancelamento")
def cancellation_confirmed(context):
    assert context["response"].status_code == 200
    assert context["response"].json()["status"] == "CANCELLED"


@then(parsers.parse('o agendamento de "{name}" às "{time}" deve estar registrado como {situation}'))
def appointment_stored(workday, name, time, situation):
    matches = [
        row
        for row in stored_appointments()
        if (row["client_name"], row["starts_at"]) == (name, f"{workday}T{time}:00")
    ]
    assert [row["status"] for row in matches] == [SITUATIONS[situation]]
    assert (matches[0]["cancelled_at"] is not None) == (situation == "cancelado")


@then("a data do primeiro cancelamento não deve mudar")
def cancellation_date_unchanged(context):
    assert stored_appointments()[0]["cancelled_at"] == context["cancelled_at"]


@then(parsers.parse('o horário das "{time}" não deve mais aparecer como disponível'))
def time_became_busy(client, context, workday, time):
    assert time not in availability(client, context, workday)


@then(parsers.parse('o horário das "{time}" deve voltar a aparecer como disponível'))
def time_released(client, context, workday, time):
    assert time in availability(client, context, workday)


@then(parsers.parse('o cliente "{name}" deve conseguir agendar às "{time}"'))
def can_book_again(book, context, name, time):
    response = book(client_name=name, service_id=context["service_id"], time=time)
    assert response.status_code == 201


@then(parsers.parse("o sistema deve recusar e informar que {reason}"))
def request_refused(context, reason):
    status, code, message = REFUSALS[reason]
    assert context["response"].status_code == status
    assert context["response"].json() == {"error": {"code": code, "message": message}}


@then(parsers.parse("o sistema deve recusar e apontar um problema no {field} do cliente"))
def client_data_refused(context, field):
    assert context["response"].status_code == 422
    error = context["response"].json()["error"]
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"].startswith(f"Dados inválidos. {CLIENT_FIELDS[field]}: ")


@then(parsers.parse('o primeiro horário disponível para hoje deve ser "{time}"'))
def first_time_today(client, context, time):
    assert availability(client, context, context["today"])[0] == time


@then("não deve existir agendamento registrado")
def nothing_stored():
    assert count_appointments() == 0


@then(parsers.parse("deve existir apenas {total:d} agendamento registrado"))
def stored_total(total):
    assert count_appointments() == total


@then(parsers.parse("o sistema deve listar {total:d} serviços"))
def service_total(context, total):
    assert context["response"].status_code == 200
    assert len(context["response"].json()) == total


@then("cada serviço deve apresentar nome, descrição, preço e duração")
def service_fields(context):
    for service in context["response"].json():
        assert service["name"] and service["description"]
        assert service["price"] > 0 and service["duration_minutes"] > 0


@then(parsers.parse('o sistema deve listar o agendamento de "{name}" às "{time}"'))
def appointment_listed(context, workday, name, time):
    assert context["response"].status_code == 200
    listed = [(a["client_name"], a["starts_at"]) for a in context["response"].json()]
    assert (name, f"{workday}T{time}:00") in listed


@then(parsers.parse('o horário das "{time}" deve aparecer na lista'))
def time_listed(context, time):
    assert time in context["times"]


@then(parsers.parse('o horário das "{time}" não deve aparecer na lista'))
def time_not_listed(context, time):
    assert time not in context["times"]
