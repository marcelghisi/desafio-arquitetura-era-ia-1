---
kind: phase
name: phase-01-linha-de-base
test_specs_aware: true
sources_mtime:
  docs/phases/phase-01-linha-de-base/context.md: "2026-12-30T02:56:29+0100"
  docs/phases/phase-01-linha-de-base/library-refs.md: "2026-12-30T02:51:13+0100"
  docs/decisions/technical-decisions-linha-de-base.md: "2026-12-30T02:50:10+0100"
  docs/project-plan.md: "2026-12-29T18:14:51+0100"
---

# Phase 01 — Diagnóstico e linha de base

## Objective

Entender, fixar e medir a aplicação recebida, sem alterar `app/`: diagnóstico das quatro dores e comparação large/mini registrados, suíte de caracterização passando na tag `v1-coupled` e a medição dessa tag versionada em CSV e gráfico A × I.

---

## Step Implementations

### SI-01.1 — Registrar as dores do relatório e da sugestão

**Description:** Cria o README do fork e registra, com evidência medida pela borda, as duas dores de espera: o relatório do mês que não chega e a sugestão que deixa o atendente sem ver nada.

**Technical actions:**

1. Substituir o `README.md` do enunciado pelo do projeto, com título, link para `docs/ENUNCIADO.md` e a seção "Diagnóstico da v1"; as demais seções obrigatórias entram nas fases em que forem produzidas (per `linha-de-base/TD-08`)
2. Antes e depois de cada cenário, chamar `POST /admin/reset`, e incluir essa chamada nos comandos registrados
3. Relatório: pedir `POST /reports/topics` de 2026-08-01 a 2026-08-31 com `curl`, registrar status, tempo e as chamadas `topics` em `/admin/calls`, inclusive as que chegam depois do 504; causa em `app/helpdesk/report.py` (lotes em sequência dentro da requisição) e `edge/nginx.conf` (`proxy_read_timeout 30s`)
4. Sugestão: chamar `POST /tickets/reply-suggestion` com `curl -N` e registrar o tempo até o primeiro byte e o tempo total; causa em `app/helpdesk/suggestion.py` e em `call_anthropic`, de `app/helpdesk/llm.py`, que espera a resposta completa

**Tests:** _(empty — registro de diagnóstico; a evidência é o resultado observado no README)_

**Dependencies:** none

**Acceptance criteria:**

- O comando do relatório do mês, copiado do README, retorna `504` da borda em cerca de 30 s
- `GET /admin/calls` depois desse pedido mostra chamadas `topics` ao `claude-fake-large`
- O comando da sugestão, copiado do README, mostra tempo até o primeiro byte praticamente igual ao tempo total, de cerca de 16 s
- As duas dores têm no README o comando, o resultado observado e o trecho de `app/` onde está a causa

---

### SI-01.2 — Registrar as dores da queda de provider e da troca de modelo

**Description:** Completa a seção "Diagnóstico da v1" com as duas dores de acoplamento ao provider, e desfaz a única alteração temporária permitida em `app/`.

**Technical actions:**

1. Provider fora do ar: ligar `error_500` em um provider por vez com `POST /admin/failures`, chamar as quatro features e registrar quais param, status, tempo e número de tentativas em `/admin/calls`; causa em `app/helpdesk/config.py` (modelo fixo por feature) e `app/helpdesk/llm.py` (sem alternativa em outro provider)
2. Provider travado: repetir com o modo `timeout` em uma feature e registrar status e tempo na borda; causa em `app/helpdesk/llm.py`, cujos clientes não definem timeout
3. Troca de modelo: alterar uma constante de `app/helpdesk/config.py`, mostrar em `/admin/calls` que a chamada seguinte ainda usa o modelo antigo, reconstruir com `docker compose up -d --build app` e mostrar o modelo novo
4. Desfazer a troca com `git restore app/`, reconstruir o serviço `app` e chamar `POST /admin/reset`

**Tests:** _(empty — registro de diagnóstico; a evidência é o resultado observado no README)_

**Dependencies:** SI-01.1 — a seção do README precisa existir

**Acceptance criteria:**

- Com `error_500` em um provider, as features que dependem dele retornam `500`, `/admin/calls` mostra 3 tentativas por pedido e as features do outro provider retornam `200`
- Com `timeout` no provider, a feature chamada retorna `504` da borda em cerca de 30 s
- O README mostra o modelo antigo em `/admin/calls` antes de reconstruir a imagem e o novo só depois
- `git diff upstream/main -- app` não mostra diferença ao final
- As quatro dores têm no README o comando, o resultado observado e o trecho de `app/` onde está a causa

