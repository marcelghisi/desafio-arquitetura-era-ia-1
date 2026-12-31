# phase-03-resiliencia-e-modos — Progress

**Status:** in_progress
**SIs:** 2/10 completed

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
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-03.4 — Entregar a sugestão em streaming
- **Status:** pending
- **Tests:** —
- **Observations:** none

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
