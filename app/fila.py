"""Fila de pedidos em PostgreSQL.

Um pedido em execução pertence a quem conhece o número da tentativa atual.
Se o prazo vence, outro worker assume com um número novo e o antigo perde o direito de gravar.
"""

import random
from dataclasses import dataclass
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb

ESPERA_MAXIMA = 300


@dataclass(frozen=True)
class Pedido:
    id: UUID
    livro: dict
    tentativa: int
    max_tentativas: int

    @property
    def ultima_tentativa(self) -> bool:
        return self.tentativa >= self.max_tentativas


def enfileirar(conexao: Connection, livro: dict) -> tuple[dict, bool]:
    """Devolve o pedido e se ele é novo. Se já houver um ativo para o ISBN, devolve o existente."""
    while True:
        novo = conexao.execute(
            """INSERT INTO pedidos (isbn, livro) VALUES (%s, %s)
               ON CONFLICT (isbn) WHERE situacao <> 'falhou' DO NOTHING
               RETURNING *""",
            (livro["isbn"], Jsonb(livro)),
        ).fetchone()
        if novo:
            return novo, True
        existente = conexao.execute(
            "SELECT * FROM pedidos WHERE isbn = %s AND situacao <> 'falhou'", (livro["isbn"],)
        ).fetchone()
        # Só não existe se falhou entre os dois comandos. Nesse caso, insere de novo.
        if existente:
            return existente, False


def pegar(conexao: Connection, prazo_segundos: int) -> Pedido | None:
    """Reserva o próximo pedido: um que está na hora ou um que foi abandonado."""
    with conexao.transaction():
        linha = conexao.execute(
            """SELECT * FROM pedidos
               WHERE (situacao = 'na_fila' AND executar_apos <= now())
                  OR (situacao = 'executando' AND prazo < now())
               ORDER BY executar_apos, criado_em
               LIMIT 1
               FOR UPDATE SKIP LOCKED"""
        ).fetchone()
        if not linha:
            return None

        if linha["situacao"] == "executando":
            conexao.execute(
                """UPDATE tentativas SET fim = now(), resultado = 'interrompida', erro = 'O worker parou de responder.'
                   WHERE pedido_id = %s AND numero = %s""",
                (linha["id"], linha["tentativas"]),
            )
            if linha["tentativas"] >= linha["max_tentativas"]:
                conexao.execute(
                    "UPDATE pedidos SET situacao = 'falhou', finalizado_em = now() WHERE id = %s", (linha["id"],)
                )
                return None

        numero = linha["tentativas"] + 1
        conexao.execute(
            """UPDATE pedidos SET situacao = 'executando', tentativas = %s,
                      prazo = now() + make_interval(secs => %s)
               WHERE id = %s""",
            (numero, prazo_segundos, linha["id"]),
        )
        conexao.execute("INSERT INTO tentativas (pedido_id, numero) VALUES (%s, %s)", (linha["id"], numero))
    return Pedido(linha["id"], linha["livro"], numero, linha["max_tentativas"])


def concluir(conexao: Connection, pedido: Pedido, codigo: str, ja_existia: bool) -> bool:
    return _encerrar(
        conexao, pedido, "sucesso", None, None,
        "situacao = 'concluido', finalizado_em = now(), codigo = %s, ja_existia = %s", (codigo, ja_existia),
    )


def falhar(conexao: Connection, pedido: Pedido, erro: str, captura: str | None, definitiva: bool) -> bool:
    return _encerrar(
        conexao, pedido, "falha_definitiva" if definitiva else "falha_temporaria", erro, captura,
        "situacao = 'falhou', finalizado_em = now()", (),
    )


def adiar(conexao: Connection, pedido: Pedido, erro: str, captura: str | None, espera: float) -> bool:
    return _encerrar(
        conexao, pedido, "falha_temporaria", erro, captura,
        "situacao = 'na_fila', executar_apos = now() + make_interval(secs => %s)", (espera,),
    )


def calcular_espera(tentativa: int, base: float) -> float:
    """Dobra a cada falha, até o máximo. O sorteio evita que vários pedidos voltem no mesmo instante."""
    return min(base * 2 ** (tentativa - 1), ESPERA_MAXIMA) * random.uniform(1, 1.25)  # noqa: S311 - não é segredo


def _encerrar(conexao, pedido, resultado, erro, captura, mudanca, valores) -> bool:
    """Grava o fim da tentativa. Devolve False se o pedido já passou para outro worker.

    `mudanca` é sempre um trecho fixo deste arquivo. Os valores vão separados, como parâmetros.
    """
    with conexao.transaction():
        mudou = conexao.execute(
            f"UPDATE pedidos SET {mudanca}, prazo = NULL"  # noqa: S608
            " WHERE id = %s AND situacao = 'executando' AND tentativas = %s",
            (*valores, pedido.id, pedido.tentativa),
        ).rowcount
        if not mudou:
            return False
        conexao.execute(
            """UPDATE tentativas SET fim = now(), resultado = %s, erro = %s, captura = %s
               WHERE pedido_id = %s AND numero = %s""",
            (resultado, erro, captura, pedido.id, pedido.tentativa),
        )
    return True
