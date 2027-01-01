# Segurança

_[English version below](#security)_

## Como avisar sobre uma falha

Use o [aviso privado do GitHub](https://github.com/bruno-moura24/rpa-bridge/security/advisories/new). Só você e quem mantém o projeto veem a conversa. Não abra uma issue pública.

Conte como reproduzir o problema e o que alguém conseguiria fazer com ele. A primeira resposta sai em até 14 dias. As correções entram na versão mais recente.

## O que saber antes de usar

Este é um projeto de estudo, feito para rodar na sua máquina:

- As senhas e a chave do `.env.example` são públicas. Troque todas antes de usar em outro lugar.
- A API e a biblioteca só aceitam conexões do próprio computador e não usam HTTPS. Para abrir à rede, coloque um proxy com HTTPS na frente.
- Existe uma chave de acesso só, e quem tem a chave vê todos os pedidos.
- Os prints das falhas mostram a tela do sistema e ficam guardados até você apagar.

---

# Security

## Reporting a vulnerability

Use [GitHub's private vulnerability reporting](https://github.com/bruno-moura24/rpa-bridge/security/advisories/new). Only you and the maintainer can see the report. Please do not open a public issue.

Describe how to reproduce the problem and what an attacker could do with it. You will get a first response within 14 days. Fixes go into the latest release.

## Before you use it

This is a study project, meant to run on your own machine:

- The passwords and the key in `.env.example` are public. Change all of them before using the project anywhere else.
- The API and the library only accept connections from the same computer and do not use HTTPS. To expose them, put an HTTPS proxy in front.
- There is a single access key, and whoever has it can see every request.
- Failure screenshots show the system's screen and are kept until you delete them.
