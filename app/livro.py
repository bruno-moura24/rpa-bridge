from datetime import date
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, field_validator


def sem_controle(valor: str) -> str:
    """Quebras de linha e caracteres invisíveis não cabem em um campo de formulário."""
    if any(ord(c) < 32 or ord(c) == 127 for c in valor):
        raise ValueError("o texto não pode ter quebras de linha nem caracteres de controle")
    return valor


Texto = Annotated[str, AfterValidator(sem_controle)]


class Livro(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "isbn": "978-65-00-00001-6",
                "titulo": "O farol de Vila Serena",
                "autor": "Helena Prado",
                "ano": 2019,
                "secao": "Literatura",
            }
        },
    )

    isbn: str
    titulo: Annotated[Texto, Field(min_length=1, max_length=200)]
    autor: Annotated[Texto, Field(min_length=1, max_length=120)]
    ano: Annotated[int, Field(ge=1450)]
    secao: Annotated[Texto, Field(min_length=1, max_length=60)]

    @field_validator("isbn")
    @classmethod
    def conferir_isbn(cls, valor: str) -> str:
        """Aceita com ou sem hífens e guarda só os números, para o mesmo livro ter sempre o mesmo ISBN."""
        digitos = valor.replace("-", "").replace(" ", "")
        if len(digitos) != 13 or not (digitos.isascii() and digitos.isdigit()):
            raise ValueError("o ISBN deve ter 13 números")
        if sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digitos)) % 10:
            raise ValueError("o dígito verificador do ISBN não confere")
        return digitos

    @field_validator("ano")
    @classmethod
    def conferir_ano(cls, valor: int) -> int:
        if valor > date.today().year:
            raise ValueError("o ano não pode estar no futuro")
        return valor
