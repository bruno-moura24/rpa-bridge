import pytest
from fastapi.testclient import TestClient

from biblioteca.site import criar_site


@pytest.mark.parametrize("isbn", ["9786500000016", "1&novo=outro", "1#2", "1+2 %26"])
def test_mostra_o_livro_salvo_com_qualquer_isbn(isbn):
    site = TestClient(criar_site("robo", "senha"))
    site.post("/login", data={"usuario": "robo", "senha": "senha"})
    livro = {"isbn": isbn, "titulo": "Título", "autor": "Autora", "ano": "2019", "secao": "Literatura"}

    pagina = site.post("/acervo/novo", data=livro)
    assert dict(pagina.url.params) == {"isbn": isbn, "novo": "VS-00001"}
    assert "<td>VS-00001</td>" in pagina.text
