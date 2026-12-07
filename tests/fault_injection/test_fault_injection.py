"""Cenários de Fault Injection (FI01 a FI08). Descrição e análise em docs/fault-injection.md."""

import logging
import sqlite3
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from app import config, database, repository, services
from tests.conftest import count_appointments, stored_appointments

pytestmark = pytest.mark.fault_injection

logger = logging.getLogger("fault_injection")


def inject(monkeypatch, target, name: str, error: Exception) -> list:
    """Troca a função por uma que sempre falha e conta quantas vezes foi chamada."""
    calls = []

    def broken(*args, **kwargs):
        calls.append(args)
        logger.warning("FALHA INJETADA em %s: %r", name, error)
        raise error

    monkeypatch.setattr(target, name, broken)
    return calls


def observe(response) -> None:
    logger.warning("RESPOSTA OBSERVADA: HTTP %s %s", response.status_code, response.json())


def observe_database() -> None:
    logger.warning("AGENDAMENTOS NO BANCO: %s", count_appointments())


def free_times(client, workday) -> list[str]:
    response = client.get(f"/appointments/availability?service_id=1&date={workday}")
    return response.json()["available_times"]


def test_fi01_excecao_ao_persistir_o_agendamento(client, book, workday, monkeypatch):
    """RF02: o banco falha no INSERT."""
    original = repository.insert_appointment
    calls = inject(
        monkeypatch,
        repository,
        "insert_appointment",
        sqlite3.OperationalError("disk I/O error"),
    )

    response = book()
    observe(response)
    observe_database()

    assert calls, "a falha precisa ter sido realmente acionada"
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "Retry-After" not in response.headers  # falha de disco não é passageira
    assert "disk I/O" not in response.text  # não expõe detalhe interno
    assert count_appointments() == 0

    monkeypatch.setattr(repository, "insert_appointment", original)  # fim da falha
    assert "10:00" in free_times(client, workday)
    assert book().status_code == 201  # recuperação após a falha


def test_fi02_falha_depois_do_insert_e_antes_do_commit(client, book, workday, monkeypatch):
    """RF02: a linha já foi escrita na transação quando o processamento quebra."""
    rows_inside_transaction = []

    def broken_read(connection, appointment_id):
        rows_inside_transaction.append(
            connection.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
        )
        logger.warning("FALHA INJETADA após o INSERT e antes do COMMIT")
        raise RuntimeError("falha entre o INSERT e o COMMIT")

    monkeypatch.setattr(repository, "get_appointment", broken_read)

    response = book()
    observe(response)
    observe_database()

    assert rows_inside_transaction == [1]  # o INSERT aconteceu de fato
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "COMMIT" not in response.text
    assert count_appointments() == 0  # ROLLBACK desfez o INSERT
    assert "10:00" in free_times(client, workday)


def test_fi03_falha_ao_atualizar_o_status_no_cancelamento(client, book, workday, monkeypatch):
    """RF04: o UPDATE é executado e a falha ocorre antes do COMMIT."""
    appointment_id = book().json()["id"]
    original = repository.mark_cancelled
    status_inside_transaction = []

    def update_then_fail(connection, *args):
        original(connection, *args)
        row = connection.execute("SELECT status FROM appointments WHERE id = ?", (appointment_id,))
        status_inside_transaction.append(row.fetchone()[0])
        logger.warning("FALHA INJETADA após o UPDATE do cancelamento")
        raise sqlite3.OperationalError("database or disk is full")

    monkeypatch.setattr(repository, "mark_cancelled", update_then_fail)

    response = client.patch(f"/appointments/{appointment_id}/cancel")
    observe(response)

    assert status_inside_transaction == ["CANCELLED"]  # o UPDATE aconteceu de fato
    assert response.status_code == 500
    stored = client.get(f"/appointments/{appointment_id}").json()
    logger.warning("ESTADO NO BANCO: status=%s", stored["status"])
    assert stored["status"] == "CONFIRMED"
    assert stored["cancelled_at"] is None
    assert "10:00" not in free_times(client, workday)  # horário continua ocupado
    assert book().status_code == 409

    monkeypatch.setattr(repository, "mark_cancelled", original)
    assert client.patch(f"/appointments/{appointment_id}/cancel").status_code == 200


def test_fi04_falha_na_verificacao_de_conflito(client, book, monkeypatch):
    """RF05/RN04: sem saber se há conflito, o sistema não pode confirmar."""
    assert book().status_code == 201
    calls = inject(
        monkeypatch,
        repository,
        "find_active_between",
        sqlite3.DatabaseError("database disk image is malformed"),
    )

    response = book(client_name="João Souza")
    observe(response)
    observe_database()

    assert calls
    assert response.status_code == 500
    assert "malformed" not in response.text
    assert count_appointments() == 1  # nenhum agendamento conflitante foi criado


