"""Gravação simultânea: 300 agendamentos diferentes, 30 ao mesmo tempo, em 10 rodadas.

Cada rodada começa com a API recriada e o banco vazio. O resultado de cada uma é
salvo em performance/results/.

Uso (na raiz do projeto, com o Docker aberto):
    python performance/concurrency_check.py <rotulo>
"""

import json
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

from run_experiments import RESULTS, compose

URL = "http://localhost:8000/appointments"
ROUNDS, REQUESTS, CONCURRENT = 10, 300, 30


def slots() -> list[tuple[str, str]]:
    """Um horário diferente para cada pedido, de hora em hora, a partir da semana que vem."""
    result, day = [], date.today() + timedelta(days=7)
    while len(result) < REQUESTS:
        if day.weekday() != 6:
            result += [(day.isoformat(), f"{hour:02d}:00") for hour in range(8, 18)]
        day += timedelta(days=1)
    return result[:REQUESTS]


def book(slot: tuple[str, str]) -> int:
    body = {
        "client_name": "Cliente de carga",
        "client_phone": "31999990000",
        "service_id": 1,
        "date": slot[0],
        "time": slot[1],
    }
    request = urllib.request.Request(
        URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code


def main(label: str) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    compose("build", "api")
    started = datetime.now()
    lines = [
        f"Gravação simultânea ({label})",
        f"Início: {started:%d/%m/%Y %H:%M:%S}",
        f"{REQUESTS} pedidos por rodada, {CONCURRENT} ao mesmo tempo, {ROUNDS} rodadas",
        "",
        "rodada | respostas por status | duração (s) | falhas de banco no log da API",
    ]
    total: Counter = Counter()
    for number in range(1, ROUNDS + 1):
        compose("down", "--volumes")
        compose("up", "--detach", "--wait", "api")
        begin = time.perf_counter()
        with ThreadPoolExecutor(CONCURRENT) as pool:
            codes = Counter(pool.map(book, slots()))
        elapsed = time.perf_counter() - begin
        log = compose("logs", "api")
        errors = [line for line in log.splitlines() if "Falha no banco" in line]
        total.update(codes)
        lines.append(f"{number} | {dict(codes)} | {elapsed:.1f} | {len(errors)}")
        lines += [f"    {line.split('|', 1)[-1].strip()}" for line in errors[:3]]
        print(lines[-1 - len(errors[:3])], flush=True)
    compose("down", "--volumes")

    lines += ["", f"Total: {dict(total)}"]
    path = RESULTS / f"concorrencia_gravacao_{label}_{started:%Y%m%d_%H%M%S}.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Total: {dict(total)}\nSalvo em {path.name}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "execucao")
