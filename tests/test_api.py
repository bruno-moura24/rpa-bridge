import pytest

from app import fila


def test_aceita_o_pedido_e_responde_na_hora(cliente, livro):
    resposta = cliente.post("/livros", json=livro)
    assert resposta.status_code == 202
    pedido = cliente.get(resposta.headers["Location"]).json()
    assert pedido["situacao"] == "na_fila"
    assert pedido["livro"] == livro
    assert pedido["tentativas"] == []


@pytest.mark.parametrize("chave", ["", "errada", "não-ascii-é".encode()])
def test_exige_a_chave_de_acesso(cliente, livro, chave):
    assert cliente.post("/livros", json=livro, headers={"X-API-Key": chave}).status_code == 401
    assert cliente.get(f"/pedidos/{'0' * 32}", headers={"X-API-Key": chave}).status_code == 401
    assert cliente.get("/pedidos", headers={"X-API-Key": chave}).status_code == 401


def test_repetir_o_envio_devolve_o_mesmo_pedido(cliente, livro):
    primeiro = cliente.post("/livros", json=livro)
    repetido = cliente.post("/livros", json=livro | {"isbn": "978-65-00-00001-6"})
    assert repetido.status_code == 200
    assert repetido.json()["id"] == primeiro.json()["id"]


def test_mesmo_isbn_com_outros_dados_e_conflito(cliente, livro):
    cliente.post("/livros", json=livro)
    assert cliente.post("/livros", json=livro | {"titulo": "Outro"}).status_code == 409


@pytest.mark.parametrize("campo, valor", [
    ("isbn", "9786500000017"),
    ("isbn", "123"),
    ("isbn", "٩٧٨٦٥٠٠٠٠٠٠١٦"),
    ("titulo", "   "),
    ("titulo", "a\u0000b"),
    ("autor", "a\nb"),
    ("ano", 3000),
    ("ano", 1200),
    ("extra", "x"),
])
def test_recusa_dados_invalidos(cliente, livro, campo, valor):
    assert cliente.post("/livros", json=livro | {campo: valor}).status_code == 422


def test_pedido_e_captura_inexistentes(cliente):
    assert cliente.get(f"/pedidos/{'0' * 32}").status_code == 404
    assert cliente.get(f"/pedidos/{'0' * 32}/tentativas/1/captura").status_code == 404


def test_lista_os_pedidos_mais_recentes_primeiro(cliente, conexao, livro):
    assert cliente.get("/pedidos").json() == []
    antigo, _ = fila.enfileirar(conexao, livro)
    recente, _ = fila.enfileirar(conexao, livro | {"isbn": "9786500000023", "titulo": "Outro"})

    pedidos = cliente.get("/pedidos").json()
    assert [p["id"] for p in pedidos] == [str(recente["id"]), str(antigo["id"])]
    assert pedidos[1].pop("criado_em")
    assert pedidos[1] == {
        "id": str(antigo["id"]),
        "isbn": livro["isbn"],
        "titulo": livro["titulo"],
        "situacao": "na_fila",
        "tentativas": 0,
        "ultimo_erro": None,
        "finalizado_em": None,
    }


def test_filtra_os_pedidos_por_situacao(cliente, conexao, livro):
    def pegar(isbn):
        fila.enfileirar(conexao, livro | {"isbn": isbn})
        return fila.pegar(conexao, 60)

    fila.falhar(conexao, pegar("falhou"), "seção errada", None, True)
    fila.concluir(conexao, pegar("concluido"), "VS-00001", False)
    pegar("executando")
    fila.adiar(conexao, pegar("na_fila"), "fora do ar", None, espera=60)

    def listar(situacao):
        pedidos = cliente.get("/pedidos", params={"situacao": situacao}).json()
        return [(p["isbn"], p["situacao"], p["ultimo_erro"]) for p in pedidos]

    assert listar("falhou") == [("falhou", "falhou", "seção errada")]
    assert listar("concluido") == [("concluido", "concluido", None)]
    assert listar("executando") == [("executando", "executando", None)]
    assert listar("na_fila") == [("na_fila", "na_fila", "fora do ar")]
    assert len(cliente.get("/pedidos").json()) == 4


def test_lista_mostra_so_o_erro_da_ultima_tentativa(cliente, conexao, livro):
    fila.enfileirar(conexao, livro)
    fila.adiar(conexao, fila.pegar(conexao, 60), "fora do ar", None, espera=0)
    assert cliente.get("/pedidos").json()[0]["ultimo_erro"] == "fora do ar"

    fila.concluir(conexao, fila.pegar(conexao, 60), "VS-00001", False)
    [pedido] = cliente.get("/pedidos").json()
    assert (pedido["tentativas"], pedido["ultimo_erro"]) == (2, None)
    assert pedido["finalizado_em"]


def test_lista_tem_limite(cliente, conexao, livro):
    for numero in range(101):
        fila.enfileirar(conexao, livro | {"isbn": str(numero)})
    assert len(cliente.get("/pedidos").json()) == 20
    assert [p["isbn"] for p in cliente.get("/pedidos?limite=2").json()] == ["100", "99"]
    assert len(cliente.get("/pedidos?limite=100").json()) == 100


@pytest.mark.parametrize("filtro", ["situacao=pendente", "situacao=", "limite=0", "limite=101", "limite=x"])
def test_recusa_filtro_invalido(cliente, filtro):
    assert cliente.get(f"/pedidos?{filtro}").status_code == 422
