"""Acesso aos dados. Somente SQL, sem regras de negócio."""

import sqlite3
from datetime import date, datetime

CONFIRMED = "CONFIRMED"
CANCELLED = "CANCELLED"

_APPOINTMENT_COLUMNS = """
    a.id, a.client_name, a.client_phone, a.service_id, s.name AS service_name,
    a.starts_at, a.ends_at, a.status, a.created_at, a.cancelled_at
    FROM appointments a JOIN services s ON s.id = a.service_id
"""


def to_db(moment: datetime) -> str:
    """Formato ISO 8601, que preserva a ordem cronológica na comparação de textos."""
    return moment.isoformat(sep="T", timespec="seconds")


def list_services(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    return connection.execute("SELECT * FROM services ORDER BY id").fetchall()


def get_service(connection: sqlite3.Connection, service_id: int) -> sqlite3.Row | None:
    return connection.execute("SELECT * FROM services WHERE id = ?", (service_id,)).fetchone()


def find_active_between(
    connection: sqlite3.Connection, start: datetime, end: datetime
) -> list[sqlite3.Row]:
    """Agendamentos ativos que se sobrepõem ao intervalo [start, end)."""
    return connection.execute(
        "SELECT id, starts_at, ends_at FROM appointments "
        "WHERE status = ? AND starts_at < ? AND ends_at > ? ORDER BY starts_at",
        (CONFIRMED, to_db(end), to_db(start)),
    ).fetchall()


def insert_appointment(
    connection: sqlite3.Connection,
    *,
    client_name: str,
    client_phone: str,
    service_id: int,
    start: datetime,
    end: datetime,
    created_at: datetime,
) -> int:
    cursor = connection.execute(
        "INSERT INTO appointments (client_name, client_phone, service_id, "
        "starts_at, ends_at, status, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            client_name,
            client_phone,
            service_id,
            to_db(start),
            to_db(end),
            CONFIRMED,
            to_db(created_at),
        ),
    )
    return cursor.lastrowid


def get_appointment(connection: sqlite3.Connection, appointment_id: int) -> sqlite3.Row | None:
    return connection.execute(
        f"SELECT {_APPOINTMENT_COLUMNS} WHERE a.id = ?", (appointment_id,)
    ).fetchone()


def list_appointments(
    connection: sqlite3.Connection,
    *,
    day: date | None,
    status: str | None,
    limit: int,
    offset: int,
) -> list[sqlite3.Row]:
    filters, params = [], []
    if day:
        # Intervalo, para o índice ser usado. 24:00:00 é o fim do dia na ISO 8601 e
        # dispensa calcular o dia seguinte, que não existe para 9999-12-31.
        filters.append("a.starts_at >= ? AND a.starts_at < ?")
        params += [f"{day.isoformat()}T00:00:00", f"{day.isoformat()}T24:00:00"]
    if status:
        filters.append("a.status = ?")
        params.append(status)
    where = f"WHERE {' AND '.join(filters)}" if filters else ""
    return connection.execute(
        f"SELECT {_APPOINTMENT_COLUMNS} {where} ORDER BY a.starts_at, a.id LIMIT ? OFFSET ?",
        (*params, limit, offset),
    ).fetchall()


def mark_cancelled(
    connection: sqlite3.Connection, appointment_id: int, cancelled_at: datetime
) -> None:
    connection.execute(
        "UPDATE appointments SET status = ?, cancelled_at = ? WHERE id = ?",
        (CANCELLED, to_db(cancelled_at), appointment_id),
    )


def get_idempotency_key(connection: sqlite3.Connection, key: str) -> sqlite3.Row | None:
    return connection.execute(
        "SELECT fingerprint, appointment_id FROM idempotency_keys WHERE idempotency_key = ?",
        (key,),
    ).fetchone()


def insert_idempotency_key(
    connection: sqlite3.Connection, key: str, fingerprint: str, appointment_id: int
) -> None:
    connection.execute(
        "INSERT INTO idempotency_keys (idempotency_key, fingerprint, appointment_id) "
        "VALUES (?, ?, ?)",
        (key, fingerprint, appointment_id),
    )
