---
kind: phase
name: phase-01-linha-de-base
sources_mtime:
  docs/project-plan.md: "2026-12-29T18:14:51+0100"
  docs/decisions/technical-decisions-linha-de-base.md: "2026-12-30T02:50:10+0100"
  docs/phases/phase-01-linha-de-base/library-refs.md: "2026-12-30T02:51:13+0100"
---

# phase-01-linha-de-base — Context

## Scope

**Phase name:** Diagnóstico e linha de base

**Capabilities** (literal, `docs/project-plan.md`):

- Diagnóstico das quatro dores do cenário reproduzido pela borda, cada uma com comando, resultado observado e trecho de código que a causa
- Comparação das quatro tarefas nos modelos large e mini, registrada como evidência para a política de fallback
- Suíte de caracterização em `tests/characterization/` que fixa o corpo das respostas das quatro features pela API HTTP, com ao menos um erro de entrada por feature e um único comando de execução
- Script em `metrics/` que recebe o caminho do código, aplica a régua do requisito 3 e grava o CSV e o gráfico A × I com a Main Sequence
- Medição da `v1-coupled` versionada e reproduzível a partir de um checkout da tag

**Out of scope:** qualquer mudança em `app/` e o gateway. A demonstração da troca de modelo altera `app/` temporariamente e é desfeita antes da tag.

**Deliverables:** seção "Diagnóstico da v1" do README, suíte passando, tag `v1-coupled` com `app/` idêntico ao repositório base, `metrics/results/v1-coupled.csv` e gráfico.

**Affected subprojects:**

- `tests` — no specific note
- `metrics` — no specific note

**Deferred subprojects:** _None._

**Sequencing notes:** Entender, fixar e medir a aplicação recebida, sem alterar `app/`. Ordem: diagnóstico, caracterização, tag `v1-coupled`, script de métrica, medição da tag.

**Neighbors (for boundary detection only):**

- **Phase 00:** _No phase 00 defined._
- **Phase 02:** Refatoração atrás do gateway — Inverter a dependência dos providers mantendo o comportamento externo.

## Decisions Index

| Ref | Source | Scope | Topic | Status | Decision | Libraries |
|-----|--------|-------|-------|--------|----------|-----------|
| linha-de-base/TD-01 | phase | Backend | Biblioteca da suíte de caracterização | decided | A — pytest + httpx | pytest, httpx |
| linha-de-base/TD-02 | phase | Repo-wide | Forma de execução da suíte | decided | A — Compose próprio da suíte | — |
| linha-de-base/TD-03 | phase | Backend | O que fixar do corpo das respostas | decided | B — Igualdade total no que a aplicação escreve; `type` e `loc` no que o pydantic escreve | — |
| linha-de-base/TD-04 | phase | Backend | Períodos da F3 na suíte | decided | B — Um dia de dois lotes, mais um intervalo curto e um vazio | — |
| linha-de-base/TD-05 | phase | Backend | Análise dos imports | decided | A — `ast` da biblioteca padrão, com resolvedor próprio | — |
| linha-de-base/TD-06 | phase | Backend | Dependência que passa por `__init__.py` | decided | A — Não contar e avisar | — |
| linha-de-base/TD-07 | phase | Backend | Geração do gráfico A × I | decided | A — SVG escrito com a biblioteca padrão | — |
| linha-de-base/TD-08 | phase | Repo-wide | Execução e registro da evidência do diagnóstico e da… | decided | B — Dores com comandos manuais; comparação com script versionado | — |

_Source files:_

- linha-de-base — `docs/decisions/technical-decisions-linha-de-base.md` (scope_type: phase, related_phases: [1])

## Capability Coverage

| Capability (from project-plan.md) | Covered by |
|-----------------------------------|------------|
| Diagnóstico das quatro dores do cenário reproduzido pela borda, cada uma com comando, resultado observado e trecho de código que a causa | linha-de-base/TD-08 |
| Comparação das quatro tarefas nos modelos large e mini, registrada como evidência para a política de fallback | linha-de-base/TD-08 |
| Suíte de caracterização em `tests/characterization/` que fixa o corpo das respostas das quatro features pela API HTTP, com ao menos um erro de entrada por feature e um único comando de execução | linha-de-base/TD-01, linha-de-base/TD-02, linha-de-base/TD-03, linha-de-base/TD-04 |
| Script em `metrics/` que recebe o caminho do código, aplica a régua do requisito 3 e grava o CSV e o gráfico A × I com a Main Sequence | linha-de-base/TD-05, linha-de-base/TD-06, linha-de-base/TD-07 |
| Medição da `v1-coupled` versionada e reproduzível a partir de um checkout da tag | linha-de-base/TD-07 |

## Decisions Detail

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

## Inherited Decisions Detail

_No inherited TD details._

## Inherited Conventions

_None. Phase 01 is the first phase._

## Inherited Deferred Capabilities

_No inherited deferred capabilities._

## UI Inventory

_No screen inventory — UI↔API sync deferred. Run /screen-inventory 1 and then rerun /plan-context 1 to activate UI checks._

## Non-UI / Deferred Capabilities

_None._

## Testing Requirements

### tests

_No testing guide available — layer requirements deferred to implementation._

### metrics

_No testing guide available — layer requirements deferred to implementation._
