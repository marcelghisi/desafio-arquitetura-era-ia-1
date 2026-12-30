---
kind: phase
name: phase-02-gateway-e-refatoracao
sources_mtime:
  docs/project-plan.md: "2026-12-30T17:42:04+0100"
  docs/decisions/technical-decisions-gateway-e-refatoracao.md: "2026-12-30T22:02:06+0100"
  docs/phases/phase-01-linha-de-base/context.md: "2026-12-30T17:42:04+0100"
  docs/phases/phase-02-gateway-e-refatoracao/library-refs.md: "2026-12-30T22:02:35+0100"
---

# phase-02-gateway-e-refatoracao — Context

## Scope

**Phase name:** Refatoração atrás do gateway

**Capabilities** (literal, `docs/project-plan.md`):

- Plano em `docs/refactoring-plan.md` com componentes-alvo, estratégia de cada um, critério de pronto pela métrica e registro do handoff para o agente
- Gateway mínimo no compose com capacidades lógicas, um modelo large por trás de cada uma, e as chaves dos providers somente nele
- Piloto em um único componente com medição antes e depois, seguido de ao menos uma revisão justificada do plano
- Features dependentes de uma abstração, com a chamada ao gateway em um único componente que só o ponto de composição conhece
- Comportamento externo preservado, com a mesma suíte de caracterização da `v1-coupled` passando sem alteração
- Medição da `v2-decoupled` versionada

**Out of scope:** mudança de modo de execução, orçamento, limite de requisições e política de fallback, que entram na fase 03.

**Deliverables:** `docs/refactoring-plan.md`, `gateway/`, tag `v2-decoupled`, `metrics/results/v2-decoupled.csv` e gráfico.

**Affected subprojects:**

- `app` — no specific note
- `gateway` — no specific note

**Deferred subprojects:** _None._

**Sequencing notes:** Inverter a dependência dos providers mantendo o comportamento externo. Ordem: plano, gateway mínimo, piloto em um componente, medição e revisão do plano, escala, medição, tag `v2-decoupled`.

**Neighbors (for boundary detection only):**

- **Phase 01:** Entender, fixar e medir a aplicação recebida, sem alterar `app/`.
- **Phase 03:** Governança e resiliência no gateway, modo de execução por feature, documentação e verificação final.

## Decisions Index

| Ref | Source | Scope | Topic | Status | Decision | Libraries |
|-----|--------|-------|-------|--------|----------|-----------|
| gateway-e-refatoracao/TD-01 | phase | Repo-wide | Ferramenta e versão do AI Gateway | decided | A — LiteLLM Proxy `v1.108.36` | litellm |
| gateway-e-refatoracao/TD-02 | phase | Repo-wide | Capacidades lógicas e mapeamento para os modelos físicos | decided | A — Uma capacidade por feature, com os providers da v1 | — |
| gateway-e-refatoracao/TD-03 | phase | Backend | Abstração, adaptador e destino de `config`, `schemas` e `llm` | decided | A — Um módulo de portas, com `config`, `schemas` e `llm` dissolvidos | — |
| gateway-e-refatoracao/TD-04 | phase | Backend | Protocolo, cliente e local dos retries | decided | A — SDK da OpenAI para tudo, com 2 retries só no gateway | openai |
| gateway-e-refatoracao/TD-05 | phase | Repo-wide | Chave da aplicação e banco do gateway | decided | A — Postgres e um job que cria a chave | — |
| gateway-e-refatoracao/TD-06 | phase | Backend | Piloto, ordem da migração e critério de pronto | decided | A — `classification` | — |
|     └─ Last revision: 2026-12-30 — O critério de pronto passa a incluir a conferência em `/admin/calls`, para… | | | | | | |
| gateway-e-refatoracao/TD-07 | phase | Repo-wide | Aceite do trabalho do agente e registro da evidência | decided | A — Verificação a cada componente migrado | — |

_Source files:_

- gateway-e-refatoracao — `docs/decisions/technical-decisions-gateway-e-refatoracao.md` (scope_type: phase, related_phases: [2])

## Capability Coverage

