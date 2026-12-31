---
kind: phase
name: phase-03-resiliencia-e-modos
test_specs_aware: true
sources_mtime:
  docs/phases/phase-03-resiliencia-e-modos/context.md: "2026-12-31T04:01:12+0100"
  docs/project-plan.md: "2026-12-30T17:42:04+0100"
  docs/decisions/technical-decisions-resiliencia-e-modos.md: "2026-12-31T04:00:28+0100"
  docs/phases/phase-03-resiliencia-e-modos/library-refs.md: "2026-12-31T04:00:28+0100"
  docs/decisions/technical-decisions-gateway-e-refatoracao.md: "2026-12-31T03:18:57+0100"
  docs/phases/phase-01-linha-de-base/context.md: "2026-12-30T17:42:04+0100"
  docs/phases/phase-02-gateway-e-refatoracao/context.md: "2026-12-31T02:20:33+0100"
---

# Phase 03 — Resiliência, modos de execução e entrega

## Objective

Entregar a versão final na `main`: toda capacidade com timeout, retry limitado e fallback em outro provider, política de modelo fraco por feature, chaves com orçamento e limite de requisições, cada feature no modo de execução decidido, e a entrega provada por testes, medição, ADRs, README e clone limpo.

---

## Step Implementations

### SI-03.1 — Configurar retry, timeout e fallback no gateway

**Description:** Dá a cada capacidade um destino equivalente em outro provider, um modelo fraco onde ele foi aceito e um limite por tentativa, sem mudar a aplicação.

**Technical actions:**

1. Em `gateway/config.yaml`, criar para cada capacidade o destino `<capacidade>-equivalent`, no large do outro provider, e o `<capacidade>-weak` só em três: `gpt-fake-mini` em `ticket-classification`, `claude-fake-mini` em `reply-suggestion` e `topics-report`; `order-extraction` não tem (per `resiliencia-e-modos/TD-03`)
2. Declarar o limite por tentativa em todos os destinos: `timeout: 3` em `ticket-classification` e `order-extraction`; `timeout: 30` com `stream_timeout: 3` em `reply-suggestion`; `timeout: 12` em `topics-report` (per `resiliencia-e-modos/TD-02`, `library-refs.md` → litellm)
3. Em `router_settings`, usar `num_retries: 1`, `retry_policy` sem repetição depois de timeout, e `fallbacks` na ordem equivalente e depois fraco (per `resiliencia-e-modos/TD-01`)
4. Em `gateway/create_key.py`, incluir os destinos de fallback na lista da chave da aplicação; sem isso o gateway os pula em silêncio (per `resiliencia-e-modos/TD-01`)
5. Verificar na 1.108.36 se o cooldown muda o número de chamadas em falhas seguidas, e decidir com esse resultado se `disable_cooldowns` é necessário para o comportamento ser o declarado

**Tests:** _(empty — configuração; os cenários são automatizados na SI-03.6)_

**Dependencies:** none

**Acceptance criteria:**

- Com o primário em `error_500`, as quatro features respondem com sucesso, e `/admin/calls` mostra 2 chamadas no primário seguidas do sucesso no large do outro provider
- Com os dois large em `error_500`, F1, F2 e F3 são atendidas pelo mini declarado, e a F4 falha sem nenhuma chamada a um mini
- Com o primário em `timeout`, a F1 é atendida pelo equivalente em até 15 s, com 1 chamada no primário
- Cinco pedidos seguidos com o primário em `error_500` seguem a mesma sequência de chamadas, ou a diferença está explicada e registrada
- A suíte de caracterização continua passando sem alteração

---

### SI-03.2 — Aplicar orçamento e limite de requisições

**Description:** Faz o gateway conhecer o preço dos modelos simulados e cria, sem passo manual, a chave da aplicação com limites e as duas chaves de demonstração.

**Technical actions:**

