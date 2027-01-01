"""Pega pedidos na fila e entrega ao robô, um por vez. Para atender mais, rode mais workers."""

import logging
import signal
import time

import psycopg

from app import fila
from app.banco import conectar, criar_tabelas
from app.config import ConfigRobo
from app.robo import FalhaDefinitiva, Robo

log = logging.getLogger("worker")
PAUSA_SEM_PEDIDOS = 1


def executar_um(conexao: psycopg.Connection, robo: Robo, config: ConfigRobo) -> bool:
    """Executa um pedido, se houver. Devolve False quando a fila está vazia."""
    pedido = fila.pegar(conexao, config.prazo_segundos)
    if not pedido:
        return False

    contexto = f"pedido={pedido.id} tentativa={pedido.tentativa}/{pedido.max_tentativas}"
    log.info("%s iniciada", contexto)
    captura = config.capturas / f"{pedido.id}-{pedido.tentativa}.png"
    try:
        cadastro = robo.cadastrar(pedido.livro, captura)
    except Exception as erro:  # noqa: BLE001 - qualquer falha precisa ficar registrada no pedido
        definitiva = isinstance(erro, FalhaDefinitiva)
        nome_captura = captura.name if captura.is_file() else None
        if definitiva or pedido.ultima_tentativa:
            valeu = fila.falhar(conexao, pedido, str(erro), nome_captura, definitiva)
            log.error("%s desistiu: %s", contexto, erro)
        else:
            espera = fila.calcular_espera(pedido.tentativa, config.espera_segundos)
            valeu = fila.adiar(conexao, pedido, str(erro), nome_captura, espera)
            log.warning("%s falhou, tenta de novo em %.0fs: %s", contexto, espera, erro)
    else:
        valeu = fila.concluir(conexao, pedido, cadastro.codigo, cadastro.ja_existia)
        log.info("%s concluída codigo=%s ja_existia=%s", contexto, cadastro.codigo, cadastro.ja_existia)
    if not valeu:
        log.warning("%s resultado descartado: outro worker assumiu o pedido", contexto)
    return True


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    config = ConfigRobo()
    parar = False

    def pedir_parada(*_):
        nonlocal parar
        parar = True
        log.info("parando depois do pedido atual")

    signal.signal(signal.SIGTERM, pedir_parada)
    signal.signal(signal.SIGINT, pedir_parada)

    with Robo(config.biblioteca_url, config.biblioteca_usuario, config.biblioteca_senha,
              config.limite_acao_segundos) as robo:
        while not parar:
            try:
                with conectar(config.banco_url) as conexao:
                    criar_tabelas(conexao)
                    log.info("esperando pedidos")
                    while not parar:
                        if not executar_um(conexao, robo, config):
                            time.sleep(PAUSA_SEM_PEDIDOS)
            except psycopg.OperationalError as erro:
                log.error("sem conexão com o banco, tenta de novo em 3s: %s", erro)
                time.sleep(3)


if __name__ == "__main__":
    main()