def test_fi05_banco_bloqueado_por_outro_processo(client, book, monkeypatch):
    """Falha real, sem mock: outra conexão segura um bloqueio exclusivo no SQLite."""
    monkeypatch.setenv("DATABASE_TIMEOUT", "0.5")
    with closing(sqlite3.connect(config.database_path(), isolation_level=None)) as other:
        other.execute("BEGIN EXCLUSIVE")
        logger.warning("FALHA INJETADA: bloqueio exclusivo no arquivo do banco")

        write = book()
        read = client.get("/services")
        health = client.get("/health")
        for response in (write, read, health):
            observe(response)

        other.execute("ROLLBACK")

    # A escrita desiste com 503; as consultas continuam respondendo (modo WAL)
    assert [write.status_code, read.status_code, health.status_code] == [503, 200, 200]
    assert write.headers["Retry-After"] == "5"
    assert "locked" not in write.text  # não expõe detalhe interno
    observe_database()
    assert count_appointments() == 0
    assert book().status_code == 201  # recupera sozinho, sem reiniciar


def test_fi06_falha_depois_do_commit_perde_a_resposta(book, monkeypatch):
    """RF02: o dado é gravado, a resposta se perde e o cliente repete com a mesma chave."""
    key = {"Idempotency-Key": "fi06-pedido-1"}
    original = services.to_appointment
    inject(monkeypatch, services, "to_appointment", RuntimeError("erro ao montar a resposta"))

    first = book(headers=key)
    observe(first)
    observe_database()

    assert first.status_code == 500
    assert count_appointments() == 1  # o COMMIT já havia acontecido

    monkeypatch.setattr(services, "to_appointment", original)  # fim da falha
    retry = book(headers=key)
    observe(retry)
    observe_database()

    stored = stored_appointments()
    assert retry.status_code == 201
    assert len(stored) == 1  # sem duplicidade
    assert retry.json()["id"] == stored[0]["id"]  # o cliente recupera o próprio agendamento
    assert retry.json()["status"] == "CONFIRMED"


def test_fi07_falha_no_proprio_commit(book, monkeypatch):
    """RF02: tudo foi validado e escrito, e o banco falha ao confirmar."""
    original = database.connect
    rows_before_commit = []

    class CommitFails:
        """Conexão verdadeira em que só o comando COMMIT falha."""

        def __init__(self, connection):
            self._connection = connection

        def execute(self, sql, *args):
            if sql == "COMMIT":
                count = self._connection.execute("SELECT COUNT(*) FROM appointments")
                rows_before_commit.append(count.fetchone()[0])
                logger.warning("FALHA INJETADA no COMMIT")
                raise sqlite3.OperationalError("disk I/O error")
            return self._connection.execute(sql, *args)

        def __getattr__(self, name):
            return getattr(self._connection, name)

    key = {"Idempotency-Key": "fi07-pedido-1"}
    monkeypatch.setattr(database, "connect", lambda: CommitFails(original()))

    response = book(headers=key)
    observe(response)
    monkeypatch.setattr(database, "connect", original)  # fim da falha
    observe_database()

    assert rows_before_commit == [1]  # a falha ocorreu com o INSERT já feito
    assert response.status_code == 500
    assert "disk I/O" not in response.text
    assert count_appointments() == 0
    assert book(headers=key).status_code == 201  # a chave não ficou gravada pela metade
    assert count_appointments() == 1


def test_fi08_gravacao_lenta_alem_do_tempo_limite(client, book, monkeypatch):
    """RF02: um pedido demora dentro da transação mais do que o outro aceita esperar."""
    monkeypatch.setenv("DATABASE_TIMEOUT", "0.5")
    original = repository.find_active_between
    inside, release = threading.Event(), threading.Event()

    def slow_once(*args):
        if not inside.is_set():
            inside.set()
            logger.warning("FALHA INJETADA: consulta de conflito lenta dentro da transação")
            release.wait(timeout=10)
        return original(*args)

    monkeypatch.setattr(repository, "find_active_between", slow_once)

    with ThreadPoolExecutor(max_workers=1) as pool:
        slow_request = pool.submit(book)
        assert inside.wait(timeout=5)
        started = time.perf_counter()
        waiting = book(client_name="João Souza")  # mesmo horário do pedido lento
        waited = time.perf_counter() - started
        read_meanwhile = client.get("/services")
        release.set()
        slow = slow_request.result()

    observe(waiting)
    observe(slow)
    observe_database()

    assert waiting.status_code == 503
    assert waiting.headers["Retry-After"] == "5"
    assert "locked" not in waiting.text
    assert 0.4 <= waited < 5  # desistiu no tempo limite, sem ficar presa
    assert read_meanwhile.status_code == 200
    assert slow.status_code == 201
    assert [row["client_name"] for row in stored_appointments()] == ["Maria Silva"]
    assert book(client_name="João Souza").status_code == 409  # ao repetir, vê o horário ocupado
