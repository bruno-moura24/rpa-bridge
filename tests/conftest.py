import os
import threading
import time

import psycopg
import pytest
import uvicorn
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

from app.api import criar_api
from app.banco import conectar, criar_tabelas
from app.config import ConfigApi, ConfigRobo
from app.robo import Robo
from biblioteca.falhas import Falhas
from biblioteca.site import criar_site

CHAVE = "chave-de-teste"
USUARIO, SENHA = "robo", "senha-de-teste"


@pytest.fixture(scope="session")
def banco_url():
    """Banco separado, para os testes não apagarem os seus pedidos."""
    url = os.environ["BANCO_URL"]
    with psycopg.connect(url, autocommit=True) as conexao:
        conexao.execute("DROP DATABASE IF EXISTS rpa_testes WITH (FORCE)")
        conexao.execute("CREATE DATABASE rpa_testes")
    url_testes = make_conninfo(url, dbname="rpa_testes")
    with conectar(url_testes) as conexao:
        criar_tabelas(conexao)
    return url_testes


@pytest.fixture
def conexao(banco_url):
    with conectar(banco_url) as conexao:
        conexao.execute("TRUNCATE pedidos CASCADE")
        yield conexao


@pytest.fixture
def livro():
    return {
        "isbn": "9786500000016",
        "titulo": "O farol de Vila Serena",
        "autor": "Helena Prado",
        "ano": 2019,
        "secao": "Literatura",
    }


@pytest.fixture
def cliente(banco_url, conexao, tmp_path):
    config = ConfigApi(banco_url=banco_url, api_chave=CHAVE, capturas=tmp_path)
    with TestClient(criar_api(config), headers={"X-API-Key": CHAVE}) as cliente:
        yield cliente


@pytest.fixture(scope="session")
def servidor():
    """A biblioteca de verdade, em um servidor local. Só falha quando o teste pede."""
    site = criar_site(USUARIO, SENHA, Falhas(segundos_lento=2.5))
    servidor = uvicorn.Server(uvicorn.Config(site, port=0, log_level="warning"))
    linha = threading.Thread(target=servidor.run, daemon=True)
    linha.start()
    while not servidor.started:
        time.sleep(0.02)
    site.state.url = f"http://127.0.0.1:{servidor.servers[0].sockets[0].getsockname()[1]}"
    yield site
    servidor.should_exit = True
    linha.join()


@pytest.fixture
def biblioteca(servidor):
    servidor.state.acervo.clear()
    servidor.state.falhas.roteiro.clear()
    return servidor.state


@pytest.fixture(scope="session")
def robo(servidor):
    with Robo(servidor.state.url, USUARIO, SENHA, limite_segundos=1.5) as robo:
        yield robo


@pytest.fixture
def config_robo(banco_url, biblioteca, tmp_path):
    return ConfigRobo(
        banco_url=banco_url, capturas=tmp_path, espera_segundos=0,
        biblioteca_url=biblioteca.url, biblioteca_usuario=USUARIO, biblioteca_senha=SENHA,
    )