| Capability (from project-plan.md) | Covered by |
|-----------------------------------|------------|
| Plano em `docs/refactoring-plan.md` com componentes-alvo, estratégia de cada um, critério de pronto pela métrica e registro do handoff para o agente | gateway-e-refatoracao/TD-06, gateway-e-refatoracao/TD-07 |
| Gateway mínimo no compose com capacidades lógicas, um modelo large por trás de cada uma, e as chaves dos providers somente nele | gateway-e-refatoracao/TD-01, gateway-e-refatoracao/TD-02, gateway-e-refatoracao/TD-05 |
| Piloto em um único componente com medição antes e depois, seguido de ao menos uma revisão justificada do plano | gateway-e-refatoracao/TD-06 |
| Features dependentes de uma abstração, com a chamada ao gateway em um único componente que só o ponto de composição conhece | gateway-e-refatoracao/TD-03, gateway-e-refatoracao/TD-04 |
| Comportamento externo preservado, com a mesma suíte de caracterização da `v1-coupled` passando sem alteração | gateway-e-refatoracao/TD-07 |
| Medição da `v2-decoupled` versionada | gateway-e-refatoracao/TD-07 |

## Decisions Detail

### gateway-e-refatoracao/TD-01

**Recommendation:** é a única das duas testadas que sobe sem depender de um site externo, restrição explícita do enunciado. O custo é o Postgres, tratado na TD-05. Vale definir `LITELLM_LOCAL_MODEL_COST_MAP=True` para nem tentar o download da tabela de preços.
**Libraries:** litellm

### gateway-e-refatoracao/TD-02

**Recommendation:** a evidência large/mini mostra que a decisão de fallback muda por feature. Manter os providers da v1 limita a mudança desta fase ao caminho da chamada. Cada feature guarda o nome da própria capacidade.
**Libraries:** —

### gateway-e-refatoracao/TD-03

**Recommendation:** cumpre a regra sem exceções. O limite de I = 0,50 vira regra escrita no `CLAUDE.md` de `app/`: só `main` importa features, `tickets` e `gateway`.
**Libraries:** —

### gateway-e-refatoracao/TD-04

**Recommendation:** preserva o número de tentativas e já deixa a resiliência onde a fase 03 vai configurá-la. O timeout explícito continua na fase 03. O pacote `anthropic` sai do `requirements.txt`.
**Libraries:** openai

### gateway-e-refatoracao/TD-05

**Recommendation:** a fase 03 exige orçamento, e orçamento exige o banco. Adiar só faria a troca de chave acontecer depois da tag. `app` recebe apenas `GATEWAY_BASE_URL` e `GATEWAY_API_KEY`, por `environment`, sem `env_file`. O `.env.example` ganha `LITELLM_MASTER_KEY`, `GATEWAY_API_KEY` e `GATEWAY_DB_PASSWORD`.
**Libraries:** —

### gateway-e-refatoracao/TD-06

**Recommendation:** tem o ciclo mais curto. O risco do formato da Anthropic já caiu, porque a suíte passou no protótipo. Critério de pronto: nenhum componente na zona de dor, só `main` importando `gateway`, e 16 de 16 na suíte. No protótipo, `config` e `schemas` continuaram com D 1,00 depois do piloto. É preciso medir de novo no piloto real; se o resultado se repetir, ele sustenta uma revisão: de "reduzir quem depende deles" para "dissolvê-los".
**Libraries:** —

**Revisions:**
- 2026-12-30 — O critério de pronto passa a incluir a conferência em `/admin/calls`, para cada feature migrada: o modelo large e, com o provider em `error_500`, 3 tentativas. Rationale: a suíte não detecta nem um mini na F1 e na F3, nem um número diferente de tentativas.

### gateway-e-refatoracao/TD-07

**Recommendation:** é o ciclo que o enunciado descreve, sem código novo. As medições intermediárias ficam como tabela no plano, e `metrics/results/` guarda só as três oficiais. A da `v2-decoupled` sai de um checkout do commit candidato, antes da tag, para entrar no commit que recebe a tag.
**Libraries:** —

## Inherited Decisions Detail

### linha-de-base/TD-01