---

### SI-01.3 — Comparar large e mini nas quatro tarefas

**Description:** Produz a evidência medida que o ADR de fallback da fase 03 vai citar.

**Technical actions:**

1. Criar `metrics/compare_models.py`, só com a biblioteca padrão, que chama o provider por HTTP nos modelos large e mini, no mesmo provider que cada feature usa na v1 (per `linha-de-base/TD-08`)
2. Cobrir 5.000 tickets em `classify` e `extract`, os 34 lotes de 150 tickets do mês em `topics` e 50 tickets em `suggest`, com chamadas simultâneas em número limitado (per `linha-de-base/TD-08`)
3. Gravar `docs/evidence/large-vs-mini.md` com o comando, a cobertura, a contagem de saídas diferentes por tarefa, a divisão das diferenças da extração por campo, o tamanho médio das sugestões e um exemplo de cada diferença
4. Chamar `POST /admin/reset` ao terminar e avisar no próprio arquivo que a execução enche o `/admin/calls`, que guarda só as últimas 5.000 chamadas

**Tests:** _(empty — script de evidência; conferido pela repetição e pelos totais dos critérios abaixo)_

**Dependencies:** SI-01.2 — a execução apaga os registros de `/admin/calls` usados no diagnóstico

**Acceptance criteria:**

- `python3 metrics/compare_models.py`, com o compose no ar, grava `docs/evidence/large-vs-mini.md`, e uma segunda execução produz os mesmos números
- O arquivo mostra 0 diferenças em 5.000 tickets na classificação e 0 em 34 lotes nos temas, inclusive nos exemplos
- O arquivo mostra 1.533 diferenças em 5.000 tickets na extração (30,7%), separadas entre número do pedido e produto
- O arquivo mostra o tamanho médio da sugestão nos dois modelos, sobre 50 tickets
- Com o provider fora do ar, o script termina com código diferente de 0 e não altera o arquivo existente

---

### SI-01.4 — Preparar a execução da suíte de caracterização

**Description:** Infraestrutura da suíte: um único comando que só exige Docker, sem tocar no `compose.yaml` principal.

**Technical actions:**

1. Criar `tests/characterization/requirements.txt` com `pytest==9.2.0` e `httpx==0.29.0` (per `linha-de-base/TD-01`)
2. Criar `tests/characterization/compose.yaml` com o serviço `characterization`: `python:3.12-slim`, pasta montada somente para leitura, borda em `http://host.docker.internal:8000` via `host-gateway` e `pytest -p no:cacheprovider` (per `linha-de-base/TD-02`)
3. Criar `tests/characterization/conftest.py` com um `httpx.Client` de escopo de sessão, `HELPDESK_URL` como URL base, `trust_env=False` e timeout de 60 s, para que um corte da borda apareça como 504 (per `linha-de-base/TD-04`)
4. Criar `tests/CLAUDE.md`, fora da pasta fixada, com o comando da suíte e a regra de que `tests/characterization/` não muda entre `v1-coupled` e `v2-decoupled`

**Tests:** _(empty — Infra)_

**Dependencies:** SI-01.2 — `app/` precisa estar de volta ao estado do repositório base

**Acceptance criteria:**

- `docker compose -f tests/characterization/compose.yaml run --rm characterization` instala as dependências e inicia o pytest sem erro de configuração; sem casos ainda, termina com código 5
- O comando não cria arquivos em `tests/characterization/`
- `git diff upstream/main -- compose.yaml` não mostra diferença

---

### SI-01.5 — Fixar classificação e extração

**Description:** Fixa o contrato observado das duas features rápidas, F1 e F4, inclusive o caso em que o mini erra na extração.

**Technical actions:**

1. Criar `tests/characterization/checks.py` com a regra de comparação: status e JSON inteiro no que a aplicação escreve; status e lista exata de `type` e `loc` nos 422 do pydantic (per `linha-de-base/TD-03`)
2. Criar `tests/characterization/test_classification.py` com os 3 casos de `### API Contracts` → `POST /tickets/classification`, em `pytest.param` com `id` legível
3. Criar `tests/characterization/test_extraction.py` com os 5 casos de `### API Contracts` → `POST /tickets/extraction`, incluindo nota fiscal com pedido no mesmo texto e o caso sem pedido nem produto (per `linha-de-base/TD-03`)
4. Provar que a suíte detecta mudança: alterar temporariamente um valor esperado de cada arquivo, ver a falha e desfazer

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `POST /tickets/classification` | Caracterização pela borda: 1 sucesso e 2 erros de entrada | `tests/characterization/test_classification.py` |
| `POST /tickets/extraction` | Caracterização pela borda: 3 sucessos e 2 erros de entrada | `tests/characterization/test_extraction.py` |