1. Em `gateway/config.yaml`, declarar `input_cost_per_token` e `output_cost_per_token` em todos os destinos, com os valores da tabela de `provider-fake/README.md` (per a revisão da `resiliencia-e-modos/TD-07`)
2. Em `gateway/create_key.py`, dar à chave da aplicação `max_budget` de 100, `budget_duration: 1mo` e `rpm_limit` de 600 (per `resiliencia-e-modos/TD-07`, `resiliencia-e-modos/TD-09`)
3. No mesmo job, criar ou atualizar a chave de orçamento, com `max_budget` de 0,0001, e a de limite, com `rpm_limit` de 2; zerar com `spend: 0` só o gasto da chave de orçamento (per `resiliencia-e-modos/TD-07`)
4. Acrescentar as duas chaves fictícias ao `.env.example` e ao serviço `gateway-keys`, e nunca ao serviço `app`
5. Publicar o gateway em `127.0.0.1:4000`, para que o roteiro de governança use `curl` direto

**Tests:** _(empty — configuração; as recusas são automatizadas na SI-03.6)_

**Dependencies:** SI-03.1 — os preços são declarados nos destinos já criados

**Acceptance criteria:**

- Com a chave de orçamento, uma requisição passa e outra é recusada; com a de limite, a terceira dentro do mesmo minuto é recusada; nenhuma recusa aumenta o número de chamadas em `/admin/calls`
- Rodar `docker compose run --rm gateway-keys` zera o orçamento de demonstração, e o roteiro pode ser repetido
- O gasto acumulado da chave da aplicação não é zerado por uma nova subida nem pelo comando anterior
- Um relatório do mês inteiro não é recusado pelas 600 requisições por minuto
- `docker compose exec app env` contém só a chave da aplicação, sem as de demonstração, a master key e as chaves dos providers

---

### SI-03.3 — Tornar `ports` assíncrono e dar prazo à classificação e à extração

**Description:** Troca o cliente do gateway pelo assíncrono e faz a F1 e a F4 responderem dentro do prazo, com sucesso ou com 503.

**Technical actions:**

1. Em `ports.py`, tornar `complete` assíncrono e declarar a exceção única de indisponibilidade do modelo (per `resiliencia-e-modos/TD-05`)
2. Em `gateway.py`, usar `AsyncOpenAI` com `max_retries=0`, converter `openai.APIError` nessa exceção e registrar no log a capacidade, o tipo e o status, sem corpo nem chave (per `resiliencia-e-modos/TD-06` e a revisão da `resiliencia-e-modos/TD-07`)
3. Em `classification.py` e `extraction.py`, aplicar o prazo total de 12 s com `asyncio.timeout` (per `resiliencia-e-modos/TD-02`)
4. Em `main.py`, converter indisponibilidade e prazo vencido nos 503 do `### Error Catalog`
5. Adaptar `suggestion.py` e `report.py` à chamada assíncrona, ainda com o contrato atual, e atualizar `app/CLAUDE.md`, que diz que `ports` tem só protocolos

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `classification` | Unit: sucesso, 502, capacidade pedida e prazo vencido | `tests/unit/test_classification.py` |
| `extraction` | Unit: sucesso, 502, capacidade pedida e prazo vencido | `tests/unit/test_extraction.py` |
| `gateway` | Unit: conversão das falhas do cliente e log sem segredo | `tests/unit/test_gateway.py` |
| As quatro features | Caracterização pela borda, sem alteração | `tests/characterization/` |

**Dependencies:** SI-03.2 — as recusas da chave da aplicação já existem para serem convertidas em 503

**Acceptance criteria:**

- No modo normal, a F1 entrega o resultado completo em até 3 s pela borda
- Com os dois providers em `timeout`, F1 e F4 respondem 503 em até 15 s, sem 504 da borda
- Com o gateway parado, a F1 responde 503, e `GET /health` continua em 200
- Só `gateway.py` importa `openai`, só `main` importa `gateway`, e nenhum componente está na zona de dor
- O 503 por recusa da chave não menciona orçamento nem limite; o log da aplicação permite distinguir os dois

---

