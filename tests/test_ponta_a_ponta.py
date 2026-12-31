"""Do pedido na API até o livro no acervo, com navegador de verdade."""

import pytest

from app.robo import FalhaDefinitiva, Robo
from app.worker import executar_um


@pytest.fixture
def pedir(cliente, conexao, robo, config_robo):
    """Envia o livro, esvazia a fila e devolve como o pedido terminou."""
    def enviar(livro):
        endereco = cliente.post("/livros", json=livro).headers["Location"]
        while executar_um(conexao, robo, config_robo):
            pass
        return cliente.get(endereco).json()
    return enviar


def resultados(pedido):
    return [t["resultado"] for t in pedido["tentativas"]]


def test_cadastra_o_livro(pedir, biblioteca, livro):
    pedido = pedir(livro)
    assert pedido["situacao"] == "concluido"
    assert (pedido["codigo"], pedido["ja_existia"]) == ("VS-00001", False)
    assert biblioteca.acervo == [livro | {"ano": "2019", "codigo": "VS-00001"}]


@pytest.mark.parametrize("falha, mensagem", [
    (("abrir", "erro"), "erro 500"),
    (("abrir", "sessao"), "encerrou a sessão"),
    (("abrir", "lento"), "demorou demais"),
    (("salvar", "erro"), "erro 500"),
])
def test_tenta_de_novo_depois_de_falha_temporaria(pedir, biblioteca, cliente, livro, falha, mensagem):
    biblioteca.falhas.roteiro.append(falha)
    pedido = pedir(livro)
    assert resultados(pedido) == ["falha_temporaria", "sucesso"]
    assert mensagem in pedido["tentativas"][0]["erro"]
    assert len(biblioteca.acervo) == 1

    captura = cliente.get(pedido["tentativas"][0]["captura"])
    assert captura.content.startswith(b"\x89PNG")


def test_nao_duplica_quando_o_sistema_salva_e_falha_na_resposta(pedir, biblioteca, livro):
    biblioteca.falhas.roteiro.append(("salvar", "erro_depois_de_salvar"))
    pedido = pedir(livro)
    assert resultados(pedido) == ["falha_temporaria", "sucesso"]
    assert pedido["ja_existia"] is True
    assert len(biblioteca.acervo) == 1


def test_desiste_depois_da_ultima_tentativa(pedir, biblioteca, livro):
    biblioteca.falhas.roteiro.extend([("abrir", "erro")] * 5)
    pedido = pedir(livro)
    assert pedido["situacao"] == "falhou"
    assert resultados(pedido) == ["falha_temporaria"] * 5
    assert biblioteca.acervo == []


@pytest.mark.parametrize("mudanca, mensagem", [
    ({"secao": "Culinária"}, "não existe no sistema"),
    ({"titulo": "a" * 150}, "no máximo 120 caracteres"),
])
def test_nao_insiste_em_falha_definitiva(pedir, biblioteca, livro, mudanca, mensagem):
    pedido = pedir(livro | mudanca)
    assert pedido["situacao"] == "falhou"
    assert resultados(pedido) == ["falha_definitiva"]
    assert mensagem in pedido["tentativas"][0]["erro"]
    assert biblioteca.acervo == []


def test_nao_insiste_com_senha_errada(robo, biblioteca, livro, tmp_path):
    outro = Robo(biblioteca.url, "robo", "errada")
    outro._playwright, outro._navegador = robo._playwright, robo._navegador
    with pytest.raises(FalhaDefinitiva, match="usuário ou a senha"):
        outro.cadastrar(livro, tmp_path / "x.png")


def test_sistema_fora_do_ar_e_navegador_fechado(robo, livro, biblioteca, tmp_path):
    url, robo.url = robo.url, "http://127.0.0.1:9"
    try:
        with pytest.raises(Exception, match="navegador falhou"):
            robo.cadastrar(livro, tmp_path / "x.png")
    finally:
        robo.url = url
    robo._navegador.close()
    assert robo.cadastrar(livro, tmp_path / "y.png").codigo == "VS-00001"
