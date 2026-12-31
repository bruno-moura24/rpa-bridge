from concurrent.futures import ThreadPoolExecutor

from app import fila
from app.banco import conectar


def vencer_prazo(conexao):
    conexao.execute("UPDATE pedidos SET prazo = now() - interval '1 second' WHERE situacao = 'executando'")


def situacao(conexao):
    return conexao.execute("SELECT situacao FROM pedidos").fetchone()["situacao"]


def test_workers_simultaneos_nao_pegam_o_mesmo_pedido(conexao, banco_url, livro):
    for numero in range(40):
        fila.enfileirar(conexao, livro | {"isbn": str(numero)})

    def esvaziar(_):
        pegos = []
        with conectar(banco_url) as propria:
            while pedido := fila.pegar(propria, 60):
                pegos.append(pedido.id)
        return pegos

    with ThreadPoolExecutor(8) as workers:
        pegos = [id for lista in workers.map(esvaziar, range(8)) for id in lista]
    assert len(pegos) == len(set(pegos)) == 40


def test_envios_simultaneos_criam_um_pedido_so(conexao, banco_url, livro):
    def enviar(_):
        with conectar(banco_url) as propria:
            return fila.enfileirar(propria, livro)

    with ThreadPoolExecutor(8) as clientes:
        resultados = list(clientes.map(enviar, range(16)))
    assert len({pedido["id"] for pedido, _ in resultados}) == 1
    assert sum(novo for _, novo in resultados) == 1


def test_pedido_em_execucao_nao_e_pego_de_novo(conexao, livro):
    fila.enfileirar(conexao, livro)
    assert fila.pegar(conexao, 60)
    assert fila.pegar(conexao, 60) is None


def test_outro_worker_assume_pedido_abandonado(conexao, livro):
    fila.enfileirar(conexao, livro)
    antigo = fila.pegar(conexao, 60)
    vencer_prazo(conexao)
    atual = fila.pegar(conexao, 60)
    assert (atual.id, atual.tentativa) == (antigo.id, 2)

    # O worker antigo volta atrasado e não consegue sobrescrever nada.
    assert fila.falhar(conexao, antigo, "atrasado", None, True) is False
    assert situacao(conexao) == "executando"
    assert fila.concluir(conexao, atual, "VS-00001", False) is True

    resultados = conexao.execute("SELECT resultado FROM tentativas ORDER BY numero").fetchall()
    assert [r["resultado"] for r in resultados] == ["interrompida", "sucesso"]


def test_pedido_abandonado_na_ultima_tentativa_falha(conexao, livro):
    fila.enfileirar(conexao, livro)
    conexao.execute("UPDATE pedidos SET max_tentativas = 1")
    fila.pegar(conexao, 60)
    vencer_prazo(conexao)
    assert fila.pegar(conexao, 60) is None
    assert situacao(conexao) == "falhou"


def test_pedido_adiado_respeita_a_espera(conexao, livro):
    fila.enfileirar(conexao, livro)
    fila.adiar(conexao, fila.pegar(conexao, 60), "fora do ar", None, espera=60)
    assert fila.pegar(conexao, 60) is None


def test_pedido_que_falhou_libera_o_isbn(conexao, livro):
    primeiro, _ = fila.enfileirar(conexao, livro)
    fila.falhar(conexao, fila.pegar(conexao, 60), "seção errada", None, True)
    segundo, novo = fila.enfileirar(conexao, livro)
    assert novo and segundo["id"] != primeiro["id"]


def test_espera_cresce_e_tem_limite():
    assert 5 <= fila.calcular_espera(1, 5) <= 6.25
    assert 20 <= fila.calcular_espera(3, 5) <= 25
    assert fila.calcular_espera(30, 5) <= fila.ESPERA_MAXIMA * 1.25