### SI-03.4 — Entregar a sugestão em streaming

**Description:** Faz o atendente ver o texto chegando e saber quando a geração foi interrompida.

**Technical actions:**

1. Em `ports.py` e `gateway.py`, acrescentar a geração em trechos, com `stream=True`, descarte de trechos vazios e fechamento da resposta ao final (per `resiliencia-e-modos/TD-06`, `library-refs.md` → openai)
2. Em `suggestion.py`, esperar o primeiro trecho por até 20 s antes de devolver qualquer resposta; falha, prazo vencido ou geração vazia viram 503 (per `resiliencia-e-modos/TD-02`, `resiliencia-e-modos/TD-06`)
3. Em `suggestion.py`, produzir os eventos `chunk`, `end` e `error` de `### Events/Messages`; uma falha ou 20 s sem trecho novo encerram com `error` (per `resiliencia-e-modos/TD-06`)
4. Em `main.py`, responder com `text/event-stream` e `X-Accel-Buffering: no`
5. Atualizar o teste de caracterização da sugestão para o contrato novo, comparando o texto completo com o mesmo valor esperado da v1 (per `resiliencia-e-modos/TD-08`)

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `suggestion` | Unit: ordem dos eventos, falha antes e depois do primeiro trecho, silêncio e geração vazia | `tests/unit/test_suggestion.py` |
| `gateway` | Unit: falha no meio da leitura do stream | `tests/unit/test_gateway.py` |
| `POST /tickets/reply-suggestion` | Caracterização pela borda, contrato novo | `tests/characterization/test_reply_suggestion.py` |

**Dependencies:** SI-03.3 — cliente e protocolo assíncronos

**Acceptance criteria:**

- `curl -N` pela borda mostra o primeiro trecho em até 1,5 s e antes da metade do tempo total
- Os trechos juntos formam o texto que a v1 devolvia, e o último evento é `end`
- Com o primário em `midstream_error`, o cliente recebe trechos e depois um único evento `error`, no formato do enunciado, sem `end`
- Com os dois providers em `error_500` e, em outro cenário, em `timeout`, a resposta é 503, sem 504 da borda
- Nenhum componente está na zona de dor

---

### SI-03.5 — Entregar o relatório de forma assíncrona

**Description:** Aceita o mês inteiro na hora, processa os lotes em paralelo e deixa o andamento, o resultado ou a falha visíveis para quem pediu.

**Technical actions:**

1. Em `report.py`, guardar os pedidos em memória com os estados e as transições de `### Data Model`, mantendo a referência da tarefa em andamento (per `resiliencia-e-modos/TD-05`)
2. Processar os lotes com `TaskGroup`, 17 simultâneos por pedido e prazo de 55 s, juntando os resultados na ordem dos tickets (per `resiliencia-e-modos/TD-05`)
3. Levar qualquer exceção ao estado `failed`, com o `reason` do `### Error Catalog` e o detalhe no log
4. Em `main.py`, criar as três rotas de `### API Contracts`: aceite com 202, status com 200 ou 303, e resultado com 200 ou 404 (per `resiliencia-e-modos/TD-04`)
5. Atualizar o teste de caracterização do relatório para o contrato novo, com os mesmos valores esperados da v1 (per `resiliencia-e-modos/TD-08`)

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `report` | Unit: estados, teto de 17, ordem da junção, falha de um lote, prazo vencido e período vazio | `tests/unit/test_report.py` |
| Rotas de `/reports/topics` | Caracterização pela borda, contrato novo | `tests/characterization/test_topics_report.py` |

**Dependencies:** SI-03.4 — uma feature por vez, com a suíte aprovada entre elas

**Acceptance criteria:**

- O pedido de 2026-08-01 a 2026-08-31 responde 202 em até 1 s, com `Location` e `Retry-After`
- O status mostra `progress` avançando até o 303, e o resultado tem `total_tickets` igual a 5000, com 34 chamadas `topics` em `/admin/calls`
- Com os dois providers em `error_500` e, em outro cenário, em `timeout`, um pedido novo chega a `failed` com `reason` em até 60 s
- Com o primário em `timeout`, o relatório do mês termina em `done` antes do prazo
- Enquanto um relatório roda, a F1 continua respondendo em até 3 s, e nenhum componente está na zona de dor

