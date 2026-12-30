---
kind: phase
name: phase-02-gateway-e-refatoracao
test_specs_aware: true
sources_mtime:
  docs/phases/phase-02-gateway-e-refatoracao/context.md: "2026-12-30T22:02:46+0100"
  docs/phases/phase-02-gateway-e-refatoracao/library-refs.md: "2026-12-30T22:02:35+0100"
  docs/decisions/technical-decisions-gateway-e-refatoracao.md: "2026-12-30T22:02:06+0100"
  docs/project-plan.md: "2026-12-30T17:42:04+0100"
  docs/phases/phase-01-linha-de-base/context.md: "2026-12-30T17:42:04+0100"
---

# Phase 02 — Refatoração atrás do gateway

## Objective

Inverter a dependência dos providers sem mudar o comportamento externo: plano de refatoração com piloto e revisão, gateway mínimo no compose, features dependentes de uma abstração, suíte da `v1-coupled` passando sem alteração, e a `v2-decoupled` medida, versionada e marcada.

---

## Step Implementations

### SI-02.1 — Escrever o plano de refatoração

**Description:** Cria o `docs/refactoring-plan.md` antes de qualquer mudança em `app/`, com o alvo, a régua de aceite e o espaço onde cada verificação será registrada.

**Technical actions:**

1. Listar os componentes-alvo com os valores de `metrics/results/v1-coupled.csv` e a estratégia de cada um, nos termos do enunciado: aumentar A (`ports`), inverter a dependência (features, `tickets`, `gateway`), reduzir Ca (`config`, `schemas`) e eliminar (`llm`) (per `gateway-e-refatoracao/TD-03`)
2. Registrar a ordem: `classification` como piloto, depois `extraction`, `suggestion`, `report` com `tickets` e a remoção dos módulos antigos (per `gateway-e-refatoracao/TD-06`)
3. Registrar que "reduzir Ca" de `config` e `schemas` é a hipótese inicial, que o protótipo da pesquisa já indicou que ela não basta, e que o piloto real vai confirmar ou não; a revisão não deve ser apresentada como surpresa (per `gateway-e-refatoracao/TD-06`)
4. Definir a **verificação padrão**, feita a cada componente: suíte 16 de 16; `git diff v1-coupled -- tests/characterization` vazio; métrica do código atual; em `/admin/calls`, o modelo large da feature e 3 tentativas com o provider em `error_500` (per `gateway-e-refatoracao/TD-07` e a revisão da `gateway-e-refatoracao/TD-06`)
5. Criar a tabela de verificações, com a linha da v1, e a seção de handoff: o que foi entregue ao agente, o que os juízes aceitaram ou rejeitaram e por quê, preenchida quando acontece

**Tests:** _(empty — documento)_

**Dependencies:** none

**Acceptance criteria:**

- `docs/refactoring-plan.md` tem componentes-alvo, estratégia de cada um, ordem, critério de pronto, verificação padrão, tabela de verificações e seção de handoff
- Os valores da v1 na tabela são os de `metrics/results/v1-coupled.csv`
- O critério de pronto diz: nenhum componente na zona de dor, só `main` importa `gateway`, e a verificação padrão aprovada em todas as features
- O plano avisa que o D das features sobe de 0,25 para cerca de 0,50 e explica por que isso não é regressão
- `git diff v1-coupled -- app` não mostra diferença

---

### SI-02.2 — Subir o gateway e o banco no compose

**Description:** Coloca o LiteLLM na frente dos providers, com as quatro capacidades, sem que a aplicação o use ainda.

**Technical actions:**

