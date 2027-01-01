# rpa-bridge

[![Testes](https://github.com/bruno-moura24/rpa-bridge/actions/workflows/testes.yml/badge.svg)](https://github.com/bruno-moura24/rpa-bridge/actions/workflows/testes.yml)
[![OpenSSF Best Practices](https://www.bestpractices.dev/projects/19127/badge)](https://www.bestpractices.dev/projects/19127)

Uma API para um sistema que não tem API. Você envia um pedido por HTTP, e um robô faz o cadastro pela tela.

![O robô preenche o cadastro, o sistema responde com erro, e a segunda tentativa encontra o livro já salvo](docs/robo.gif)

_Execução real, em ritmo reduzido e com a falha provocada. O sistema salvou o livro, mas respondeu com erro. Na segunda tentativa, o robô procura antes de cadastrar e não duplica._

O sistema é o acervo de uma biblioteca fictícia, criado para este projeto. Ele falha de propósito: demora, responde com erro e encerra a sessão.

## Como funciona

```mermaid
flowchart LR
  C[Cliente] -->|HTTP| A[API<br>FastAPI]
  A --> F[(Fila<br>PostgreSQL)]
  F --> R[Robô<br>Playwright]
  R -->|tela| B[Biblioteca<br>sem API]
```

1. A API valida o livro, coloca o pedido na fila e responde na hora com um identificador.
2. O robô pega o pedido, entra no sistema, procura o ISBN e, se não encontrar, preenche o cadastro.
3. O cliente consulta a situação, as tentativas e o print da tela de cada falha. Também pode listar os pedidos por situação, com o último erro de cada um.

## O que ele resolve

- **Não duplicar:** só existe um pedido ativo por ISBN, e toda tentativa procura o livro no sistema antes de cadastrar.
- **Saber quando insistir:** se o sistema caiu, espera e tenta de novo, com intervalo crescente. Se o dado foi recusado, para na hora e explica.
- **Sobreviver a quedas:** se um robô para no meio do trabalho, outro assume o pedido quando o prazo vence.
- **Atender mais:** vários robôs dividem a mesma fila sem pegar o mesmo pedido.

O [desenho técnico](docs/desenho.md) explica cada decisão e o limite conhecido.

## Como rodar

Você só precisa do [Docker](https://docs.docker.com/get-started/get-docker/).

```bash
git clone https://github.com/bruno-moura24/rpa-bridge.git
cd rpa-bridge
cp .env.example .env
docker compose up --build
```

Depois:

1. Abra http://localhost:8000/docs, clique em **Authorize** e use a chave `chave-de-exemplo`.
2. Em `POST /livros`, clique em **Try it out** e envie o exemplo.
3. Copie o `id` da resposta e consulte em `GET /pedidos/{id}`.
4. Liste todos em `GET /pedidos`. Com `situacao=falhou`, aparecem só os que falharam.
5. Veja o livro em http://localhost:8001, com o usuário `robo` e a senha `biblioteca-local`.

Para ver mais falhas, aumente `BIBLIOTECA_TAXA_FALHA` no `.env`. Para usar três robôs:

```bash
docker compose up --scale robo=3
```

## Testes

```bash
docker compose run --rm --build testes
```

Usam PostgreSQL e um navegador de verdade, em um banco separado. Cobrem envios simultâneos, robô que cai no meio do trabalho, cada tipo de falha e o cadastro que salva, mas responde com erro.

## Estrutura

```
app/api.py       recebe os pedidos e informa a situação
app/fila.py      fila em PostgreSQL
app/robo.py      opera o sistema pela tela
app/worker.py    liga a fila ao robô
biblioteca/      sistema fictício, com falhas propositais
tests/           testes automatizados
```

## Contribuir

Veja [como contribuir](CONTRIBUTING.md) e [como avisar sobre uma falha de segurança](SECURITY.md).

## In English

rpa-bridge is an HTTP API for a system that has no API. You send a request, and a robot fills in the form on the screen, as a person would.

- **API** (FastAPI): validates the book, queues the request and answers right away with an id.
- **Queue** (PostgreSQL): several robots share it without taking the same request.
- **Robot** (Playwright): looks for the book before registering it, so a retry does not duplicate it.
- **Retries:** if the system is down, it waits and tries again. If the data is refused, it stops and explains why.

To run it, you only need Docker: use the commands in [Como rodar](#como-rodar), then open http://localhost:8000/docs and authorize with `chave-de-exemplo`. Messages and documentation are in Portuguese, and [contributions in English](CONTRIBUTING.md#contributing) are welcome.

---

Projeto de estudo. A biblioteca, os livros e as pessoas são fictícios.