---

### SI-03.6 — Automatizar os cenários de falha em `tests/resilience/`

**Description:** Cria a suíte que derruba providers e confere, em `/admin/calls`, quem respondeu e quantas vezes cada destino foi chamado.

**Technical actions:**

1. Criar `tests/resilience/` no mesmo formato da caracterização: compose próprio, `pytest` e `httpx`, rodando com o ambiente principal no ar (per `resiliencia-e-modos/TD-08`)
2. Criar o apoio comum: `POST /admin/reset` antes e depois de cada cenário, inclusive quando o teste falha, e um cenário de cada vez
3. Cobrir a tabela de fallback, os prazos, a falha no meio da sugestão e a falha do relatório
4. Cobrir as recusas por orçamento e por limite com as chaves de demonstração, conferindo que `/admin/calls` não aumenta (per `resiliencia-e-modos/TD-07`)
5. Atualizar `tests/CLAUDE.md`: a caracterização da `main` descreve o contrato novo, e a antiga vive nas tags

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| Tabela de fallback das quatro features | Resiliência pela borda | `tests/resilience/test_fallback.py` |
| Prazos da F1, F2 e F4 | Resiliência pela borda | `tests/resilience/test_deadlines.py` |
| Falha no meio da sugestão | Resiliência pela borda | `tests/resilience/test_suggestion_stream.py` |
| Falha e fallback do relatório | Resiliência pela borda | `tests/resilience/test_topics_report.py` |
| Chaves de demonstração | Resiliência no gateway | `tests/resilience/test_governance.py` |

**Dependencies:** SI-03.5 — as quatro features no modo final

**Acceptance criteria:**

- As três suítes passam: caracterização, unitários e resiliência
- Retirar temporariamente os destinos de fallback da lista da chave faz `test_fallback.py` falhar; a alteração é desfeita depois
- Duas execuções seguidas da suíte de resiliência passam, sem espera manual entre elas
- Ao final, `GET /admin/failures` mostra todos os modelos em `normal`
- `git diff v1-coupled -- provider-fake edge data` fica vazio

---

### SI-03.7 — Medir a `main`

**Description:** Produz a terceira medição oficial com a mesma régua, a partir de um checkout do commit candidato.

**Technical actions:**

1. Rodar os testes do script de métrica e conferir que a régua não mudou desde a `v2-decoupled`
2. Com aprovação do usuário, criar o commit candidato; medir um checkout dele com `git worktree` e gravar `metrics/results/main.csv` e `.svg` (per `resiliencia-e-modos/TD-08`)
3. Repetir a medição de um checkout da `v1-coupled` e comparar com o arquivo versionado
4. Se algum componente cair na zona de dor, parar e levar a escolha ao usuário, sem criar import nem classe para mudar o número

**Tests:** _(empty — medição; os testes do script já existem em `metrics/tests/`)_

**Dependencies:** SI-03.6 — código final aprovado pelas três suítes

**Acceptance criteria:**

- `metrics/results/main.csv` tem o cabeçalho `component,ca,ce,i,a,d`, e o gráfico tem a Main Sequence
- Nenhum componente tem ao mesmo tempo A < 0,5, I < 0,5 e D ≥ 0,5
- Rodar o script atual sobre a `v1-coupled` reproduz o CSV versionado dela
- `app/helpdesk/` não muda depois do commit medido; se mudar, a medição é refeita

---

### SI-03.8 — Registrar as decisões da fase em ADRs

**Description:** Completa os ADRs mínimos do enunciado, cada um com a evidência observada no ambiente final.

**Technical actions:**

