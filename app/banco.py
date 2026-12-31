import psycopg
from psycopg.rows import dict_row

ESQUEMA = """
CREATE TABLE IF NOT EXISTS pedidos (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    isbn              text NOT NULL,
    livro             jsonb NOT NULL,
    situacao          text NOT NULL DEFAULT 'na_fila'
                      CHECK (situacao IN ('na_fila', 'executando', 'concluido', 'falhou')),
    tentativas        int NOT NULL DEFAULT 0,
    max_tentativas    int NOT NULL DEFAULT 5,
    executar_apos     timestamptz NOT NULL DEFAULT now(),
    prazo             timestamptz,
    codigo            text,
    ja_existia        boolean,
    criado_em         timestamptz NOT NULL DEFAULT now(),
    finalizado_em     timestamptz
);

-- Só um pedido ativo por ISBN. Um pedido que falhou libera o ISBN para um novo envio.
CREATE UNIQUE INDEX IF NOT EXISTS pedidos_isbn_ativo ON pedidos (isbn) WHERE situacao <> 'falhou';
CREATE INDEX IF NOT EXISTS pedidos_pendentes ON pedidos (executar_apos) WHERE situacao IN ('na_fila', 'executando');

CREATE TABLE IF NOT EXISTS tentativas (
    pedido_id   uuid NOT NULL REFERENCES pedidos ON DELETE CASCADE,
    numero      int NOT NULL,
    inicio      timestamptz NOT NULL DEFAULT now(),
    fim         timestamptz,
    resultado   text CHECK (resultado IN ('sucesso', 'falha_temporaria', 'falha_definitiva', 'interrompida')),
    erro        text,
    captura     text,
    PRIMARY KEY (pedido_id, numero)
);
"""


def conectar(url: str) -> psycopg.Connection:
    return psycopg.connect(url, autocommit=True, row_factory=dict_row)


def criar_tabelas(conexao: psycopg.Connection) -> None:
    # A API e os workers podem iniciar juntos: a trava faz um esperar o outro.
    with conexao.transaction():
        conexao.execute("SELECT pg_advisory_xact_lock(7201)")
        conexao.execute(ESQUEMA)
