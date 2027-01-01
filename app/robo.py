"""Opera o sistema da biblioteca pela tela, como uma pessoa faria."""

from dataclasses import dataclass
from pathlib import Path
from typing import Self
from urllib.parse import urlparse

from playwright.sync_api import Browser, Error, Page, Playwright, Response, TimeoutError, sync_playwright


class FalhaTemporaria(Exception):
    """Vale tentar de novo: o sistema está fora do ar, lento ou encerrou a sessão."""


class FalhaDefinitiva(Exception):
    """Tentar de novo daria no mesmo: o pedido ou o acesso precisa ser corrigido."""


@dataclass(frozen=True)
class Cadastro:
    codigo: str
    ja_existia: bool


class Robo:
    def __init__(self, url: str, usuario: str, senha: str, limite_segundos: float = 5):
        self.url = url.rstrip("/")
        self.usuario = usuario
        self.senha = senha
        self.limite_ms = limite_segundos * 1000
        self._playwright: Playwright | None = None
        self._navegador: Browser | None = None

    def __enter__(self) -> Self:
        self._playwright = sync_playwright().start()
        return self

    def __exit__(self, *_) -> None:
        if self._navegador:
            self._navegador.close()
        self._playwright.stop()

    def cadastrar(self, livro: dict, captura: Path) -> Cadastro:
        """Cadastra o livro em uma sessão limpa. Se falhar, salva um print em `captura`."""
        if not self._navegador or not self._navegador.is_connected():
            self._navegador = self._playwright.chromium.launch()
        with self._navegador.new_context(locale="pt-BR") as sessao:
            page = sessao.new_page()
            page.set_default_timeout(self.limite_ms)
            try:
                return self.executar(page, livro)
            except Exception as erro:
                _fotografar(page, captura)
                if isinstance(erro, TimeoutError):
                    raise FalhaTemporaria("O sistema demorou demais para responder.") from erro
                if isinstance(erro, Error):
                    raise FalhaTemporaria(f"O navegador falhou: {erro.message.splitlines()[0]}") from erro
                raise

    def executar(self, page: Page, livro: dict) -> Cadastro:
        self._entrar(page)
        # O sistema aceita ISBN repetido, e a tentativa anterior pode ter salvado antes de falhar.
        if codigo := self._buscar(page, livro["isbn"]):
            return Cadastro(codigo, ja_existia=True)
        return Cadastro(self._preencher(page, livro), ja_existia=False)

    def _entrar(self, page: Page) -> None:
        _conferir(page.goto(f"{self.url}/login"))
        page.get_by_label("Usuário").fill(self.usuario)
        page.get_by_label("Senha").fill(self.senha)
        resposta = _clicar(page, "button", "Entrar")
        if resposta and resposta.status == 401:
            raise FalhaDefinitiva("O sistema recusou o usuário ou a senha do robô.")
        self._conferir_sessao(page, resposta)

    def _buscar(self, page: Page, isbn: str) -> str | None:
        page.get_by_label("Buscar por ISBN").fill(isbn)
        self._conferir_sessao(page, _clicar(page, "button", "Buscar"))
        linhas = page.get_by_role("row").filter(has=page.get_by_role("cell", name=isbn, exact=True))
        return linhas.first.get_by_role("cell").first.inner_text() if linhas.count() else None

    def _preencher(self, page: Page, livro: dict) -> str:
        self._conferir_sessao(page, _clicar(page, "link", "Novo livro"))
        page.get_by_label("Título").fill(livro["titulo"])
        page.get_by_label("Autor").fill(livro["autor"])
        page.get_by_label("ISBN").fill(livro["isbn"])
        page.get_by_label("Ano").fill(str(livro["ano"]))
        secao = page.get_by_label("Seção")
        if livro["secao"] not in secao.locator("option:not([value=''])").all_inner_texts():
            raise FalhaDefinitiva(f"A seção \"{livro['secao']}\" não existe no sistema.")
        secao.select_option(label=livro["secao"])

        resposta = _clicar(page, "button", "Salvar")
        if resposta and resposta.status == 422:
            raise FalhaDefinitiva(f"O sistema recusou o cadastro: {page.get_by_role('alert').inner_text()}")
        self._conferir_sessao(page, resposta)
        page.get_by_role("status").wait_for()
        return page.get_by_role("cell").first.inner_text()

    def _conferir_sessao(self, page: Page, resposta: Response | None) -> None:
        _conferir(resposta)
        if urlparse(page.url).path == "/login":
            raise FalhaTemporaria("O sistema encerrou a sessão.")


def _clicar(page: Page, papel: str, nome: str) -> Response | None:
    with page.expect_navigation() as navegacao:
        page.get_by_role(papel, name=nome).click()
    return navegacao.value


def _conferir(resposta: Response | None) -> None:
    if resposta and resposta.status >= 500:
        raise FalhaTemporaria(f"O sistema respondeu com erro {resposta.status}.")


def _fotografar(page: Page, destino: Path) -> None:
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=destino)
    except Error:
        pass  # O print ajuda, mas não pode esconder a falha original.
