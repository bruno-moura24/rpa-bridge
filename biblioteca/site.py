"""Acervo da Biblioteca Municipal de Vila Serena, um sistema fictício que só funciona pela tela.

De propósito, ele aceita o mesmo ISBN duas vezes e falha de vez em quando.
Os dados ficam em memória e somem quando o sistema reinicia.
"""

import os
import secrets
import time
from pathlib import Path
from typing import Annotated
from urllib.parse import urlencode

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from biblioteca.falhas import Falhas

SECOES = ["Literatura", "Ciências", "História", "Infantil", "Referência"]
paginas = Jinja2Templates(directory=Path(__file__).parent / "templates")


def criar_site(usuario: str, senha: str, falhas: Falhas | None = None) -> FastAPI:
    site = FastAPI(openapi_url=None)
    site.state.acervo = []
    site.state.falhas = falhas = falhas or Falhas()
    acervo: list[dict] = site.state.acervo
    sessoes: set[str] = set()

    def pagina(request: Request, nome: str, status: int = 200, **dados) -> HTMLResponse:
        return paginas.TemplateResponse(request, nome, dados, status_code=status)

    def ir_para_login() -> RedirectResponse:
        resposta = RedirectResponse("/login", status_code=303)
        resposta.delete_cookie("sessao")
        return resposta

    def barrar(request: Request, momento: str):
        """Devolve a resposta que impede a página de abrir, ou None se estiver tudo bem."""
        sessao = request.cookies.get("sessao")
        if sessao not in sessoes:
            return ir_para_login()
        falha = falhas.proxima(momento)
        request.state.falha = falha
        if falha == "erro":
            return pagina(request, "erro.html", 500)
        if falha == "sessao":
            sessoes.discard(sessao)
            return ir_para_login()
        if falha == "lento":
            time.sleep(falhas.segundos_lento)
        return None

    @site.get("/")
    def inicio():
        return RedirectResponse("/acervo", status_code=303)

    @site.get("/saude")
    def saude():
        return {"situacao": "ok"}

    @site.get("/login")
    def abrir_login(request: Request):
        return pagina(request, "login.html")

    @site.post("/login")
    def entrar(request: Request, usuario_: Annotated[str, Form(alias="usuario")] = "",
               senha_: Annotated[str, Form(alias="senha")] = ""):
        certo = secrets.compare_digest(usuario_.encode(), usuario.encode()) and \
            secrets.compare_digest(senha_.encode(), senha.encode())
        if not certo:
            return pagina(request, "login.html", 401, erro="Usuário ou senha inválidos.")
        sessao = secrets.token_urlsafe(16)
        sessoes.add(sessao)
        resposta = RedirectResponse("/acervo", status_code=303)
        resposta.set_cookie("sessao", sessao, httponly=True, samesite="lax")
        return resposta

    @site.get("/acervo")
    def listar(request: Request, isbn: str = "", novo: str = ""):
        if impedimento := barrar(request, "abrir"):
            return impedimento
        livros = [livro for livro in acervo if not isbn or livro["isbn"] == isbn.strip()]
        return pagina(request, "acervo.html", livros=livros[::-1], isbn=isbn, novo=novo)

    @site.get("/acervo/novo")
    def abrir_cadastro(request: Request):
        if impedimento := barrar(request, "abrir"):
            return impedimento
        return pagina(request, "novo.html", secoes=SECOES, livro={})

    @site.post("/acervo/novo")
    def salvar(request: Request, isbn: Annotated[str, Form()] = "", titulo: Annotated[str, Form()] = "",
               autor: Annotated[str, Form()] = "", ano: Annotated[str, Form()] = "",
               secao: Annotated[str, Form()] = ""):
        if impedimento := barrar(request, "salvar"):
            return impedimento
        livro = {"isbn": isbn.strip(), "titulo": titulo.strip(), "autor": autor.strip(), "ano": ano, "secao": secao}
        if not all(livro.values()) or secao not in SECOES:
            return pagina(request, "novo.html", 422, secoes=SECOES, livro=livro, erro="Preencha todos os campos.")
        if len(livro["titulo"]) > 120:
            return pagina(request, "novo.html", 422, secoes=SECOES, livro=livro,
                          erro="O título deve ter no máximo 120 caracteres.")
        livro["codigo"] = f"VS-{len(acervo) + 1:05d}"
        acervo.append(livro)
        if request.state.falha == "erro_depois_de_salvar":
            return pagina(request, "erro.html", 500)
        busca = urlencode({"isbn": livro["isbn"], "novo": livro["codigo"]})
        return RedirectResponse(f"/acervo?{busca}", status_code=303)

    return site


def criar_do_ambiente() -> FastAPI:
    return criar_site(
        os.environ["BIBLIOTECA_USUARIO"],
        os.environ["BIBLIOTECA_SENHA"],
        Falhas(taxa=float(os.getenv("BIBLIOTECA_TAXA_FALHA", "0"))),
    )
