# Desenho técnico

## Objetivo

Mostrar, com um sistema fictício, como expor por uma API um processo que só existe na tela. Quem chama não sabe que há um robô do outro lado: envia o pedido, recebe um identificador e acompanha.

**Fora do escopo:** painel visual, IA, nuvem e agendamento.

## Partes

| Parte | Pasta | Responsabilidade |
|---|---|---|
| API | `app/api.py` | valida, exige chave de acesso, coloca na fila e informa a situação |
| Fila | `app/fila.py` | guarda os pedidos e decide quem pega o quê, em PostgreSQL |
| Robô | `app/robo.py` | opera o sistema pela tela, com Playwright |
| Worker | `app/worker.py` | liga a fila ao robô e decide entre tentar de novo e desistir |
| Biblioteca | `biblioteca/` | sistema fictício, sem API e com falhas propositais |

## Decisões

**Fila em PostgreSQL.** `FOR UPDATE SKIP LOCKED` deixa vários workers pegarem pedidos ao mesmo tempo sem repetir nenhum. Evita um serviço a mais e deixa a lógica de tentativas visível no código. Para volumes muito altos, uma fila dedicada seria melhor.

**Prazo de execução.** Ao pegar um pedido, o worker ganha um prazo. Se ele cair, o prazo vence e outro worker assume. O número da tentativa funciona como senha: um worker atrasado não consegue sobrescrever o resultado de quem assumiu.

**Não duplicar.** São duas proteções:
1. Na API, só existe um pedido ativo por ISBN. Repetir o envio devolve o mesmo pedido.
2. No robô, toda tentativa procura o ISBN no acervo antes de cadastrar. O sistema pode ter salvado e falhado só na resposta.

**Dois tipos de falha.** Temporária (sistema fora do ar, lentidão, sessão encerrada): espera e tenta de novo, com intervalo crescente. Definitiva (seção inexistente, dado recusado, senha errada): para na hora, porque repetir daria no mesmo.

**Um navegador, várias sessões.** O navegador fica aberto, mas cada tentativa usa uma sessão limpa, para uma falha não contaminar a seguinte.

## Limite conhecido

A busca antes do cadastro não cobre um caso: se o sistema demorar tanto que grave o livro só depois da busca da tentativa seguinte, ele duplica. O intervalo entre tentativas reduz a chance, mas não a elimina. Só o próprio sistema poderia garantir isso, recusando ISBN repetido.