1. Criar `gateway/config.yaml` com `ticket-classification` e `order-extraction` em `openai/gpt-fake-large`, `reply-suggestion` e `topics-report` em `anthropic/claude-fake-large`, `api_base` do `provider-fake` e chaves por `os.environ/` (per `gateway-e-refatoracao/TD-02`)
2. Na mesma configuração, declarar `max_tokens: 2000` nas duas capacidades Anthropic, valor da v1 e exigência do provider, e `num_retries: 2` em `router_settings` (per `gateway-e-refatoracao/TD-04`)
3. Acrescentar o serviço `gateway-db` ao `compose.yaml`, com `postgres:17-alpine`, volume nomeado e healthcheck com `pg_isready` (per `gateway-e-refatoracao/TD-05`)
4. Acrescentar o serviço `gateway`, com `ghcr.io/berriai/litellm:v1.108.36`, configuração montada somente para leitura, `LITELLM_LOCAL_MODEL_COST_MAP=True`, só as variáveis de que precisa, healthcheck em `/health/readiness` e dependência de `gateway-db` e `provider-fake` saudáveis (per `gateway-e-refatoracao/TD-01`)
5. Acrescentar `LITELLM_MASTER_KEY`, `GATEWAY_API_KEY` e `GATEWAY_DB_PASSWORD` ao `.env.example`, com valores fictícios de 16 caracteres ou mais

**Tests:** _(empty — Infra)_

**Dependencies:** SI-02.1 — o plano vem antes da primeira mudança

**Acceptance criteria:**

- `docker compose up -d --build --wait` termina com código 0 em um volume vazio, e de novo em uma segunda subida
- Com a master key, uma chamada a cada capacidade retorna 200, e `/admin/calls` mostra uma linha por chamada, com `gpt-fake-large` ou `claude-fake-large` conforme o mapeamento
- Com o provider da capacidade em `error_500`, uma chamada ao gateway gera exatamente 3 linhas em `/admin/calls`
- Nenhum modelo mini aparece em `gateway/config.yaml`
- `git diff v1-coupled -- app` não mostra diferença, e a suíte continua em 16 de 16

---

### SI-02.3 — Criar a chave da aplicação sem passo manual

**Description:** Um serviço que roda uma vez, cria ou atualiza a chave virtual e só então libera a aplicação.

**Technical actions:**

1. Criar `gateway/create_key.py`, só com a biblioteca padrão, que garante no gateway a chave `GATEWAY_API_KEY` com acesso apenas às quatro capacidades: cria com `/key/generate` ou, se já existir, atualiza com `/key/update` (per `gateway-e-refatoracao/TD-05`)
2. Acrescentar ao compose o serviço `gateway-keys`, em `python:3.12-slim`, com o script montado somente para leitura e dependência de `gateway` saudável
3. Fazer `app` depender de `gateway-keys` com `service_completed_successfully` e receber `GATEWAY_BASE_URL` e `GATEWAY_API_KEY` por `environment`; o `env_file` continua até a SI-02.9, porque as features ainda não migradas usam as chaves dos providers (per `gateway-e-refatoracao/TD-05`)

**Tests:** _(empty — Infra; o script é conferido pela subida com volume vazio e pela segunda subida)_

**Dependencies:** SI-02.2 — gateway no ar

**Acceptance criteria:**

- `docker compose up -d --build --wait` termina com código 0 em um volume vazio e em uma segunda subida, e `gateway-keys` termina com código 0 nas duas
- A chave da aplicação chama as quatro capacidades com sucesso
- A chave da aplicação é recusada para um modelo fora da lista e na rota administrativa `/key/generate`, e uma chave inválida recebe 401; nenhum desses pedidos aparece em `/admin/calls`
- Com o gateway fora do ar, o script termina com código diferente de 0 e uma mensagem que diz o motivo
- A suíte continua em 16 de 16

---

### SI-02.4 — Migrar o piloto: `classification`

**Description:** Cria a abstração e o adaptador e migra só a F1. As outras três features continuam no caminho da v1.

**Technical actions:**

