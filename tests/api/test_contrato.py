"""Contrato da API: formato dos erros e o que o Swagger declara."""

import pytest


@pytest.mark.parametrize(
    ("method", "path", "body", "status", "code", "message"),
    [
        ("GET", "/nada", None, 404, "ROUTE_NOT_FOUND", "Rota não encontrada."),
        (
            "DELETE",
            "/appointments",
            None,
            405,
            "METHOD_NOT_ALLOWED",
            "Método não permitido para esta rota.",
        ),
        (
            "POST",
            "/appointments",
            "[" * 100_000,
            400,
            "INVALID_BODY",
            "Não foi possível ler o corpo da requisição.",
        ),
    ],
    ids=["rota inexistente", "método não permitido", "json aninhado demais"],
)
def test_erros_do_framework_seguem_o_formato_da_api(
    client, method, path, body, status, code, message
):
    response = client.request(
        method, path, content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == status
    assert response.json() == {"error": {"code": code, "message": message}}


def test_metodo_nao_permitido_informa_os_metodos_aceitos(client):
    response = client.delete("/appointments")

    assert response.headers["Allow"] == "GET, POST"


# Todos os status que cada rota pode devolver
DOCUMENTED_STATUS = {
    ("get", "/health"): {200, 500, 503},
    ("get", "/services"): {200, 500, 503},
    ("post", "/appointments"): {201, 400, 404, 409, 422, 500, 503},
    ("get", "/appointments"): {200, 422, 500, 503},
    ("get", "/appointments/availability"): {200, 404, 422, 500, 503},
    ("get", "/appointments/{appointment_id}"): {200, 404, 422, 500, 503},
    ("patch", "/appointments/{appointment_id}/cancel"): {200, 404, 409, 422, 500, 503},
}


def test_swagger_declara_os_status_de_todas_as_rotas(client):
    paths = client.get("/openapi.json").json()["paths"]

    declared = {
        (method, path): {int(status) for status in operation["responses"]}
        for path, operations in paths.items()
        for method, operation in operations.items()
    }

    assert declared == DOCUMENTED_STATUS


def test_swagger_descreve_todo_erro_no_formato_da_api(client):
    paths = client.get("/openapi.json").json()["paths"]

    for operations in paths.values():
        for operation in operations.values():
            for status, response in operation["responses"].items():
                if int(status) >= 400:
                    schema = response["content"]["application/json"]["schema"]
                    assert schema == {"$ref": "#/components/schemas/ErrorResponse"}


@pytest.mark.parametrize(
    "body",
    ['{"client_name": "Maria",', "isto não é json", "{'service_id': 1}"],
    ids=["cortado", "texto solto", "aspas simples"],
)
def test_json_invalido_tem_mensagem_em_portugues(client, body):
    response = client.post(
        "/appointments",
        content=body.encode(),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "O corpo da requisição não é um JSON válido.",
        }
    }


def test_swagger_descreve_a_rota_de_saude_como_as_demais(client):
    operation = client.get("/openapi.json").json()["paths"]["/health"]["get"]

    assert operation["summary"] == "Verificar se a API está no ar"
    schema = operation["responses"]["200"]["content"]["application/json"]["schema"]
    assert schema == {"$ref": "#/components/schemas/Health"}