**Dependencies:** SI-01.4 — cliente e forma de execução

**Acceptance criteria:**

- `POST /tickets/classification` com o ticket `TK-00042` retorna `200` com `category: "delivery"` e `priority: "high"`
- `POST /tickets/extraction` com nota fiscal 530720 e pedido #605065 no mesmo texto retorna `200` com `order_number: "#605065"` e `product: "mouse sem fio"`
- `POST /tickets/extraction` com `Vocês têm loja física?` retorna `200` com `order_number` e `product` nulos
- As duas rotas retornam `422` com `string_too_short` para `text` vazio e `missing` para falta de `ticket_id`
- Um valor diferente em qualquer campo de uma resposta `200` faz a suíte falhar

---

### SI-01.6 — Fixar sugestão e relatório

**Description:** Fixa o contrato observado das duas features lentas, F2 e F3, e documenta o comando da suíte completa.

**Technical actions:**

1. Gravar em `tests/characterization/expected/` os corpos inteiros observados na v1: a sugestão do `TK-00042`, o relatório de 2026-08-18 e o de 2026-07-31 a 2026-08-01 (per `linha-de-base/TD-03`, `linha-de-base/TD-04`)
2. Criar `tests/characterization/test_reply_suggestion.py` com os 3 casos de `### API Contracts` → `POST /tickets/reply-suggestion`
3. Criar `tests/characterization/test_topics_report.py` com os 5 casos de `### API Contracts` → `POST /reports/topics` (per `linha-de-base/TD-04`)
4. Conferir os arquivos esperados com uma segunda captura feita depois de `POST /admin/reset`; em seguida, provar a detecção de mudança como na SI-01.5
5. Documentar em "Como rodar", no README, a subida do ambiente e o comando da suíte, com o do `uv` como alternativa rápida (per `linha-de-base/TD-02`)

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `POST /tickets/reply-suggestion` | Caracterização pela borda: 1 sucesso e 2 erros de entrada | `tests/characterization/test_reply_suggestion.py` |
| `POST /reports/topics` | Caracterização pela borda: 3 sucessos e 2 erros de entrada | `tests/characterization/test_topics_report.py` |

**Dependencies:** SI-01.5 — regra de comparação

**Acceptance criteria:**

- `POST /tickets/reply-suggestion` com o ticket `TK-00042` retorna `200` com o texto completo gravado em `expected/`
- `POST /reports/topics` de 2026-08-18 a 2026-08-18 retorna `200` com `total_tickets: 157` e a lista de temas gravada
- `POST /reports/topics` de 2026-07-31 a 2026-08-01 retorna `200` com `total_tickets: 137`, e o de 2026-07-01 a 2026-07-02 retorna `200` com `total_tickets: 0` e `topics: []`
- `POST /reports/topics` com `start` maior que `end` retorna `422` com `detail: "A data inicial é posterior à data final"`, e sem `end` retorna `422` com `missing` em `["body", "end"]`
- O comando documentado no README executa os 16 casos e termina com código 0, duas vezes seguidas

---

### SI-01.7 — Marcar a tag `v1-coupled` (parada humana)

**Description:** Fixa no git o ponto de partida: a aplicação como recebida, mais a suíte. A execução para aqui até o usuário aprovar.

**Technical actions:**

1. Conferir que `git diff upstream/main -- app provider-fake edge data` está vazio e que `git status --short -- app` não lista arquivos
2. Subir o ambiente do zero com `docker compose up -d --build --wait` e rodar a suíte com o comando do README
3. Mostrar as evidências ao usuário e pedir aprovação para o commit e para a tag anotada `v1-coupled`
4. Depois da aprovação, criar o commit e a tag; publicar em `origin` só com aprovação específica, e nunca em `upstream`

**Tests:** _(empty — marco do git; a suíte completa é executada na ação 2)_

**Dependencies:** SI-01.3 e SI-01.6 — diagnóstico, comparação e suíte concluídos

**Acceptance criteria:**

