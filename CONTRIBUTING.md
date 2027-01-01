# Como contribuir

_[English version below](#contributing)_

Sugestões, dúvidas e correções são bem-vindas, em português ou em inglês.

## Problemas e ideias

Abra uma [issue](https://github.com/bruno-moura24/rpa-bridge/issues). Para um problema, conte o que você fez, o que esperava e o que aconteceu. Para uma falha de segurança, siga o [SECURITY.md](SECURITY.md) e não abra uma issue pública.

## Mudanças no código

1. Para uma mudança grande, abra uma issue antes, para combinarmos o caminho.
2. Faça um fork, crie um branch e mude uma coisa por vez.
3. Rode as verificações:

   ```bash
   cp .env.example .env
   docker compose build testes
   docker compose run --rm --no-deps testes ruff check --no-cache .
   docker compose run --rm testes
   ```

4. Abra um pull request para a `main` e explique o motivo da mudança.

## O que uma mudança precisa ter

- **Testes:** função nova vem com teste, e correção vem com um teste que falhava antes dela.
- **Ruff sem avisos:** as regras estão em [`ruff.toml`](ruff.toml). Um aviso que não se aplica é marcado na própria linha, com o motivo.
- **Documentação em dia:** se o uso mudou, o README muda junto.

Os testes e o Ruff rodam sozinhos em todo pull request.

---

# Contributing

Suggestions, questions and fixes are welcome, in Portuguese or English.

- **Bugs and ideas:** open an [issue](https://github.com/bruno-moura24/rpa-bridge/issues). For a security problem, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.
- **Code changes:** fork the repository, create a branch, run the commands above and open a pull request against `main`. For a large change, open an issue first.
- **Requirements:** new features come with tests, fixes come with a test that failed before them, Ruff reports no warnings, and the README follows any change in usage. Tests and Ruff run automatically on every pull request.