1. `docs/adr/0006`: providers aceitos e teto de US$ 100 por mês; nível corporativa (per `resiliencia-e-modos/TD-09`)
2. `docs/adr/0007`: modo de execução, uma seção por feature com a pergunta que o sustentou, e a conta de até 17 chamadas ainda cobradas depois da desistência; nível solução (per `resiliencia-e-modos/TD-04`, `resiliencia-e-modos/TD-05`, `resiliencia-e-modos/TD-06`)
3. `docs/adr/0008`: política de fallback, onde mora cada mecanismo e uma seção por feature com a decisão sobre o modelo fraco e a evidência medida; nível solução (per `resiliencia-e-modos/TD-01`, `resiliencia-e-modos/TD-02`, `resiliencia-e-modos/TD-03`)
4. `docs/adr/0009`: chaves, orçamentos e limites, com o roteiro repetível; nível solução (per `resiliencia-e-modos/TD-07`)
5. Concluir o `0005` com a leitura da medição da `main`, e corrigir nos ADRs da fase 02 o que mudou, como o número de retries

**Tests:** _(empty — documentos)_

**Dependencies:** SI-03.7 — o ADR da métrica cita a medição da `main`

**Acceptance criteria:**

- Os temas mínimos do requisito 7 estão cobertos, e há ao menos um ADR em cada nível: corporativa, solução e software
- O ADR de fallback traz, para cada feature, a decisão e a evidência do mini no provider simulado
- O ADR de execução tem uma seção por feature, e cada comportamento descrito foi conferido pela borda nesta fase
- Cada seção "Evidência" traz um comando executado nesta fase e o resultado observado
- Nenhum serviço do compose além de `provider-fake`, `edge`, `app` e `gateway` está sem ADR

---

### SI-03.9 — Concluir o README e desenhar a arquitetura da fase 3

**Description:** Deixa o avaliador capaz de subir, consumir cada feature, provocar falhas e conferir cada decisão só com o README.

**Technical actions:**

1. Escrever as seções que faltam: Visão geral, Métrica com a leitura dos três gráficos, e Mapa de decisões
2. Escrever a Tabela de capacidades, com o máximo de 2 tentativas por destino e 1 em caso de timeout, e a Tabela de fallback, com resposta e status por feature (per `resiliencia-e-modos/TD-01`, `resiliencia-e-modos/TD-03`)
3. Escrever Fluxos, com o `curl` exato de cada feature, o campo `reason` e o 404 do relatório, e o Roteiro de governança (per `resiliencia-e-modos/TD-04`, `resiliencia-e-modos/TD-07`)
4. Atualizar "Como rodar" e "Troca de modelo": suíte de resiliência, variáveis novas do `.env.example` e a conferência em `/admin/calls`
5. Criar o projeto LikeC4 `docs/architecture/phase3/` a partir do código final, com as visões da `phase2` e os fluxos de fallback, streaming e relatório assíncrono; exportar os PNGs e remover o `.gitkeep`

**Tests:** _(empty — documentação)_

**Dependencies:** SI-03.8 — o README aponta para os ADRs

**Acceptance criteria:**

- O README tem todas as seções obrigatórias do enunciado, e cada comando novo foi executado como está escrito
- Seguindo o README, a troca de modelo aparece em `/admin/calls` na chamada seguinte, e o horário de início do contêiner `app` não muda; a configuração volta ao large depois
- O número de tentativas e a tabela de fallback coincidem com o que `/admin/calls` mostra
- `likec4 validate docs/architecture --max-warnings 0` passa, e os imports desenhados são os do código

---

### SI-03.10 — Conferir a entrega em um clone limpo (parada humana)

**Description:** Percorre os critérios de aceite item a item em um clone novo e leva a versão final à `main`. A execução para aqui até o usuário aprovar.

**Technical actions:**

