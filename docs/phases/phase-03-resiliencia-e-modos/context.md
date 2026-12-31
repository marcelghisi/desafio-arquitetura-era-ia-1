---
kind: phase
name: phase-03-resiliencia-e-modos
sources_mtime:
  docs/project-plan.md: "2026-12-30T17:42:04+0100"
  docs/decisions/technical-decisions-resiliencia-e-modos.md: "2026-12-31T04:00:28+0100"
  docs/phases/phase-03-resiliencia-e-modos/library-refs.md: "2026-12-31T04:00:28+0100"
  docs/decisions/technical-decisions-gateway-e-refatoracao.md: "2026-12-31T03:18:57+0100"
  docs/phases/phase-01-linha-de-base/context.md: "2026-12-30T17:42:04+0100"
  docs/phases/phase-02-gateway-e-refatoracao/context.md: "2026-12-31T02:20:33+0100"
---

# phase-03-resiliencia-e-modos — Context

## Scope

**Phase name:** Resiliência, modos de execução e entrega

**Capabilities** (literal, `docs/project-plan.md`):

- Timeout explícito, retry limitado com backoff e fallback técnico em outro provider para toda capacidade, com o máximo de tentativas por destino declarado
- Política de modelo fraco decidida por feature, com a evidência observada no provider simulado
- Governança com uma chave com orçamento e outra com limite de requisições, criadas sem passo manual, e recusa antes de chegar ao provider
- Classificação e extração com prazo total de até 15 s quando o provider trava, e classificação em até 3 s no modo normal
- Sugestão com o primeiro trecho em até 1,5 s e falha no meio da geração entregue como evento de erro
- Relatório do mês aceito em até 1 s, acompanhado por status e concluído com os 5.000 tickets, ou em estado de falha com motivo em até 60 s
- Troca do modelo físico de uma capacidade alterando só a configuração do gateway e reiniciando só o gateway
- Testes da versão final para o contrato novo e medição da `main` sem componente na zona de dor fora das exceções declaradas
- ADRs mínimos do requisito 7, cobrindo os níveis corporativa, solução e software
- README com todas as seções obrigatórias e fluxo do avaliador conferido em um clone limpo

**Out of scope:** cache, RAG, observabilidade além de logs, evals, segurança de prompt, autenticação, frontend, nuvem, circuit breaker, deduplicação de relatórios, sobrevivência de tarefas a reinício e cancelamento da geração no provider.

**Deliverables:** versão final na `main`, `docs/adr/`, README, `metrics/results/main.csv` e gráfico, todos os critérios de aceite conferidos com evidência.

**Affected subprojects:**

- `app`
- `gateway`
- `tests`

**Deferred subprojects:** _None._

**Sequencing notes:** Governança e resiliência no gateway, modo de execução por feature, documentação e verificação final. Ordem: resiliência, governança, F1 e F4, F2, F3, testes do contrato novo, medição, ADRs, README, clone limpo.

**Neighbors (for boundary detection only):**

- **Phase 02:** Refatoração atrás do gateway — Inverter a dependência dos providers mantendo o comportamento externo.
- **Phase 04:** _No phase 04 defined._

## Decisions Index