1. Criar `app/helpdesk/ports.py`, só com protocolos: `LanguageModel`, com `complete(capability, task, content) -> str`, e `TicketSource`, com `in_period(start, end) -> list[dict]` (per `gateway-e-refatoracao/TD-03`)
2. Criar `app/helpdesk/gateway.py`, que herda de `LanguageModel` e chama `POST /v1/chat/completions` com o SDK da OpenAI e `max_retries=0`, conforme `### API Contracts` (per `gateway-e-refatoracao/TD-04`)
3. Alterar `classification.py` para receber um `LanguageModel`, o `ticket_id` e o `text`, guardar o nome `ticket-classification`, ler o JSON com `json.loads` e ter a própria classe `Classification` (per `gateway-e-refatoracao/TD-02`, `gateway-e-refatoracao/TD-03`)
4. Fazer `main.py` ler `GATEWAY_BASE_URL` e `GATEWAY_API_KEY`, criar o adaptador e entregá-lo à feature
5. Criar `app/CLAUDE.md` com a regra de que só `main` importa features, `tickets` e `gateway`, e acrescentar a `tests/CLAUDE.md` o comando dos testes unitários, com `unittest` dentro da imagem de `app` e a pasta `tests/unit/` montada

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `classification.classify` | Unit, com modelo falso: sucesso, capacidade e tarefa pedidas, categoria inválida e prioridade inválida (502) | `tests/unit/test_classification.py` |
| `POST /tickets/classification` | Caracterização pela borda, sem alteração | `tests/characterization/test_classification.py` |

**Dependencies:** SI-02.3 — chave da aplicação

**Acceptance criteria:**

- `POST /tickets/classification` com o ticket `TK-00042` retorna o mesmo corpo da v1, e `/admin/calls` mostra uma linha `classify` em `gpt-fake-large`
- Com a OpenAI em `error_500`, a F1 retorna 500 e `/admin/calls` mostra exatamente 3 linhas; o tempo observado é registrado no plano
- Com o serviço `gateway` parado, a F1 retorna 500 pela borda e as outras três features continuam respondendo 200
- Uma categoria ou prioridade fora da lista gera 502 com `"Classificação fora dos valores permitidos"`
- Só `main.py` importa `gateway`
- A suíte passa em 16 de 16, e `git diff v1-coupled -- tests/characterization` fica vazio

---

### SI-02.5 — Medir o piloto e revisar o plano (parada humana)

**Description:** Compara o piloto real com o plano e decide, com o número na mão, o que muda antes de escalar. A execução para aqui até o usuário aprovar.

**Technical actions:**

1. Medir `app/helpdesk` com `metrics/coupling.py`, gravando fora de `metrics/results/`, e registrar no plano a tabela de antes e depois do piloto (per `gateway-e-refatoracao/TD-07`)
2. Registrar no handoff o que foi entregue ao agente no piloto e o que cada juiz aceitou ou rejeitou
3. Escrever a revisão do plano a partir do que foi medido: o que mudou, por quê e qual número sustenta. Se `config` e `schemas` continuarem com D 1,00, a estratégia passa de reduzir Ca para dissolver; se a medição mostrar outra coisa, a revisão registra o que ela mostrou (per `gateway-e-refatoracao/TD-06`)
4. Mostrar ao usuário a medição e a revisão, e pedir aprovação para escalar

**Tests:** _(empty — medição e documento)_

**Dependencies:** SI-02.4 — piloto concluído

**Acceptance criteria:**

- O plano mostra Ca, Ce, I, A e D de cada componente antes e depois do piloto, com o comando que os produz
- O plano tem ao menos uma revisão com o que mudou, o motivo e o número medido no piloto real
- `metrics/results/` continua só com a medição da `v1-coupled`
- As SIs seguintes só começam depois da aprovação explícita do usuário

---

### SI-02.6 — Migrar `extraction`

**Description:** Leva a F4 para a abstração, com a mesma forma do piloto.

**Technical actions:**

1. Alterar `extraction.py` para receber um `LanguageModel`, o `ticket_id` e o `text`, guardar o nome `order-extraction` e ter a própria classe `OrderData` (per `gateway-e-refatoracao/TD-02`, `gateway-e-refatoracao/TD-03`)
2. Ajustar a rota em `main.py` para entregar o adaptador
3. Rodar a verificação padrão e registrar a linha no plano, inclusive se houver rejeição (per `gateway-e-refatoracao/TD-07`)

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `extraction.extract` | Unit, com modelo falso: sucesso, campos nulos, capacidade e tarefa pedidas e pedido em formato inválido (502) | `tests/unit/test_extraction.py` |
| `POST /tickets/extraction` | Caracterização pela borda, sem alteração | `tests/characterization/test_extraction.py` |

**Dependencies:** SI-02.5 — plano revisado e aprovado

