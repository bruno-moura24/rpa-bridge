import secrets
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse
from fastapi.security import APIKeyHeader
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import fila
from app.banco import criar_tabelas
from app.config import ConfigApi
from app.livro import Livro

cabecalho_chave = APIKeyHeader(name="X-API-Key", auto_error=False)
Situacao = Literal["na_fila", "executando", "concluido", "falhou"]


def criar_api(config: ConfigApi) -> FastAPI:
    @asynccontextmanager
    async def ciclo_de_vida(api: FastAPI):
        opcoes = {"autocommit": True, "row_factory": dict_row}
        with ConnectionPool(config.banco_url, kwargs=opcoes, min_size=1, max_size=10) as conexoes:
            with conexoes.connection() as conexao:
                criar_tabelas(conexao)
            api.state.conexoes = conexoes
            yield

    def exigir_chave(chave: Annotated[str | None, Depends(cabecalho_chave)]) -> None:
        if not chave or not secrets.compare_digest(chave.encode(), config.api_chave.encode()):
            raise HTTPException(401, "Chave de acesso ausente ou inválida.")

    def usar_banco(request: Request):
        with request.app.state.conexoes.connection() as conexao:
            yield conexao

    Conexao = Annotated[Connection, Depends(usar_banco)]

    api = FastAPI(
        title="rpa-bridge",
        description="Cadastra livros em um sistema que só funciona pela tela.",
        version="1.1.0",
        lifespan=ciclo_de_vida,
    )

    @api.get("/saude", tags=["Serviço"])
    def saude(conexao: Conexao):
        conexao.execute("SELECT 1")
        return {"situacao": "ok"}

    @api.post("/livros", status_code=202, tags=["Pedidos"], dependencies=[Depends(exigir_chave)])
    def pedir_cadastro(livro: Livro, response: Response, conexao: Conexao):
        """Coloca o cadastro na fila. Repetir o mesmo livro devolve o pedido que já existe."""
        dados = livro.model_dump()
        pedido, novo = fila.enfileirar(conexao, dados)
        if not novo:
            if pedido["livro"] != dados:
                raise HTTPException(409, f"Já existe um pedido para este ISBN com outros dados: {pedido['id']}")
            response.status_code = 200
        response.headers["Location"] = f"/pedidos/{pedido['id']}"
        return {"id": pedido["id"], "situacao": pedido["situacao"]}

    @api.get("/pedidos", tags=["Pedidos"], dependencies=[Depends(exigir_chave)])
    def listar(
        conexao: Conexao,
        situacao: Situacao | None = None,
        limite: Annotated[int, Query(ge=1, le=100)] = 20,
    ):
        """Pedidos mais recentes primeiro, com o erro da última tentativa."""
        return conexao.execute(
            """SELECT p.id, p.isbn, p.livro->>'titulo' AS titulo, p.situacao, p.tentativas,
                      t.erro AS ultimo_erro, p.criado_em, p.finalizado_em
               FROM pedidos p
               LEFT JOIN tentativas t ON t.pedido_id = p.id AND t.numero = p.tentativas
               WHERE %(situacao)s::text IS NULL OR p.situacao = %(situacao)s
               ORDER BY p.criado_em DESC, p.id
               LIMIT %(limite)s""",
            {"situacao": situacao, "limite": limite},
        ).fetchall()

    @api.get("/pedidos/{id}", tags=["Pedidos"], dependencies=[Depends(exigir_chave)])
    def consultar(id: UUID, conexao: Conexao):
        pedido = conexao.execute("SELECT * FROM pedidos WHERE id = %s", (id,)).fetchone()
        if not pedido:
            raise HTTPException(404, "Pedido não encontrado.")
        tentativas = conexao.execute(
            "SELECT * FROM tentativas WHERE pedido_id = %s ORDER BY numero", (id,)
        ).fetchall()
        return {
            "id": id,
            "situacao": pedido["situacao"],
            "livro": pedido["livro"],
            "codigo": pedido["codigo"],
            "ja_existia": pedido["ja_existia"],
            "proxima_tentativa": pedido["executar_apos"] if pedido["situacao"] == "na_fila" else None,
            "criado_em": pedido["criado_em"],
            "finalizado_em": pedido["finalizado_em"],
            "tentativas": [
                {
                    "numero": t["numero"],
                    "inicio": t["inicio"],
                    "fim": t["fim"],
                    "resultado": t["resultado"],
                    "erro": t["erro"],
                    "captura": f"/pedidos/{id}/tentativas/{t['numero']}/captura" if t["captura"] else None,
                }
                for t in tentativas
            ],
        }

    @api.get("/pedidos/{id}/tentativas/{numero}/captura", tags=["Pedidos"], dependencies=[Depends(exigir_chave)])
    def ver_captura(id: UUID, numero: int, conexao: Conexao):
        """Print da tela no momento da falha."""
        tentativa = conexao.execute(
            "SELECT captura FROM tentativas WHERE pedido_id = %s AND numero = %s", (id, numero)
        ).fetchone()
        arquivo = config.capturas / tentativa["captura"] if tentativa and tentativa["captura"] else None
        if not arquivo or not arquivo.is_file():
            raise HTTPException(404, "Captura não encontrada.")
        return FileResponse(arquivo, media_type="image/png")

    return api


def criar_do_ambiente() -> FastAPI:
    return criar_api(ConfigApi())
