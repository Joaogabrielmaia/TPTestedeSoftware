"""Experimento extra: carga de gravação em POST /appointments (RF02).

Cada pedido sorteia um dia dos próximos 364 e um horário de 15 em 15 minutos, no
serviço de 15 minutos. Assim a maioria dos horários está livre. Horário ocupado
(409) é uma resposta correta e não conta como erro.
"""

import random
from collections import Counter
from datetime import date, timedelta

from locust import HttpUser, between, events, task

SERVICE_ID = 4  # sobrancelha: 15 minutos
DAYS = [
    day.isoformat()
    for day in (date.today() + timedelta(days=offset) for offset in range(1, 365))
    if day.weekday() != 6  # domingo
]
TIMES = [f"{hour:02d}:{minute:02d}" for hour in range(8, 18) for minute in (0, 15, 30, 45)]

answers: Counter = Counter()


@events.test_stop.add_listener
def show_answers(**_):
    print("Respostas por status: " + ", ".join(f"{k}={v}" for k, v in sorted(answers.items())))


class BookingUser(HttpUser):
    wait_time = between(0.1, 0.5)

    @task
    def book(self):
        with self.client.post(
            "/appointments",
            json={
                "client_name": "Cliente de carga",
                "client_phone": "31999990000",
                "service_id": SERVICE_ID,
                "date": random.choice(DAYS),
                "time": random.choice(TIMES),
            },
            name="POST /appointments",
            timeout=10,
            catch_response=True,
        ) as response:
            answers[response.status_code] += 1
            if response.status_code in (201, 409):
                response.success()
            else:
                response.failure(f"HTTP {response.status_code}")