- `git diff upstream/main v1-coupled -- app` não mostra diferença
- `git ls-tree -r --name-only v1-coupled -- tests/characterization` lista a suíte completa
- A suíte termina com código 0 contra o ambiente construído a partir do commit da tag
- A tag só existe depois da aprovação explícita do usuário

---

### SI-01.8 — Calcular a métrica de acoplamento

**Description:** Script que aplica a régua do requisito 3 a qualquer checkout e grava o CSV, usado como juiz nas três fases.

**Technical actions:**

1. Criar `metrics/coupling.py`, só com a biblioteca padrão, que recebe o caminho da pasta do pacote e `--name`, e lista os componentes: cada `.py`, com subpastas em nome pontuado, exceto `__init__.py`
2. Resolver os imports com `ast` segundo a tabela de regras de `linha-de-base/TD-05`: relativos, absolutos, de subpasta e dentro de função; vários imports do mesmo componente contam uma vez, e os externos não contam
3. Avisar no `stderr`, com arquivo e linha, quando um import resolver para um `__init__.py`, sem contar a dependência (per `linha-de-base/TD-06`)
4. Calcular Ca, Ce, I, A e D, com A pela herança direta de `Protocol` ou `ABC` e arredondamento só na gravação, e gravar `metrics/results/<name>.csv` com o cabeçalho `component,ca,ce,i,a,d`, em ordem alfabética (per `linha-de-base/TD-05`)
5. Criar `metrics/CLAUDE.md` com o comando do script e o dos testes, `python3 -m unittest discover -s metrics/tests`

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| Componentes e resolução de imports | Unit, com pacotes temporários: relativo, relativo acima, absoluto, subpasta, dentro de função, repetido, externo e `__init__.py` com aviso | `metrics/tests/test_imports.py` |
| Cálculo e CSV | Unit: `Protocol`, `typing.Protocol`, `Protocol[T]`, `ABC`, `abc.ABC`, implementação concreta de uma porta, módulo sem classes, componente isolado, arredondamento e cabeçalho | `metrics/tests/test_metrics.py` |

**Dependencies:** SI-01.7 — o enunciado pede que o script nasça depois da tag

**Acceptance criteria:**

- `python3 metrics/coupling.py <caminho>/app/helpdesk --name <nome>` grava `metrics/results/<nome>.csv` com o cabeçalho exato `component,ca,ce,i,a,d`
- Um pacote com `adapters/gateway.py` que contém `from ..ports import Gateway` gera o componente `adapters.gateway`, com dependência para `ports`
- Um componente sem nenhum import de entrada ou saída tem `i` igual a `0.00`, e um módulo sem classes tem `a` igual a `0.00`
- Um import que passa por `__init__.py` não altera Ca nem Ce e gera um aviso com arquivo e linha
- Um caminho inexistente termina com código diferente de 0 e não grava arquivo

---

### SI-01.9 — Gerar o gráfico A × I

**Description:** Acrescenta ao mesmo comando o gráfico com a Main Sequence, sem dependência para instalar.

**Technical actions:**

1. Criar `metrics/chart.py`, que recebe os componentes medidos e devolve um SVG escrito com a biblioteca padrão (per `linha-de-base/TD-07`)
2. Desenhar os eixos I e A de 0 a 1 com rótulos, a reta A + I = 1 identificada como Main Sequence, a zona de dor (A < 0,5, I < 0,5 e D ≥ 0,5) e um ponto por componente
3. Juntar em um só rótulo os componentes que caem no mesmo ponto e escapar os nomes no XML
4. Fazer `metrics/coupling.py` gravar `metrics/results/<name>.svg` junto com o CSV, sem data nem outro valor que mude entre execuções

**Tests:**

| Artifact | Layer | Test file |
|----------|-------|-----------|
| `metrics/chart.py` | Unit: XML válido, Main Sequence presente, posição de pontos conhecidos, rótulo único para pontos iguais e saída idêntica para a mesma entrada | `metrics/tests/test_chart.py` |

**Dependencies:** SI-01.8 — valores calculados

**Acceptance criteria:**

- O comando da SI-01.8 grava também `metrics/results/<nome>.svg`, que abre em um navegador e mostra os eixos, a Main Sequence, a zona de dor e todos os componentes legíveis
- Componentes com os mesmos valores de I e A aparecem em um único ponto, com todos os nomes no rótulo
- Duas execuções sobre o mesmo código geram arquivos idênticos

---

### SI-01.10 — Medir e versionar a `v1-coupled`