**Acceptance criteria:**

- `POST /tickets/extraction` com nota fiscal 530720 e pedido #605065 no mesmo texto retorna `order_number: "#605065"`
- `/admin/calls` mostra uma linha `extract` em `gpt-fake-large` por pedido e, com a OpenAI em `error_500`, exatamente 3
- Um pedido fora de `#` + 6 dígitos gera 502 com `"Número de pedido em formato inválido"`
- A verificação padrão está registrada no plano, com a suíte em 16 de 16

---

### SI-02.7 — Migrar `suggestion`

**Description:** Leva a F2 para a abstração. É a primeira feature a trocar o formato Messages, da Anthropic, pelo Chat Completions.

**Technical actions:**

1. Alterar `suggestion.py` para receber um `LanguageModel`, o `ticket_id` e o `text`, guardar o nome `reply-suggestion` e ter a própria classe `ReplySuggestion` (per `gateway-e-refatoracao/TD-02`, `gateway-e-refatoracao/TD-03`)
2. Ajustar a rota em `main.py` para entregar o adaptador, sem streaming, como na v1
3. Rodar a verificação padrão e registrar a linha no plano, inclusive se houver rejeição (per `gateway-e-refatoracao/TD-07`)

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `POST /tickets/reply-suggestion` | Caracterização pela borda, sem alteração: texto completo | `tests/characterization/test_reply_suggestion.py` |

**Dependencies:** SI-02.6 — um componente por vez

**Acceptance criteria:**

- `POST /tickets/reply-suggestion` com o ticket `TK-00042` retorna o texto completo gravado em `expected/`, sem corte
- `/admin/calls` mostra uma linha `suggest` em `claude-fake-large` por pedido, com `stream: false` e, com a Anthropic em `error_500`, exatamente 3
- A verificação padrão está registrada no plano, com a suíte em 16 de 16

---

### SI-02.8 — Migrar `report` e `tickets`

**Description:** Leva a F3 para a abstração. O relatório passa a depender de duas portas: o modelo e a fonte de tickets.

**Technical actions:**

1. Alterar `tickets.py` para uma classe que herda de `TicketSource` e recebe o caminho do arquivo na criação (per `gateway-e-refatoracao/TD-03`)
2. Alterar `report.py` para receber um `LanguageModel` e um `TicketSource`, guardar o nome `topics-report` e o tamanho do lote, e ter as próprias classes `Topic` e `TopicsReport`; os lotes continuam em sequência (per `gateway-e-refatoracao/TD-02`, `gateway-e-refatoracao/TD-03`)
3. Fazer `main.py` criar a fonte de tickets com `/data/tickets.jsonl` e entregar as duas dependências
4. Rodar a verificação padrão e registrar a linha no plano, inclusive se houver rejeição (per `gateway-e-refatoracao/TD-07`)

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `POST /reports/topics` | Caracterização pela borda, sem alteração: dois lotes, um lote, período vazio, invertido e sem `end` | `tests/characterization/test_topics_report.py` |

**Dependencies:** SI-02.7 — um componente por vez

**Acceptance criteria:**

- `POST /reports/topics` de 2026-08-18 a 2026-08-18 retorna o corpo gravado em `expected/`, e `/admin/calls` mostra 2 linhas `topics` em `claude-fake-large`
- Com a Anthropic em `error_500`, o mesmo pedido retorna 500 e `/admin/calls` mostra exatamente 3 linhas
- Um período vazio retorna `topics: []` sem nenhuma chamada ao modelo
- `report` não importa `tickets`
- A verificação padrão está registrada no plano, com a suíte em 16 de 16

---

### SI-02.9 — Remover `llm`, `config` e `schemas`

**Description:** Apaga o caminho da v1 e tira da aplicação as chaves dos providers.

**Technical actions:**

