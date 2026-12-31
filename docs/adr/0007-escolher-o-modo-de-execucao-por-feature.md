# 0007. Escolher o modo de execução de cada feature

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

Na v1, as quatro features são síncronas. A sugestão leva cerca de 17 s sem mostrar nada, e o relatório do mês termina em 504, porque a borda desiste depois de 30 s sem receber bytes.

Três perguntas decidem cada caso: alguém está esperando agora? Cabe no orçamento de latência? É consumível aos poucos?

## Opções consideradas

1. **Um modo por feature:** classificação e extração síncronas, sugestão em streaming, relatório assíncrono.
2. **Igual, com a extração também assíncrona.** A automação toleraria indisponibilidades maiores, mas uma chamada de 1,1 s ganharia estado e consultas.
3. **Sugestão assíncrona, no lugar do streaming.** Reaproveitaria o mecanismo do relatório, mas o atendente continuaria sem ver nada até o fim.

## Decisão

A opção 1. Os tempos abaixo foram medidos pela borda nesta fase.

### F1 Classificar: síncrona

- **Alguém está esperando agora?** Sim, o cliente que abriu o ticket.
- **Cabe no orçamento de latência?** Sim: 1,1 s, para um limite de 3 s.
- **É consumível aos poucos?** Não, são dois valores.

Com o provider travado, há um prazo total de 12 s na aplicação, e a resposta é 503.

### F2 Sugerir resposta: streaming

- **Alguém está esperando agora?** Sim, o atendente.
- **Cabe no orçamento de latência?** Não: a geração leva 17 s.
- **É consumível aos poucos?** Sim, é texto para ler enquanto chega.

O primeiro trecho chega em 0,8 s. **É esta pergunta, e não a duração, que escolhe o streaming:** a conexão continua aberta os mesmos 17 s, mas o atendente começa a ler no primeiro segundo.

A aplicação só envia o cabeçalho depois do primeiro trecho. Assim, uma falha anterior a ele vira 503, em até 20 s. Depois dele, o 200 já foi enviado, e a falha chega como evento `error`. O texto já recebido continua válido como rascunho.

### F3 Relatório de temas: assíncrono

- **Alguém está esperando agora?** Não, ele alimenta um painel.
- **Cabe no orçamento de latência?** Não: o mês inteiro leva cerca de 20 s, e 44 s com um provider travado, acima dos 30 s da borda.
- **É consumível aos poucos?** Não, os totais só fecham com o último lote.

O pedido devolve 202 com o endereço do status; pronto, o status devolve 303 para o resultado. O relatório roda dentro da aplicação, com 17 lotes simultâneos, prazo de 55 s e estado em memória. Não há fila nem worker: sobreviver a um reinício está fora do escopo do enunciado.

### F4 Extrair dados: síncrona

- **Alguém está esperando agora?** Sim, a automação de trocas, que não segue sem os dados.
- **Cabe no orçamento de latência?** Sim: 1,1 s, com o mesmo prazo de 12 s da F1.
- **É consumível aos poucos?** Não, o JSON só serve inteiro.

## Consequências

- **Melhora:** cada custo aparece só onde resolve um problema. F1 e F4 mantêm o contrato da v1.
- **Piora:** os contratos da F2 e da F3 mudaram, e quem as consome precisa se adaptar. São três formas de entrega para manter.
- **Piora:** reiniciar a aplicação perde os relatórios em andamento e os prontos, e a solução só funciona com um processo.
- **A vigiar:** os relatórios ficam na memória até o reinício, sem limpeza.
- **Desistir não cancela.** Quando o relatório falha, até 17 lotes podem continuar no gateway e no provider, e são cobrados. A US$ 0,025 por lote, são até US$ 0,42 por desistência, no large primário.

## Evidência

**F1, F4 e F2.** O segundo tempo é o do primeiro byte:

```bash
for rota in classification extraction reply-suggestion; do
  curl -sN -o /dev/null -w "$rota %{http_code} em %{time_total}s, primeiro byte em %{time_starttransfer}s\n" \
    "localhost:8000/tickets/$rota" -H 'Content-Type: application/json' \
    -d '{"ticket_id": "TK-1", "text": "Meu pedido #481516 não chegou"}'
done
```

Resultado em 2026-12-31: classificação e extração em 1,1 s; sugestão em 17,1 s, com o primeiro byte em 0,8 s.

**F2, com falha no meio do texto:**

```bash
curl -s -o /dev/null -X POST localhost:8090/admin/reset
curl -s -o /dev/null -X POST localhost:8090/admin/failures -H 'Content-Type: application/json' \
  -d '{"provider": "anthropic", "mode": "midstream_error"}'
curl -sN localhost:8000/tickets/reply-suggestion -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-1", "text": "Meu pedido #481516 não chegou"}' | tail -3
curl -s -o /dev/null -X POST localhost:8090/admin/reset
```

Resultado em 2026-12-31: `event: error`, com `{"ticket_id": "TK-1", "message": "A geração foi interrompida"}`.

**F3, com o mês inteiro:**

```bash
status="$(curl -s -D - -o /dev/null -w 'aceito em %{time_total}s\n' localhost:8000/reports/topics \
  -H 'Content-Type: application/json' -d '{"start": "2026-08-01", "end": "2026-08-31"}' \
  | tr -d '\r' | tee /dev/stderr | awk 'tolower($1) == "location:" {print $2}')"
until [ "$(curl -s -o /dev/null -w '%{http_code}' "localhost:8000$status")" != 200 ]; do sleep 2; done
curl -sL "localhost:8000$status" | head -c 200
```

O laço termina com o 303. Se o relatório falhar, o status continua 200, com `"state": "failed"`; interrompa com Ctrl+C.

Resultado em 2026-12-31: 202 em menos de 0,01 s, `Location` e `Retry-After: 5`; cerca de 20 s depois, o resultado, com `total_tickets` 5000.

**Desistir não cancela.** Com os dois providers em `error_500`, o relatório falhou em 6,4 e 6,6 s, em duas execuções. Voltei os providers ao normal nesse instante, sem pedir mais nada: chegaram ainda 1 e 2 chamadas, todas respondidas com 200.