**Recommendation:** segue o padrão que o repositório base já usa e atende também à fase 03, ao custo de duas dependências fixadas.
**Libraries:** pytest, httpx

### linha-de-base/TD-02

**Recommendation:** só depende do que o enunciado já exige e não cria serviço a justificar. O comando da Option C pode constar no README como alternativa rápida.
**Libraries:** —

### linha-de-base/TD-03

**Recommendation:** mantém o rigor onde a aplicação decide e evita um falso alarme que não poderia ser corrigido entre as tags.

Casos que a suíte precisa ter para essa regra valer:

- **F4 com nota fiscal e pedido no mesmo texto**, com produto citado. É o caso em que o mini erra (`#530720` em vez de `#605065`).
- **F4 sem pedido nem produto**, para fixar os dois `null`.
- **F2 com o texto completo**, guardado em arquivo de valor esperado por ter cerca de 2.400 caracteres.
- **Falha de provider fica fora da suíte.** O requisito pede erro de entrada; a falha é registrada no diagnóstico e muda de propósito na fase 03.

Limite conhecido: a suíte não detecta um mini na F1 nem na F3, porque a saída é idêntica. Isso se confere em `/admin/calls`.

**Libraries:** —

### linha-de-base/TD-04

**Recommendation:** cobre a junção dos lotes com folga para o gateway da fase 02. O mês inteiro fica no diagnóstico, onde o 504 é o resultado esperado. O cliente da suíte deve esperar mais de 30 s, para que um corte apareça como 504 e não como timeout do teste.
**Libraries:** —

### linha-de-base/TD-05

**Recommendation:** o `ast` já é necessário para A, e a resolução restante é pequena e testável. O grimp serve para conferência pontual, sem virar dependência.

Regras de resolução, com `helpdesk` como nome da pasta recebida:

| Forma | Exemplo | Resolve para |
|---|---|---|
| Relativo ao pacote | `from . import config, llm` | `config` e `llm` |
| Relativo a módulo | `from .schemas import X` | `schemas` |
| Relativo acima | `from ..ports import Gateway`, em `adapters/gateway.py` | `ports`; cada ponto além do primeiro sobe um nível |
| Absoluto | `from helpdesk import config`, `import helpdesk.config` | `config` |
| Subpasta | `from .domain import types` | `domain.types`, se existir; senão, o módulo `domain` |
| Externo ou padrão | `import json`, `from openai import OpenAI` | não conta |

- Vários imports do mesmo componente contam uma vez. Import dentro de função também conta.
- A conta só a herança direta de `Protocol` ou `ABC`, inclusive `typing.Protocol`, `abc.ABC` e `Protocol[T]`. Quem implementa a porta é concreto.
- D é calculado com A e I sem arredondar; o arredondamento ocorre só na gravação.

**Libraries:** —

### linha-de-base/TD-06

**Recommendation:** preserva a comparação com a medição do avaliador e não deixa a lacuna passar despercebida. A convenção que a acompanha é manter os `__init__.py` de `app/helpdesk/` vazios, como já é hoje.
**Libraries:** —

### linha-de-base/TD-07

**Recommendation:** com a TD-05 também sem dependências, o avaliador reproduz CSV e gráfico com um comando e sem instalação. O custo é escrever o desenho à mão.
**Libraries:** —

### linha-de-base/TD-08

**Recommendation:** a política de fallback depende de proporções, que uma amostra não dá, e a comparação completa custa cerca de 1 minuto. O diagnóstico continua como comandos que o avaliador pode copiar. Na `suggest` bastam 50 tickets: o que importa ali é o tamanho e o tipo do texto, e comparar os 5.000 por HTTP levaria mais tempo sem mudar a conclusão.
**Libraries:** —

## Inherited Conventions

_None. No prior phase has a Conventions to Match section._

## Inherited Deferred Capabilities

_No inherited deferred capabilities._

## UI Inventory

_No screen inventory — UI↔API sync deferred. Run /screen-inventory 2 and then rerun /plan-context 2 to activate UI checks._

## Non-UI / Deferred Capabilities

_None._

## Testing Requirements

### app

_No testing guide available — layer requirements deferred to implementation._

### gateway

_No testing guide available — layer requirements deferred to implementation._