1. Mover `TicketInput` e `PeriodInput` para `main.py` e apagar `llm.py`, `config.py` e `schemas.py`, conforme a estratégia aprovada na SI-02.5 (per `gateway-e-refatoracao/TD-03`)
2. Retirar `anthropic` de `app/requirements.txt` (per `gateway-e-refatoracao/TD-04`)
3. Retirar o `env_file` do serviço `app`, que passa a receber só `GATEWAY_BASE_URL` e `GATEWAY_API_KEY` (per `gateway-e-refatoracao/TD-05`)
4. Rodar a verificação padrão nas quatro features e registrar a linha no plano, com o critério de pronto conferido item a item (per `gateway-e-refatoracao/TD-07`)

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| As quatro features | Caracterização pela borda, sem alteração | `tests/characterization/` |
| `classification` e `extraction` | Unit, sem alteração | `tests/unit/` |

**Dependencies:** SI-02.8 — nenhuma feature usa mais os módulos antigos

**Acceptance criteria:**

- `grep -rE "gpt-fake|claude-fake" app/` e `grep -rE "FAKE_OPENAI_KEY|FAKE_ANTHROPIC_KEY|sk-fake-openai|sk-ant-fake" app/` não retornam nada
- `docker compose exec app env` e a definição de `app` em `docker compose config` não contêm as chaves dos providers nem a master key
- Nenhum componente tem ao mesmo tempo A < 0,5, I < 0,5 e D ≥ 0,5; `ports` tem A 1,00 e D 0,00
- Só `main` importa features, `tickets` e `gateway`, e a medição não emite aviso de `__init__.py`
- A suíte passa em 16 de 16, os testes unitários passam e `git diff v1-coupled -- tests/characterization` fica vazio

---

### SI-02.10 — Registrar as decisões em ADRs

**Description:** Escreve os ADRs da fase depois de o comportamento ter sido demonstrado, cada um com a evidência que o sustenta.

**Technical actions:**

1. `docs/adr/0001`: escolha e posição do gateway, com a comparação entre LiteLLM e Bifrost e o teste sem internet; nível solução (per `gateway-e-refatoracao/TD-01`)
2. `docs/adr/0002`: capacidades lógicas e mapeamento para os modelos físicos, incluindo onde ficam `max_tokens` e retries; nível solução (per `gateway-e-refatoracao/TD-02`, `gateway-e-refatoracao/TD-04`)
3. `docs/adr/0003`: por que existe o serviço `gateway-db`; nível solução (per `gateway-e-refatoracao/TD-05`)
4. `docs/adr/0004`: por que existe o serviço `gateway-keys`; nível solução (per `gateway-e-refatoracao/TD-05`)
5. `docs/adr/0005`: leitura da métrica, com o destino de `config`, `schemas` e `llm`, o limite de I = 0,50 e a declaração de que não há exceção; nível software, a concluir na fase 03 com a medição da `main` (per `gateway-e-refatoracao/TD-03`)

**Tests:** _(empty — documentos)_

**Dependencies:** SI-02.9 — comportamento final demonstrado

**Acceptance criteria:**

- Cada ADR segue `docs/adr/0000-template.md` e tem a linha `Nível:` preenchida
- Todo serviço do compose além de `provider-fake`, `edge`, `app` e `gateway` tem um ADR que cita o requisito que o exige
- Cada seção "Evidência" traz um comando que foi executado nesta fase e o resultado observado
- Nenhum ADR descreve orçamento, limite ou fallback como já existentes

---

### SI-02.11 — Atualizar o README e desenhar a arquitetura da fase 2

**Description:** Deixa quem clona o repositório capaz de rodar, trocar um modelo e enxergar o que mudou da v1 para cá.

**Technical actions:**

1. Atualizar "Como rodar": os serviços novos, os testes unitários e o aviso de que um `.env` da v1 precisa ser recriado a partir do `.env.example`
2. Documentar o gateway: tabela de capacidades, o componente `app/helpdesk/gateway.py` como único que o chama, e o passo a passo para trocar um modelo alterando só `gateway/config.yaml` e reiniciando só `gateway` (per `gateway-e-refatoracao/TD-02`)
3. Avisar, no "Diagnóstico da v1", que os comandos e os trechos citados valem para a tag `v1-coupled`
4. Criar o projeto LikeC4 `docs/architecture/phase2/`, a partir do código refatorado, com as visões equivalentes às da `phase1`: containers, componentes, acoplamento e a queda de um provider; exportar os PNGs e remover o `.gitkeep`

