"""Erros de negócio, cada um com um código estável e um status HTTP."""


class BusinessError(Exception):
    status_code = 422
    code = "BUSINESS_ERROR"
    message = "A operação não é permitida."

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)
        self.message = message or self.message


class ServiceNotFound(BusinessError):
    status_code = 404
    code = "SERVICE_NOT_FOUND"
    message = "O serviço informado não está cadastrado."


class PastDate(BusinessError):
    code = "PAST_DATE"
    message = "Não é permitido agendar para uma data ou horário que já passou."


class TooFarAhead(BusinessError):
    code = "TOO_FAR_AHEAD"
    message = "Só é possível agendar com até 365 dias de antecedência."


class ClosedDay(BusinessError):
    code = "CLOSED_DAY"
    message = "A barbearia não abre aos domingos."


class OutsideBusinessHours(BusinessError):
    code = "OUTSIDE_BUSINESS_HOURS"
    message = "O atendimento é de segunda a sábado, das 08:00 às 18:00."


class InvalidTimeStep(BusinessError):
    code = "INVALID_TIME_STEP"
    message = "O horário deve começar em múltiplos de 15 minutos."


class TimeUnavailable(BusinessError):
    status_code = 409
    code = "TIME_UNAVAILABLE"
    message = "O horário não está disponível."


class AppointmentNotFound(BusinessError):
    status_code = 404
    code = "APPOINTMENT_NOT_FOUND"
    message = "Agendamento não encontrado."


class AlreadyCancelled(BusinessError):
    status_code = 409
    code = "ALREADY_CANCELLED"
    message = "Este agendamento já foi cancelado."


class CancellationTooLate(BusinessError):
    code = "CANCELLATION_TOO_LATE"
    message = "Só é possível cancelar antes do início do atendimento."


class IdempotencyKeyReused(BusinessError):
    code = "IDEMPOTENCY_KEY_REUSED"
    message = "Esta chave de idempotência já foi usada em um pedido diferente."
