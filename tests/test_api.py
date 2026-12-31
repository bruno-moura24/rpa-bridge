import pytest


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
