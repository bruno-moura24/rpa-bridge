"""Falhas propositais, para o sistema fictício se comportar como um sistema real em um dia ruim."""

import random

POSSIVEIS = {
    "abrir": ["erro", "lento", "sessao"],
    "salvar": ["erro", "lento", "erro_depois_de_salvar"],
}


class Falhas:
    def __init__(self, taxa: float = 0.0, segundos_lento: float = 8.0):
        self.taxa = taxa
        self.segundos_lento = segundos_lento
        # Falhas combinadas de antemão, usadas pelos testes: [("salvar", "erro"), ...]
        self.roteiro: list[tuple[str, str]] = []

    def proxima(self, momento: str) -> str | None:
        if self.roteiro and self.roteiro[0][0] == momento:
            return self.roteiro.pop(0)[1]
        if random.random() < self.taxa:  # noqa: S311 - não é segredo
            return random.choice(POSSIVEIS[momento])  # noqa: S311 - não é segredo
        return None
