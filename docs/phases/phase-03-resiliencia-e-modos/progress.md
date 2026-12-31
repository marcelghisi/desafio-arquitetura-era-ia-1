# phase-03-resiliencia-e-modos — Progress

**Status:** in_progress
**SIs:** 4/10 completed

### SI-03.1 — Configurar retry, timeout e fallback no gateway
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Primário em `error_500`: as quatro features responderam pelo large do outro provider, com 2 chamadas no primário antes.
  - Dois large em `error_500`: classificação, sugestão e relatório atendidos pelo mini declarado; a extração falhou com 500 depois de 2 + 2 chamadas, sem nenhuma ao mini.
  - Primário em `timeout`: classificação e extração em 4,1 s, com 1 chamada no primário.
  - Cooldown na 1.108.36: cinco pedidos seguidos em `error_500`, `timeout` e `error_429`, e 20 simultâneos em `error_500`, mantiveram a mesma sequência de chamadas. `disable_cooldowns` não foi necessário. O relatório com 17 lotes simultâneos ainda precisa confirmar isso, na SI-03.5.
  - Suíte de caracterização 16/16, sem alteração.
  - Sugestão e relatório com o primário em `timeout` não foram medidos: ainda são síncronos, e os limites valem para o modo final das SI-03.4 e SI-03.5.

### SI-03.2 — Aplicar orçamento e limite de requisições
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Orçamento: a primeira requisição passa e as seguintes recebem 422. Limite: as duas primeiras passam e as seguintes recebem 429. Nenhuma recusa aumentou `/admin/calls`.
  - `docker compose run --rm gateway-keys` zerou o gasto da chave de demonstração, e o roteiro se repetiu. O gasto da chave da aplicação ficou igual, inclusive depois de nova subida, e a data de renovação mensal não mudou.
  - 68 chamadas com a chave da aplicação, 17 por vez, passaram sem recusa: é o relatório do mês com uma repetição por lote. O relatório real do mês será conferido na SI-03.5.
  - Suíte de caracterização 16/16, sem alteração. O serviço `app` só recebe `GATEWAY_API_KEY` e `GATEWAY_BASE_URL`.
  - As duas chaves de demonstração só acessam `ticket-classification`, sem fallback.
  - Um `.env` anterior a este passo precisa das duas variáveis novas. Sem elas, o compose para e pede para recriar o arquivo. Os testes usaram os valores do `.env.example`, exportados no terminal, porque o agente não lê nem altera o `.env`.

### SI-03.3 — Tornar `ports` assíncrono e dar prazo à classificação e à extração
- **Status:** completed
- **Tests:** 15 unitários e 16 de caracterização passando
- **Observations:**
  - F1 no modo normal: 1,12 a 1,15 s em cinco pedidos pela borda.
  - Dois providers em `timeout`: 503 em 9,1 s na F1 e 6,1 s na F4. Em `error_500`: 6,5 s e 4,3 s. Nenhum 504 da borda.
  - Dois providers em `error_429`: a F1 atingiu o prazo e respondeu 503 em 12,0 s, com a mensagem de prazo; a F4 respondeu em 9,9 s. É o único cenário medido que chega ao prazo da aplicação.
  - Gateway parado: 503 em 0,2 s, e `GET /health` continuou em 200.
  - Limites da chave da aplicação, que a pesquisa não tinha testado: orçamento esgotado e 1 requisição por minuto, ajustados no gateway só para o teste, viraram 503 genérico. O job `gateway-keys` restaurou os valores.
  - No log, orçamento aparece com status 422 e limite com 429. Os dois providers em `error_429` também aparecem como 429; para separar esse caso do limite da chave, é preciso olhar `/admin/calls` ou o log do gateway.
  - Uma resposta do modelo que não seja JSON continua virando 500 na F1 e na F4, como na v1. O catálogo de erros do plano não prevê esse caso.

### SI-03.4 — Entregar a sugestão em streaming
- **Status:** completed
- **Tests:** 25 unitários e 16 de caracterização passando
- **Observations:**
  - Primeiro trecho em 0,82 a 0,84 s pela borda. O teste de caracterização exige até 1,5 s e antes da metade do tempo total, e compara o texto completo com o esperado da v1, sem mudar o arquivo de `expected/`.
  - Primário em `midstream_error`: 150 trechos e um único evento `error`, sem `end`. Não houve troca de modelo depois do primeiro trecho.
  - Os dois providers fora: 503 antes de qualquer trecho, em 7,2 s com `error_500`, 9,1 s com `timeout` e 14,9 s com `error_429`. Nenhum 504 da borda.
  - Gateway derrubado no meio da geração: o cliente também recebe o evento `error`.
  - Quando o cliente desiste, a chamada no provider termina junto (0,9 s em vez de cerca de 16 s), sem gerar o resto do texto.
  - Os prazos de 20 s, até o primeiro trecho e em silêncio, foram provados só em teste unitário, com o tempo reduzido. Nenhum cenário do provider simulado chega a eles.
  - Zona de dor vazia.

### SI-03.5 — Entregar o relatório de forma assíncrona
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-03.6 — Automatizar os cenários de falha em `tests/resilience/`
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-03.7 — Medir a `main`
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-03.8 — Registrar as decisões da fase em ADRs
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-03.9 — Concluir o README e desenhar a arquitetura da fase 3
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-03.10 — Conferir a entrega em um clone limpo (parada humana)
- **Status:** pending
- **Tests:** —
- **Observations:** none
