"""Conexão, transações e esquema do banco SQLite."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS services (
    id               INTEGER PRIMARY KEY,
    name             TEXT    NOT NULL UNIQUE,
    description      TEXT    NOT NULL,
    price            REAL    NOT NULL CHECK (price >= 0),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0)
);

CREATE TABLE IF NOT EXISTS appointments (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    client_name  TEXT    NOT NULL,
    client_phone TEXT    NOT NULL,
    service_id   INTEGER NOT NULL REFERENCES services (id),
    starts_at    TEXT    NOT NULL,
    ends_at      TEXT    NOT NULL,
    status       TEXT    NOT NULL CHECK (status IN ('CONFIRMED', 'CANCELLED')),
    created_at   TEXT    NOT NULL,
    cancelled_at TEXT
);

-- RN14: a chave primária impede que a mesma chave crie dois agendamentos
CREATE TABLE IF NOT EXISTS idempotency_keys (
    idempotency_key TEXT    PRIMARY KEY,
    fingerprint     TEXT    NOT NULL,
    appointment_id  INTEGER NOT NULL REFERENCES appointments (id)
);

CREATE INDEX IF NOT EXISTS idx_appointments_active_period
    ON appointments (status, starts_at, ends_at);

-- Listagem e filtro por data sem o status
CREATE INDEX IF NOT EXISTS idx_appointments_starts_at
    ON appointments (starts_at);
"""

# (id, nome, descrição, preço em reais, duração em minutos)
DEFAULT_SERVICES = [
    (1, "Corte masculino", "Corte com tesoura ou máquina", 40.0, 30),
    (2, "Barba", "Modelagem de barba com toalha quente", 30.0, 30),
    (3, "Corte e barba", "Combo de corte masculino e barba", 65.0, 60),
    (4, "Sobrancelha", "Design de sobrancelha", 15.0, 15),
    (5, "Coloração", "Aplicação de tintura no cabelo", 90.0, 90),
]


def connect() -> sqlite3.Connection:
    # isolation_level=None: as transações são abertas explicitamente em transaction().
    # timeout: busy_timeout do SQLite, o tempo de espera na fila de escrita antes do 503.
    connection = sqlite3.connect(
        config.database_path(),
        timeout=config.database_timeout(),
        isolation_level=None,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def reading() -> Iterator[sqlite3.Connection]:
    """Conexão para consultas, sempre fechada ao final."""
    connection = connect()
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """Transação de escrita atômica.

    BEGIN IMMEDIATE reserva a escrita antes da verificação de conflito, de modo
    que duas requisições simultâneas não consigam ocupar o mesmo horário.
    Qualquer exceção desfaz tudo o que foi feito dentro do bloco.
    """
    connection = connect()
    try:
        connection.execute("BEGIN IMMEDIATE")
        try:
            yield connection
            connection.execute("COMMIT")
        except BaseException:
            connection.rollback()
            raise
    finally:
        connection.close()


def init_db() -> None:
    """Cria as tabelas e cadastra os serviços iniciais, sem apagar dados."""
    Path(config.database_path()).parent.mkdir(parents=True, exist_ok=True)
    with reading() as connection:
        # WAL: leituras não esperam a escrita em andamento. Fica gravado no arquivo do banco.
        connection.execute("PRAGMA journal_mode = WAL")
        connection.executescript(SCHEMA)
        connection.executemany(
            "INSERT OR IGNORE INTO services "
            "(id, name, description, price, duration_minutes) VALUES (?, ?, ?, ?, ?)",
            DEFAULT_SERVICES,
        )