1. Com aprovação do usuário, publicar a branch em `origin`, nunca em `upstream`; o usuário cria o clone limpo dela, porque o ambiente bloqueia `git clone` para o agente
2. No clone, subir com o comando do README, sem volumes antigos, e rodar as três suítes (per `resiliencia-e-modos/TD-08`)
3. Percorrer `.claude/skills/follow-fcworkflow/references/criterios.md` inteiro e registrar, para cada item, o comando e o resultado
4. Mostrar as evidências e pedir aprovação para o PR e para o merge, sem squash nem rebase
5. Depois do merge, repetir a medição sobre um checkout da `main` e confirmar que as duas tags continuam publicadas

**Tests:** _(empty — verificação final; as suítes completas são executadas na ação 2)_

**Dependencies:** SI-03.9 — documentação concluída

**Acceptance criteria:**

- `cp .env.example .env && docker compose up -d --build --wait` termina com código 0, e `curl -s localhost:8000/health` retorna 200 logo em seguida
- Todos os itens de `criterios.md` têm evidência; o que não puder ser verificado está escrito como não verificado
- Nenhuma verificação produz 504 da borda
- Na `main`, `git diff v1-coupled -- provider-fake edge data` fica vazio, e a medição reproduz `metrics/results/main.csv`
- PR e merge só existem depois da aprovação explícita do usuário

---

## Technical Specifications

### Data Model

#### Pedido de relatório (SI-03.5)

Fica na memória do processo da aplicação, dentro do componente `report`, sem banco nem serviço novo *(per resiliencia-e-modos/TD-05)*. Reiniciar a aplicação apaga os pedidos, o que o enunciado aceita.

| Campo | Tipo | Regra |
|---|---|---|
| id | string | gerado pela aplicação, único no processo |
| state | string | `pending`, `running`, `done` ou `failed` |
| done | inteiro | tickets dos lotes já concluídos |
| total | inteiro | tickets do período, conhecido a partir de `running` |
| result | relatório | só em `done` |
| reason | string | só em `failed` |

**Transições:** `pending` → `running` → `done`, ou `failed` a partir de `pending` ou `running`. `done` e `failed` são finais.

- `pending`: pedido aceito, tickets ainda não lidos.
- `running`: tickets lidos, lotes em andamento. São 17 simultâneos por pedido, com 150 tickets cada.
- `failed`: o primeiro lote que falha encerra o pedido e cancela os demais na aplicação. O prazo de 55 s conta desde o aceite, e qualquer exceção leva a `failed`, para que nada fique preso em `running`.
- `done`: os lotes são juntados na ordem dos tickets, não na ordem de chegada, para que contagens e exemplos sejam os mesmos da `v2-decoupled`.

### API Contracts

Todas as rotas são medidas pela borda, `http://localhost:8000`. `GET /health` não muda.

#### POST /tickets/classification (SI-03.3)

Síncrona, com resposta igual à da `v2-decoupled` *(per resiliencia-e-modos/TD-04)*.

**Request body:**
- ticket_id: string, required — ao menos 1 caractere
- text: string, required — ao menos 1 caractere

**Response 200:**
- ticket_id: string
- category: string
- priority: string

**Prazo total:** 12 s na aplicação *(per resiliencia-e-modos/TD-02)*.

**Error responses:** 422, 502 e 503, ver `### Error Catalog`.

---

#### POST /tickets/extraction (SI-03.3)

Síncrona, com resposta igual à da `v2-decoupled` *(per resiliencia-e-modos/TD-04)*.

**Request body:** o mesmo de `POST /tickets/classification`.

**Response 200:**
- ticket_id: string
- order_number: string ou null
- product: string ou null

**Prazo total:** 12 s na aplicação *(per resiliencia-e-modos/TD-02)*.

**Error responses:** 422, 502 e 503, ver `### Error Catalog`.

---

#### POST /tickets/reply-suggestion (SI-03.4)

Passa a ser streaming *(per resiliencia-e-modos/TD-04)*. O JSON com `suggestion` deixa de existir.

**Request body:** o mesmo de `POST /tickets/classification`.

**Response 200:** enviada só depois que o primeiro trecho existe.
- Content-Type: text/event-stream
- X-Accel-Buffering: no — impede que a borda acumule os trechos
- corpo: os eventos de `### Events/Messages`

