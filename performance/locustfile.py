"""Teste de carga do endpoint GET /appointments/availability (RF05).

Antes da carga, cadastra sempre a mesma massa de dados: 8 agendamentos em cada
um dos próximos 5 dias de atendimento.
"""

import random
from datetime import date, timedelta

import requests
from locust import HttpUser, between, events, task

SERVICE_IDS = [1, 2, 3, 4, 5]
SEED_TIMES = ["08:00", "09:00", "10:00", "11:00", "13:00", "14:00", "15:00", "16:00"]


def _working_days(total: int = 5) -> list[str]:
    days, day = [], date.today() + timedelta(days=7)
    while len(days) < total:
        if day.weekday() != 6:  # domingo
            days.append(day.isoformat())
        day += timedelta(days=1)
    return days


DAYS = _working_days()


@events.test_start.add_listener
def seed(environment, **_):
    """Estas requisições não entram nas estatísticas do teste."""
    for day in DAYS:
        for time in SEED_TIMES:
            response = requests.post(
                f"{environment.host}/appointments",
                json={
                    "client_name": "Cliente de carga",
                    "client_phone": "31999990000",
                    "service_id": 1,
                    "date": day,
                    "time": time,
                },
                timeout=10,
            )
            if response.status_code not in (201, 409):  # 409: já cadastrado
                raise RuntimeError(f"Falha na carga inicial: {response.text}")


class AvailabilityUser(HttpUser):
    # Pausa entre consultas de cada usuário virtual
    wait_time = between(0.1, 0.5)

    @task
    def check_availability(self):
        with self.client.get(
            "/appointments/availability",
            params={
                "service_id": random.choice(SERVICE_IDS),
                "date": random.choice(DAYS),
            },
            name="GET /appointments/availability",
            timeout=10,
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
            elif not response.json()["available_times"]:
                response.failure("resposta sem horários disponíveis")
