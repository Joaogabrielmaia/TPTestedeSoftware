"""Regras de negócio. RN01 e RN12 (formato da entrada) são validadas em schemas.py."""

from datetime import date, datetime, time, timedelta
from hashlib import sha256

from app import config, database, errors, repository
from app.schemas import Appointment, AppointmentCreate, Availability, Service


def _minutes(moment: time) -> int:
    return moment.hour * 60 + moment.minute


def to_appointment(row) -> Appointment:
    return Appointment(**dict(row))


def _require_service(connection, service_id: int):
    service = repository.get_service(connection, service_id)
    if service is None:
        raise errors.ServiceNotFound()  # RN02
    return service


def list_services() -> list[Service]:
    with database.reading() as connection:
        return [Service(**dict(row)) for row in repository.list_services(connection)]


def _require_within_advance_limit(day: date, today: date) -> None:
    if (day - today).days > config.MAX_DAYS_AHEAD:
        raise errors.TooFarAhead()  # RN11


def _require_open_day(day: date) -> None:
    if day.weekday() not in config.WORKING_WEEKDAYS:
        raise errors.ClosedDay()  # RN08


def _validate_period(day: date, start_time: time, duration: int) -> tuple[datetime, datetime]:
    start = datetime.combine(day, start_time)
    now = config.now()
    if start <= now:
        raise errors.PastDate()  # RN03
    _require_within_advance_limit(day, now.date())
    _require_open_day(day)
    if start_time < config.OPENING_TIME or _minutes(start_time) + duration > _minutes(
        config.CLOSING_TIME
    ):
        raise errors.OutsideBusinessHours()  # RN08
    if start_time.minute % config.SLOT_MINUTES:
        raise errors.InvalidTimeStep()  # RN09
    return start, start + timedelta(minutes=duration)


def _fingerprint(data: AppointmentCreate) -> str:
    """Resumo do pedido já validado, para comparar repetições da mesma chave."""
    return sha256(data.model_dump_json().encode()).hexdigest()


def _previous_appointment(connection, key: str, fingerprint: str) -> int | None:
    """RN14: id já criado com esta chave, se for o mesmo pedido."""
    previous = repository.get_idempotency_key(connection, key)
    if previous is None:
        return None
    if previous["fingerprint"] != fingerprint:
        raise errors.IdempotencyKeyReused()
    return previous["appointment_id"]


def _book(connection, data: AppointmentCreate) -> int:
    service = _require_service(connection, data.service_id)
    start, end = _validate_period(
        data.date, time.fromisoformat(data.time), service["duration_minutes"]
    )
    if repository.find_active_between(connection, start, end):
        raise errors.TimeUnavailable()  # RN04
    return repository.insert_appointment(
        connection,
        client_name=data.client_name,
        client_phone=data.client_phone,
        service_id=data.service_id,
        start=start,
        end=end,
        created_at=config.now(),
    )


def create_appointment(data: AppointmentCreate, key: str | None = None) -> Appointment:
    # RN07: validações e gravação na mesma transação; só há confirmação após o COMMIT.
    with database.transaction() as connection:
        fingerprint = _fingerprint(data) if key else ""
        appointment_id = _previous_appointment(connection, key, fingerprint) if key else None
        if appointment_id is None:
            appointment_id = _book(connection, data)
            if key:
                repository.insert_idempotency_key(connection, key, fingerprint, appointment_id)
        row = repository.get_appointment(connection, appointment_id)
    return to_appointment(row)


def get_appointment(appointment_id: int) -> Appointment:
    with database.reading() as connection:
        row = repository.get_appointment(connection, appointment_id)
    if row is None:
        raise errors.AppointmentNotFound()
    return to_appointment(row)


def list_appointments(
    day: date | None, status: str | None, limit: int, offset: int
) -> list[Appointment]:
    with database.reading() as connection:
        rows = repository.list_appointments(
            connection,
            day=day,
            status=status,
            limit=limit,
            offset=offset,
        )
    return [to_appointment(row) for row in rows]


def cancel_appointment(appointment_id: int) -> Appointment:
    with database.transaction() as connection:
        current = repository.get_appointment(connection, appointment_id)
        if current is None:
            raise errors.AppointmentNotFound()  # RN05
        if current["status"] == repository.CANCELLED:
            raise errors.AlreadyCancelled()  # RN05
        now = config.now()
        if now >= datetime.fromisoformat(current["starts_at"]):
            raise errors.CancellationTooLate()  # RN10
        # RN06: o horário é liberado porque só agendamentos CONFIRMED geram conflito.
        repository.mark_cancelled(connection, appointment_id, now)
        row = repository.get_appointment(connection, appointment_id)
    return to_appointment(row)


def get_availability(service_id: int, day: date) -> Availability:
    """RF05: horários de início livres para o serviço na data."""
    now = config.now()
    if day < now.date():
        raise errors.PastDate()
    _require_within_advance_limit(day, now.date())
    _require_open_day(day)

    with database.reading() as connection:
        duration = _require_service(connection, service_id)["duration_minutes"]
        opening = datetime.combine(day, config.OPENING_TIME)
        closing = datetime.combine(day, config.CLOSING_TIME)
        busy = [
            (
                datetime.fromisoformat(row["starts_at"]),
                datetime.fromisoformat(row["ends_at"]),
            )
            for row in repository.find_active_between(connection, opening, closing)
        ]
        available: list[str] = []
        start = opening
        while start + timedelta(minutes=duration) <= closing:
            end = start + timedelta(minutes=duration)
            if start > now and not any(s < end and e > start for s, e in busy):
                available.append(start.strftime("%H:%M"))
            start += timedelta(minutes=config.SLOT_MINUTES)

    return Availability(
        date=day,
        service_id=service_id,
        duration_minutes=duration,
        available_times=available,
    )