**Tests:** _(empty — documentação)_

**Dependencies:** SI-02.10 — o README aponta para os ADRs

**Acceptance criteria:**

- `cp .env.example .env && docker compose up -d --build --wait`, em um clone limpo e sem volumes antigos, termina com código 0, e `curl -s localhost:8000/health` retorna 200 logo em seguida
- Seguindo o README, a troca de modelo de uma capacidade aparece em `/admin/calls` na chamada seguinte, e o horário de início do contêiner `app` não muda; ao final, a configuração volta ao large
- `likec4 validate docs/architecture --max-warnings 0` passa
- Os imports desenhados na visão de acoplamento são os mesmos do código, e nenhuma feature aponta para um provider ou modelo físico

---

### SI-02.12 — Medir e marcar a `v2-decoupled` (parada humana)

**Description:** Produz a segunda medição oficial a partir de um checkout do commit candidato e marca a tag. A execução para aqui até o usuário aprovar.

**Technical actions:**

1. Subir o ambiente do zero, sem volumes antigos, e rodar a suíte, os testes unitários e os testes da métrica
2. Com aprovação do usuário, criar o commit candidato; medir um checkout dele com `git worktree` e gravar `metrics/results/v2-decoupled.csv` e `.svg` (per `gateway-e-refatoracao/TD-07`)
3. Fechar o `docs/refactoring-plan.md` com a comparação entre `v1-coupled` e `v2-decoupled`
4. Mostrar as evidências ao usuário e pedir aprovação para o commit da medição e para a tag anotada `v2-decoupled`; publicar em `origin` só com aprovação específica, e nunca em `upstream`
5. Depois da tag, repetir a medição sobre um checkout dela e comparar com o arquivo versionado

**Tests:** _(empty — marco do git; as suítes completas são executadas na ação 1)_

**Dependencies:** SI-02.11 — documentação concluída

**Acceptance criteria:**

- `git diff v1-coupled v2-decoupled -- tests/characterization` e `git diff v1-coupled v2-decoupled -- provider-fake edge data` não mostram diferença
- A suíte passa em 16 de 16 contra o ambiente construído a partir do commit da tag
- `metrics/results/v2-decoupled.csv` tem o cabeçalho `component,ca,ce,i,a,d` e nenhum componente na zona de dor
- Repetir a medição sobre um checkout da tag deixa `git diff -- metrics/results` vazio
- A tag só existe depois da aprovação explícita do usuário

---

## Technical Specifications

### API Contracts

#### Contrato externo (SI-02.4 a SI-02.9)

Nada muda pela borda (`http://localhost:8000`): rotas, campos, status e modo de resposta são os fixados na fase 01, em `docs/phases/phase-01-linha-de-base/phase-01-linha-de-base.md` → `### API Contracts`. A suíte de `tests/characterization/` é o juiz e não pode ser alterada.

| Rota | Feature | Chama o gateway |
|---|---|---|
| `POST /tickets/classification` | F1, `classification` | 1 vez |
| `POST /tickets/extraction` | F4, `extraction` | 1 vez |
| `POST /tickets/reply-suggestion` | F2, `suggestion` | 1 vez, sem streaming |
| `POST /reports/topics` | F3, `report` | 1 vez por lote de 150 tickets, em sequência |
| `GET /health` | — | não |

---

#### POST /v1/chat/completions (SI-02.4)

Chamada interna, de `app` para `gateway`, feita só pelo componente `gateway` *(per gateway-e-refatoracao/TD-04)*. As quatro features usam este mesmo formato.

**Request headers:**
- Authorization: `Bearer <GATEWAY_API_KEY>`
- Content-Type: application/json

**Request body:**
- model: string, required — nome da capacidade lógica da feature, nunca um modelo físico
- messages: lista, required — uma mensagem com `role: "user"` e `content` igual a `TASK: {task}\n{content}`, como na v1

A aplicação não envia `stream`, porque o modo de resposta não muda nesta fase. Também não envia `max_tokens`: é uma exigência do provider Anthropic e fica na configuração do gateway.

**Response 200:**
- choices[0].message.content: string — texto do modelo, que a feature interpreta

