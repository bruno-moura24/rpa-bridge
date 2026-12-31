from pathlib import Path

from pydantic_settings import BaseSettings


class Config(BaseSettings):
    """Lida das variáveis de ambiente. O que não tem valor padrão é obrigatório."""

    banco_url: str
    capturas: Path = Path("capturas")


class ConfigApi(Config):
    api_chave: str


class ConfigRobo(Config):
    biblioteca_url: str
    biblioteca_usuario: str
    biblioteca_senha: str

    # Tempo máximo de cada ação na tela.
    limite_acao_segundos: float = 5
    # Prazo de uma tentativa inteira. Precisa ser maior que a soma das ações:
    # se vencer, outro worker entende que este caiu e assume o pedido.
    prazo_segundos: int = 120
    # Espera antes da segunda tentativa. Dobra a cada nova falha.
    espera_segundos: float = 5