| Ref | Source | Scope | Topic | Status | Decision | Libraries |
|-----|--------|-------|-------|--------|----------|-----------|
| resiliencia-e-modos/TD-01 | phase | Repo-wide | Onde moram retry e fallback, e tentativas por destino | decided | A — Tudo no gateway, com 1 retry | litellm |
| resiliencia-e-modos/TD-02 | phase | Backend | Tempo limite por tentativa e prazo total por feature | decided | A — Limite por tentativa no gateway e prazo total na aplicação | litellm, openai |
| resiliencia-e-modos/TD-03 | phase | Repo-wide | Modelo fraco quando não há nenhum large | decided | A — Mini na F1, na F2 e na F3; falha explícita na F4 | — |
| resiliencia-e-modos/TD-04 | phase | Backend | Modo de execução de cada feature | decided | A — F1 e F4 síncronas, F2 em streaming, F3 assíncrona | — |
| resiliencia-e-modos/TD-05 | phase | Backend | Execução do relatório: estado, lotes e prazo total | decided | A — No processo da aplicação, 17 lotes simultâneos e prazo de 55 s | openai |
| resiliencia-e-modos/TD-06 | phase | Backend | Falha da sugestão antes e durante o streaming | decided | A — 503 antes do primeiro trecho, evento `error` depois | openai |
| resiliencia-e-modos/TD-07 | phase | Repo-wide | Chaves, orçamento, limite e roteiro de governança | decided | A — Limites na chave da aplicação e duas chaves de demonstração | litellm |
|     └─ Last revision: 2026-12-31 — O gateway declara o preço por token de cada modelo simulado, com os valores da… | | | | | | |
| resiliencia-e-modos/TD-08 | phase | Repo-wide | Testes da versão final | decided | A — Atualizar a caracterização e criar uma suíte de resiliência | — |
| resiliencia-e-modos/TD-09 | phase | Repo-wide | Providers aceitos e teto mensal de gasto com IA | decided | A — Dois providers aceitos e teto de US$ 100 por mês | — |

_Source files:_

- resiliencia-e-modos — `docs/decisions/technical-decisions-resiliencia-e-modos.md` (scope_type: phase)

## Capability Coverage

| Capability (from project-plan.md) | Covered by |
|-----------------------------------|------------|
| Timeout explícito, retry limitado com backoff e fallback técnico em outro provider para toda capacidade, com o máximo de tentativas por destino declarado | resiliencia-e-modos/TD-01, resiliencia-e-modos/TD-02 |
| Política de modelo fraco decidida por feature, com a evidência observada no provider simulado | resiliencia-e-modos/TD-03 |
| Governança com uma chave com orçamento e outra com limite de requisições, criadas sem passo manual, e recusa antes de chegar ao provider | resiliencia-e-modos/TD-07 |
| Classificação e extração com prazo total de até 15 s quando o provider trava, e classificação em até 3 s no modo normal | resiliencia-e-modos/TD-02, resiliencia-e-modos/TD-04 |
| Sugestão com o primeiro trecho em até 1,5 s e falha no meio da geração entregue como evento de erro | resiliencia-e-modos/TD-02, resiliencia-e-modos/TD-04, resiliencia-e-modos/TD-06 |
| Relatório do mês aceito em até 1 s, acompanhado por status e concluído com os 5.000 tickets, ou em estado de falha com motivo em até 60 s | resiliencia-e-modos/TD-04, resiliencia-e-modos/TD-05 |
| Troca do modelo físico de uma capacidade alterando só a configuração do gateway e reiniciando só o gateway | resiliencia-e-modos/TD-01 |
| Testes da versão final para o contrato novo e medição da `main` sem componente na zona de dor fora das exceções declaradas | resiliencia-e-modos/TD-08 |
| ADRs mínimos do requisito 7, cobrindo os níveis corporativa, solução e software | resiliencia-e-modos/TD-09 |
| README com todas as seções obrigatórias e fluxo do avaliador conferido em um clone limpo | resiliencia-e-modos/TD-08 |

## Decisions Detail

### resiliencia-e-modos/TD-01

**Recommendation:** é a que cabe em 15 s com três destinos. O retry continua em um só lugar, como na TD-04 da fase 02, que recebe uma revisão do número de 2 para 1. A chave da aplicação precisa listar também os destinos de fallback; sem isso, o gateway os pula, e só o log avisa.
**Libraries:** litellm

### resiliencia-e-modos/TD-02

**Recommendation:** só ela garante ao mesmo tempo o fallback e o limite. O caso normal cabe com folga nos 3 s por tentativa: o large leva até 1,23 s na F1 e na F4. Quando o prazo da aplicação vence, a resposta é 503 com o motivo.
**Libraries:** litellm, openai

### resiliencia-e-modos/TD-03