**Error responses:** ver `### Error Catalog`.

**Tentativas:** o cliente usa `max_retries=0`; o gateway, `num_retries: 2`. Uma requisição com o provider em `error_500` gera 3 chamadas em `/admin/calls`, como na v1.

### Error Catalog

O formato de erro da v1 é mantido: `detail` nos erros que a aplicação escreve ou que o pydantic valida, e texto puro na falha não tratada.

| Situação | Resposta pela borda | Mudou em relação à v1 | Quem confere |
|---|---|---|---|
| Campo ausente, texto vazio ou data inválida | 422, `detail` em lista | não | suíte |
| `start` maior que `end` em `/reports/topics` | 422, `"A data inicial é posterior à data final"` | não | suíte |
| Classificação fora dos valores permitidos | 502, `"Classificação fora dos valores permitidos"` | não | teste unitário com modelo falso |
| Pedido fora de `#` + 6 dígitos | 502, `"Número de pedido em formato inválido"` | não | teste unitário com modelo falso |
| Provider em `error_500`, depois de 3 tentativas | 500, `Internal Server Error` em texto | só o tempo: cerca de 5 s, contra 1,4 s | conferência em `/admin/calls` |
| Gateway fora do ar ou chave recusada | 500, `Internal Server Error` em texto | caso novo | conferência manual na SI-02.4 |
| Provider travado | 504 da borda em 30 s | não | não se confere nesta fase; o timeout explícito entra na fase 03 |

Tratar falha de provider com resposta própria mudaria o comportamento externo, então fica para a fase 03.

---

## Dependency Map

```
SI-02.1 (root)
└── SI-02.2 — depends on SI-02.1 (o plano vem antes da primeira mudança)
    └── SI-02.3 — depends on SI-02.2 (gateway no ar)
        └── SI-02.4 — depends on SI-02.3 (chave da aplicação)
            └── SI-02.5 — depends on SI-02.4 (piloto concluído)
                └── SI-02.6 — depends on SI-02.5 (plano revisado e aprovado)
                    └── SI-02.7 — depends on SI-02.6 (um componente por vez)
                        └── SI-02.8 — depends on SI-02.7 (um componente por vez)
                            └── SI-02.9 — depends on SI-02.8 (nenhuma feature usa mais os módulos antigos)
                                └── SI-02.10 — depends on SI-02.9 (comportamento final demonstrado)
                                    └── SI-02.11 — depends on SI-02.10 (o README aponta para os ADRs)
                                        └── SI-02.12 — depends on SI-02.11 (documentação concluída)
```

---

## Deliverables

- [ ] SI-02.1 — Escrever o plano de refatoração
- [ ] SI-02.2 — Subir o gateway e o banco no compose
- [ ] SI-02.3 — Criar a chave da aplicação sem passo manual
- [ ] SI-02.4 — Migrar o piloto: `classification`
- [ ] SI-02.5 — Medir o piloto e revisar o plano (parada humana)
- [ ] SI-02.6 — Migrar `extraction`
- [ ] SI-02.7 — Migrar `suggestion`
- [ ] SI-02.8 — Migrar `report` e `tickets`
- [ ] SI-02.9 — Remover `llm`, `config` e `schemas`
- [ ] SI-02.10 — Registrar as decisões em ADRs
- [ ] SI-02.11 — Atualizar o README e desenhar a arquitetura da fase 2
- [ ] SI-02.12 — Medir e marcar a `v2-decoupled` (parada humana)

**Full test suites:**

- [ ] Suíte de caracterização passa, com o compose principal no ar (`docker compose -f tests/characterization/compose.yaml run --rm characterization`)
- [ ] Testes unitários passam (`docker compose run --rm --no-deps -v "$PWD/tests/unit:/unit:ro" app python -m unittest discover -s /unit`)
- [ ] Testes do script de métrica passam (`python3 -m unittest discover -s metrics/tests`)
- [ ] `tests/characterization/` continua idêntica à da `v1-coupled` (`git diff v1-coupled -- tests/characterization` vazio)
- [ ] `provider-fake/`, `edge/` e `data/` continuam sem alteração (`git diff v1-coupled -- provider-fake edge data` vazio)
