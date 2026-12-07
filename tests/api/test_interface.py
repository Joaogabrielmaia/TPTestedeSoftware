"""Interface web: a página é servida pela própria API e não duplica as regras."""

import pytest


@pytest.mark.parametrize(
    ("path", "content_type"),
    [("/", "text/html"), ("/app.js", "text/javascript"), ("/style.css", "text/css")],
)
def test_arquivos_da_interface_sao_servidos(client, path, content_type):
    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"].startswith(content_type)


def test_pagina_inicial_carrega_os_arquivos_locais_e_aponta_para_o_swagger(client):
    page = client.get("/").text

    assert 'src="/app.js"' in page
    assert 'href="/style.css"' in page
    assert 'href="/docs"' in page
    assert "https://" not in page  # funciona sem internet


def test_interface_nao_aparece_no_swagger(client):
    paths = client.get("/openapi.json").json()["paths"]

    assert not {"/", "/app.js", "/style.css"} & set(paths)


def test_interface_nao_monta_html_com_dados_do_cliente(client):
    """O nome do cliente é texto livre: a tela só pode usar textContent."""
    script = client.get("/app.js").text

    for unsafe in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
        assert unsafe not in script


def test_metodo_nao_permitido_na_interface_segue_o_formato_de_erro(client):
    response = client.post("/")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"
    assert response.headers["allow"] == "GET"