**Recommendation:** segue quem consome a resposta. Na F2 há uma pessoa revisando; na F4, não, e o erro custa frete e estoque. A F1 usa o `gpt-fake-mini`; a F2 e a F3, o `claude-fake-mini`. O provider é simulado, então a igualdade na F1 e na F3 vale para este ambiente e teria de ser medida de novo com modelos reais.
**Libraries:** —

### resiliencia-e-modos/TD-04

**Recommendation:** é a única em que cada modo responde às três perguntas sem estado desnecessário. Atende aos limites medidos: F1 em 1,2 s e o primeiro trecho da F2 em até 1,2 s.
**Libraries:** —

### resiliencia-e-modos/TD-05

**Recommendation:** cumpre o prazo com o primário fora do ar e mantém um teto de carga. O protocolo de `ports` passa a ser assíncrono, porque só assim o prazo interrompe as chamadas da aplicação. Desistir não cancela o que já está no provider: até 17 chamadas em andamento ainda são cobradas, o que o ADR deve dizer.
**Libraries:** openai

### resiliencia-e-modos/TD-06

**Recommendation:** deixa cada falha no lugar em que o HTTP consegue expressá-la. A espera cabe nos 30 s da borda, com o prazo de 20 s da TD-02. O texto já recebido permanece na tela, e o evento usa o formato do enunciado, com `ticket_id` e `message`, sem repassar a mensagem interna do gateway.
**Libraries:** openai

### resiliencia-e-modos/TD-07

**Recommendation:** é a única que limita o gasto real com o mesmo mecanismo da demonstração. Valores propostos: orçamento de US$ 0,0001 e limite de 2 por minuto nas chaves de demonstração, já testados. Na da aplicação, o teto da TD-09 e 600 requisições por minuto, bem acima das 34 a 68 chamadas de um relatório. No roteiro, o gasto é zerado com `spend: 0`, porque apagar e recriar a chave não funciona. Quem repetir o limite precisa esperar cerca de 1 minuto.
**Libraries:** litellm

**Revisions:**
- 2026-12-31 — Quando o gateway recusa a chave da aplicação, por orçamento ou por limite de requisições, a F1, a F2 e a F4 respondem 503 com motivo genérico, e a F3 termina em estado de falha com o motivo equivalente. A causa exata vai só para o log. Rationale: quem usa o helpdesk não tem como agir sobre o orçamento; quem opera encontra a causa no log.
- 2026-12-31 — O gateway declara o preço por token de cada modelo simulado, com os valores da tabela do `provider-fake`, os mesmos dos testes da pesquisa. Rationale: sem preço o gasto fica em zero e nada é recusado; outra tabela obrigaria a recalcular os US$ 0,0001 e os US$ 100.

### resiliencia-e-modos/TD-08

**Recommendation:** o fallback pulado em silêncio mostra que esse mecanismo precisa de teste automatizado. A medição da `main` repete o procedimento da `v2-decoupled`, e o clone limpo roda as duas suítes.
**Libraries:** —

### resiliencia-e-modos/TD-09

**Recommendation:** é a única coerente com o fallback automático e com um limite de gasto que funcione. O valor é seu: troque os US$ 100 pelo que fizer sentido para o cenário.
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

**Revisions:**
- 2026-12-31 — A partir da fase 03, o gateway passa de 2 para 1 retry e não repete depois de timeout. Rationale: com até três destinos por capacidade, 2 retries levaram a F1 a 21,1 s com tudo em `error_429`, acima do limite de 15 s (`resiliencia-e-modos/TD-01`).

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

## Inherited Conventions

_No inherited conventions._

## Inherited Deferred Capabilities

_No inherited deferred capabilities._

## UI Inventory

_No screen inventory — UI↔API sync deferred. Run /screen-inventory 3 and then rerun /plan-context 3 to activate UI checks._

## Non-UI / Deferred Capabilities

_None._

## Testing Requirements

### app

_No testing guide available — layer requirements deferred to implementation._

### gateway

_No testing guide available — layer requirements deferred to implementation._

### tests

_No testing guide available — layer requirements deferred to implementation._