**Description:** Produz a linha de base numérica a partir de um checkout da tag e documenta como reproduzi-la.

**Technical actions:**

1. Criar o checkout com `git worktree add ../v1 v1-coupled`, rodar `python3 metrics/coupling.py ../v1/app/helpdesk --name v1-coupled` e remover o worktree com `git worktree remove ../v1`
2. Comparar o CSV com a tabela da métrica em `docs/project-plan.md`; se houver diferença, descobrir qual dos dois está errado antes de versionar
3. Versionar `metrics/results/v1-coupled.csv` e `metrics/results/v1-coupled.svg` (per `linha-de-base/TD-07`)
4. Documentar em "Como rodar", no README, a medição de uma tag, com um comando equivalente em `python:3.12-slim` para quem só tem Docker, e o `metrics/compare_models.py`

**Tests:** _(empty — medição; a lógica é coberta pelos testes das SI-01.8 e SI-01.9)_

**Dependencies:** SI-01.7 — tag existente; SI-01.9 — CSV e gráfico no mesmo comando

**Acceptance criteria:**

- O CSV tem 9 componentes; `config` com Ca 6, Ce 0 e D 1,00; `schemas` com Ca 5, Ce 0 e D 1,00; `llm` com Ca 4, Ce 1, I 0,20 e D 0,80
- `tickets` tem I 0,50 e D 0,50; `classification`, `extraction` e `suggestion` têm I 0,75 e D 0,25; `report` tem I 0,80 e D 0,20; `main` tem I 1,00 e D 0,00
- Repetir os comandos do README sobre um novo checkout da tag deixa `git diff -- metrics/results` vazio
- O comando com Docker gera o mesmo CSV e o mesmo SVG
- A medição não emite aviso de import por `__init__.py`

---

## Technical Specifications

### API Contracts

Contrato observado na v1 pela borda (`http://localhost:8000`). Esta fase não cria nem altera endpoint: a suíte fixa estes valores. Todas as rotas recebem `Content-Type: application/json`.

Regra de comparação *(per linha-de-base/TD-03)*: status e corpo JSON inteiro nos sucessos e no período invertido; status e a lista exata de `type` e `loc` nos 422 do pydantic, sem `msg`, `ctx` e `input`.

#### POST /tickets/classification (SI-01.5)

**Request body:**
- ticket_id: string, required — mínimo 1 caractere
- text: string, required — mínimo 1 caractere

**Response 200:**
- ticket_id: string
- category: string — `delivery`, `payment`, `exchange_return`, `product_defect` ou `other`
- priority: string — `low`, `medium` ou `high`

**Casos fixados:**

| Entrada | Status | Corpo |
|---|---|---|
| `{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}` | 200 | `{"ticket_id": "TK-00042", "category": "delivery", "priority": "high"}` |
| `text` vazio | 422 | `string_too_short` em `["body", "text"]` |
| sem `ticket_id` | 422 | `missing` em `["body", "ticket_id"]` |

---

#### POST /tickets/reply-suggestion (SI-01.6)

**Request body:** igual ao de `/tickets/classification`.

**Response 200:**
- ticket_id: string
- suggestion: string

**Casos fixados:**

| Entrada | Status | Corpo |
|---|---|---|
| o mesmo ticket `TK-00042` | 200 | corpo inteiro, guardado em arquivo de valor esperado; cerca de 16 s |
| `text` vazio | 422 | `string_too_short` em `["body", "text"]` |
| sem `ticket_id` | 422 | `missing` em `["body", "ticket_id"]` |

---

#### POST /tickets/extraction (SI-01.5)

**Request body:** igual ao de `/tickets/classification`.

**Response 200:**
- ticket_id: string
- order_number: string ou null — `#` seguido de 6 dígitos
- product: string ou null

**Casos fixados:**

| Entrada (`text`) | Status | Corpo, além do `ticket_id` |
|---|---|---|
| `Meu pedido #481516 não chegou e já passou do prazo, urgente` | 200 | `"order_number": "#481516", "product": null` |
| `Tenho aqui a nota fiscal 530720. O mouse sem fio veio quebrado na caixa, pedido #605065.` | 200 | `"order_number": "#605065", "product": "mouse sem fio"` |
| `Vocês têm loja física?` | 200 | `"order_number": null, "product": null` |
| `text` vazio | 422 | `string_too_short` em `["body", "text"]` |
| sem `ticket_id` | 422 | `missing` em `["body", "ticket_id"]` |