**Prazos:** 20 s até o primeiro trecho *(per resiliencia-e-modos/TD-02)*. Depois dele, 20 s sem nenhum trecho novo também encerram a geração, antes dos 30 s de silêncio que a borda tolera.

**Error responses:** 422 e 503 antes do primeiro trecho; evento `error` depois *(per resiliencia-e-modos/TD-06)*.

---

#### POST /reports/topics (SI-03.5)

Passa a ser assíncrona *(per resiliencia-e-modos/TD-04)*. O relatório deixa de vir nesta resposta.

**Request body:**
- start: data, required
- end: data, required — não pode ser anterior a `start`

**Response 202:** sem corpo.
- Location: /reports/topics/status/{id}
- Retry-After: 5

**Error responses:** 422, conferido antes de aceitar o pedido.

Um período sem tickets também é aceito e chega a `done` com `total_tickets` igual a 0, sem chamar o modelo.

---

#### GET /reports/topics/status/{id} (SI-03.5)

**Response 200:** enquanto o pedido não chega a `done`.
- state: string — `pending`, `running` ou `failed`
- progress: string — tickets processados e total, como `1800/5000`; só em `running`
- reason: string — só em `failed`

**Response 303:** quando o pedido chega a `done`.
- Location: /reports/topics/{id}

**Error responses:** 404 para um `id` desconhecido.

---

#### GET /reports/topics/{id} (SI-03.5)

**Response 200:** o mesmo corpo que a `v2-decoupled` devolvia no `POST`.
- start: data
- end: data
- total_tickets: inteiro
- topics: lista de `topic`, `count` e `examples`

**Error responses:** 404 para um `id` desconhecido ou um relatório que não chegou a `done`.

---

#### POST /v1/chat/completions (SI-03.3 e SI-03.4)

Chamada interna, de `app` para `gateway`, feita só pelo componente `gateway`, agora com o cliente assíncrono e `max_retries=0`.

**Request body:**
- model: string, required — a capacidade lógica da feature
- messages: lista, required — `TASK: {task}\n{content}`, como na fase 02
- stream: `true` só na sugestão

Toda falha do cliente (conexão, status de erro ou erro no meio do stream) vira uma única exceção da aplicação, declarada em `ports`. As features não conhecem o SDK.

### Error Catalog

O formato continua o da v1: `detail` com texto nos erros que a aplicação escreve, e lista nos 422 do pydantic.

| Situação | Resposta pela borda | Mudou em relação à `v2-decoupled` |
|---|---|---|
| Campo ausente, texto vazio ou data inválida | 422, `detail` em lista | não |
| `start` maior que `end` | 422, `"A data inicial é posterior à data final"` | não |
| Classificação fora dos valores permitidos | 502, `"Classificação fora dos valores permitidos"` | não |
| Pedido fora de `#` + 6 dígitos | 502, `"Número de pedido em formato inválido"` | não |
| F1, F2 ou F4 sem resposta de nenhum destino permitido | 503, `"O serviço de IA está indisponível no momento"` | sim, era 500 em texto |
| F4 sem nenhum modelo large | 503, a mesma mensagem; o mini não é usado | sim, era 500 em texto |
| Gateway fora do ar, ou chave recusada por orçamento ou limite | 503, a mesma mensagem | sim, era 500 em texto |
| Prazo da aplicação vencido na F1, na F4 ou na F2 antes do primeiro trecho | 503, `"O serviço de IA não respondeu dentro do prazo"` | sim, era 504 da borda |
| F2 falha depois do primeiro trecho | 200 já enviado; evento `error` | sim, caso novo |
| F3 falha depois do aceite | 200 no status, `state: "failed"` e `reason` | sim, caso novo |
| `id` de relatório desconhecido | 404, `"Relatório não encontrado"` | sim, caso novo |
| Resultado pedido antes de `done` | 404, `"Relatório não encontrado"` | sim, caso novo |