---

#### POST /reports/topics (SI-01.6)

**Request body:**
- start: date (`YYYY-MM-DD`), required
- end: date (`YYYY-MM-DD`), required — não pode ser anterior a `start`

**Response 200:**
- start: date
- end: date
- total_tickets: integer
- topics: lista de `{topic: string, count: integer, examples: string[]}` — até 3 exemplos; ordem por `count` decrescente e, no empate, por `topic`

**Casos fixados** *(per linha-de-base/TD-04)*:

| Período | Status | Corpo |
|---|---|---|
| 2026-08-18 a 2026-08-18 | 200 | corpo inteiro em arquivo de valor esperado; `total_tickets` 157, 2 lotes, cerca de 13 s |
| 2026-07-31 a 2026-08-01 | 200 | corpo inteiro em arquivo de valor esperado; `total_tickets` 137, 1 lote, cerca de 10 s |
| 2026-07-01 a 2026-07-02 | 200 | `{"start": "2026-07-01", "end": "2026-07-02", "total_tickets": 0, "topics": []}` |
| 2026-08-02 a 2026-08-01 | 422 | `{"detail": "A data inicial é posterior à data final"}` |
| sem `end` | 422 | `missing` em `["body", "end"]` |

O mês inteiro não entra na suíte: a borda devolve 504 em 30 s, e isso é registrado no diagnóstico.

### Error Catalog

A v1 não tem campo de código de erro. O formato é o do FastAPI: `detail` com texto quando a aplicação escreve o erro, ou com lista quando o pydantic valida a entrada.

| Formato de `detail` | HTTP | Trigger | Na suíte |
|---|---|---|---|
| lista com `type`, `loc`, `msg`, `input` e, às vezes, `ctx` | 422 | campo ausente, texto vazio ou data inválida | sim, só `type` e `loc` |
| `"A data inicial é posterior à data final"` | 422 | `start` maior que `end` em `/reports/topics` | sim, corpo inteiro |
| `"Número de pedido em formato inválido"` | 502 | pedido devolvido pelo modelo fora de `#` + 6 dígitos | não; o provider simulado não o produz nos casos usados |
| não se aplica: corpo `Internal Server Error` em texto | 500 | provider com falha, depois de 3 tentativas do SDK | não; registrado no diagnóstico |
| não se aplica: página de erro do nginx | 504 | 30 s sem nenhum byte da aplicação (`edge/nginx.conf`) | não; registrado no diagnóstico |

---

## Dependency Map

```
SI-01.1 (root)
└── SI-01.2 — depends on SI-01.1 (a seção do README precisa existir)
    ├── SI-01.3 — depends on SI-01.2 (a comparação apaga os registros do diagnóstico)
    └── SI-01.4 — depends on SI-01.2 (app/ de volta ao estado do repositório base)
        └── SI-01.5 — depends on SI-01.4 (cliente e forma de execução)
            └── SI-01.6 — depends on SI-01.5 (regra de comparação)
                └── SI-01.7 — depends on SI-01.3 + SI-01.6 (parada humana: tag v1-coupled)
                    └── SI-01.8 — depends on SI-01.7 (o script nasce depois da tag)
                        └── SI-01.9 — depends on SI-01.8 (valores calculados)
                            └── SI-01.10 — depends on SI-01.7 + SI-01.9 (medição da tag)
```

---

## Deliverables

- [ ] SI-01.1 — Registrar as dores do relatório e da sugestão
- [ ] SI-01.2 — Registrar as dores da queda de provider e da troca de modelo
- [ ] SI-01.3 — Comparar large e mini nas quatro tarefas
- [ ] SI-01.4 — Preparar a execução da suíte de caracterização
- [ ] SI-01.5 — Fixar classificação e extração
- [ ] SI-01.6 — Fixar sugestão e relatório
- [ ] SI-01.7 — Marcar a tag `v1-coupled` (parada humana)
- [ ] SI-01.8 — Calcular a métrica de acoplamento
- [ ] SI-01.9 — Gerar o gráfico A × I
- [ ] SI-01.10 — Medir e versionar a `v1-coupled`

**Full test suites:**

- [ ] Suíte de caracterização passa, com o compose principal no ar (`docker compose -f tests/characterization/compose.yaml run --rm characterization`)
- [ ] Testes do script de métrica passam (`python3 -m unittest discover -s metrics/tests`)
- [ ] `app/` continua idêntico ao repositório base (`git diff upstream/main -- app` vazio)