**`reason` da F3:** as mesmas duas mensagens do 503. Para qualquer outra exceção, `"O relatório não pôde ser gerado"`.

**Log:** a resposta nunca diz se a causa foi orçamento, limite ou provider. O log da aplicação registra a capacidade, o tipo da falha e o status que o gateway devolveu, sem o corpo do erro nem a chave.

### Events/Messages

Eventos SSE da sugestão (SI-03.4). Cada evento termina com uma linha em branco, e os acentos vão sem escape.

#### chunk

Sem linha `event:`, como no contrato do enunciado.

```
data: {"chunk": "Olá! Sinto muito pelo atraso"}
```

**Producer:** `suggestion` *(per resiliencia-e-modos/TD-04)*
**Consumer:** quem chamou a rota
**Trigger:** cada trecho de texto recebido do gateway; trechos vazios são descartados

#### end

```
event: end
data: {"ticket_id": "TK-00042"}
```

**Producer:** `suggestion` *(per resiliencia-e-modos/TD-04)*
**Consumer:** quem chamou a rota
**Trigger:** a geração terminou com sucesso; é o último evento

#### error

```
event: error
data: {"ticket_id": "TK-00042", "message": "A geração foi interrompida"}
```

**Producer:** `suggestion` *(per resiliencia-e-modos/TD-06)*
**Consumer:** quem chamou a rota
**Trigger:** falha ou silêncio de 20 s depois do primeiro trecho; é o último evento, e nenhum `end` vem depois
**Delivery semantics:** sem reenvio; o texto já recebido continua válido, e quem quiser outro rascunho repete o pedido

---

## Dependency Map

```
SI-03.1 (root)
└── SI-03.2 — depends on SI-03.1 (os preços são declarados nos destinos já criados)
    └── SI-03.3 — depends on SI-03.2 (as recusas da chave já existem)
        └── SI-03.4 — depends on SI-03.3 (cliente e protocolo assíncronos)
            └── SI-03.5 — depends on SI-03.4 (uma feature por vez)
                └── SI-03.6 — depends on SI-03.5 (as quatro features no modo final)
                    └── SI-03.7 — depends on SI-03.6 (código final aprovado pelas três suítes)
                        └── SI-03.8 — depends on SI-03.7 (o ADR da métrica cita a medição)
                            └── SI-03.9 — depends on SI-03.8 (o README aponta para os ADRs)
                                └── SI-03.10 — depends on SI-03.9 (documentação concluída)
```

---

## Deliverables

- [ ] SI-03.1 — Configurar retry, timeout e fallback no gateway
- [ ] SI-03.2 — Aplicar orçamento e limite de requisições
- [ ] SI-03.3 — Tornar `ports` assíncrono e dar prazo à classificação e à extração
- [ ] SI-03.4 — Entregar a sugestão em streaming
- [ ] SI-03.5 — Entregar o relatório de forma assíncrona
- [ ] SI-03.6 — Automatizar os cenários de falha em `tests/resilience/`
- [ ] SI-03.7 — Medir a `main`
- [ ] SI-03.8 — Registrar as decisões da fase em ADRs
- [ ] SI-03.9 — Concluir o README e desenhar a arquitetura da fase 3
- [ ] SI-03.10 — Conferir a entrega em um clone limpo (parada humana)

**Full test suites:**

- [ ] Suíte de caracterização passa, com o compose principal no ar (`docker compose -f tests/characterization/compose.yaml run --rm characterization`)
- [ ] Testes unitários passam (`docker compose run --rm --no-deps -v "$PWD/tests/unit:/unit:ro" app python -m unittest discover -s /unit`)
- [ ] Suíte de resiliência passa, com o compose principal no ar (`docker compose -f tests/resilience/compose.yaml run --rm resilience`)
- [ ] Testes do script de métrica passam (`python3 -m unittest discover -s metrics/tests`)
- [ ] `provider-fake/`, `edge/` e `data/` continuam sem alteração (`git diff v1-coupled -- provider-fake edge data` vazio)
