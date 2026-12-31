---
scope_type: phase
related_phases: [2]
status: decided
date: 2026-12-30
scope_description: "AI Gateway mínimo (ferramenta, capacidades, chave da aplicação, retries) e refatoração da aplicação para depender de uma abstração, com piloto, handoff e medição da v2-decoupled"
---

# Technical Decisions — Gateway e refatoração

_Subprojects in scope:_

- `gateway/` — a criar; configuração do gateway e criação da chave (TD-01, TD-02, TD-04, TD-05)
- `app/` — refatorado para depender de uma abstração (TD-02, TD-03, TD-04, TD-06)
- `tests/` — sem decisão: `tests/characterization/` fica idêntica à da `v1-coupled` e serve de juiz (TD-07)
- `metrics/` — sem decisão sobre o script, que não muda; os resultados são usados na TD-06 e na TD-07

Não há frontend.

## Evidência usada

Testes de 2026-12-30, em um laboratório descartável fora do repositório, com cópias de `provider-fake/`, `edge/` e `data/` e um protótipo da aplicação refatorada. Só no Docker Desktop para macOS (arm64); Linux não foi verificado.

| Verificação | LiteLLM `v1.108.36` + Postgres | Bifrost `v2.10.0` |
|---|---|---|
| `up -d --wait` com volume vazio, e depois a segunda subida | código 0 nas duas (20 s e 2 s) | código 0 nas duas |
| **Subida em rede sem internet, com volume vazio** | **código 0**, com a tabela de preços embutida | **código 1**: não alcança `getbifrost.ai` e encerra |
| Suíte de caracterização contra o protótipo | 16 de 16 | 16 de 16 |
| Chamadas em `/admin/calls` ao longo da suíte | 8 | 8 |
| Uma requisição com retries em 0 (sucesso, 500 e 429) | 1 chamada em cada caso | 1 chamada em cada caso |
| Troca do modelo físico, reiniciando só o gateway | modelo novo na chamada seguinte, `app` não reiniciou | idem |
| Chave inválida | 401, sem chegar ao provider | 401 |
| Orçamento estourado (fase 03) | 422, 1 de 5 chamadas chegou ao provider | 402, 1 de 5 |
| Limite de 2 requisições por minuto (fase 03) | 429, 2 de 5 chegaram | 429, 2 de 5 |
| Primeiro byte em streaming, de cerca de 17 s no total (fase 03) | 0,8 s | menos de 0,1 s |
| Memória do gateway | 867 MiB, mais 37 MiB do banco | 387 MiB |

- **Segurança do LiteLLM:** os [avisos oficiais](https://github.com/BerriAI/litellm/security/advisories) de 2026-12-18 incluem duas falhas críticas. As versões abaixo de `1.108.33` são afetadas por ao menos uma delas, o que inclui a `v1.102.1`, testada no README do `provider-fake`. A linha `1.108.x` recebeu a correção.
- **Job que cria a chave:** se nenhum serviço depender dele, `up --wait` devolve código 1, mesmo com o job terminando em 0. Com um serviço dependendo dele por `service_completed_successfully`, devolve 0.
- **Chave do LiteLLM:** precisa ter 16 caracteres ou mais; uma menor é recusada com 400.
- **Retries na v1:** com o provider em `error_500`, 3 chamadas em 1,4 s. Com `num_retries: 2` só no LiteLLM, também 3 chamadas, em cerca de 5 s.

Métrica do protótipo, com as funções de `metrics/coupling.py`:

| Componente | v1-coupled (I / D) | Só `classification` migrado (I / D) | Protótipo completo (I / D) |
|---|---|---|---|
| `config` | 0,00 / 1,00 **zona** | 0,00 / 1,00 **zona** | não existe |
| `schemas` | 0,00 / 1,00 **zona** | 0,00 / 1,00 **zona** | não existe |
| `llm` | 0,20 / 0,80 **zona** | 0,25 / 0,75 **zona** | não existe |
| `ports` | — | A 1,00, D 0,00 | A 1,00, D 0,00 (Ca 6) |
| `gateway` | — | 0,50 / 0,50 | 0,50 / 0,50 |
| `tickets` | 0,50 / 0,50 | 0,50 / 0,50 | 0,50 / 0,50 |
| `classification` | 0,75 / 0,25 | 0,67 / 0,33 | 0,50 / 0,50 |
| `suggestion`, `extraction` | 0,75 / 0,25 | 0,75 / 0,25 | 0,50 / 0,50 |
| `report` | 0,80 / 0,20 | 0,80 / 0,20 | 0,50 / 0,50 |

O context7 não estava disponível. Versões e avisos vêm do GitHub; o comportamento das opções marcadas como testadas foi observado em execução.

---

## TD-01: Ferramenta e versão do AI Gateway

**Scope:** Repo-wide

**Capability:** Gateway mínimo no compose com capacidades lógicas, um modelo large por trás de cada uma, e as chaves dos providers somente nele

**Context:** O gateway é self-hosted, roda como serviço `gateway` e precisa atender também a fase 03 (orçamento, limite, fallback e streaming). O fluxo do avaliador não pode depender de serviço externo além das imagens públicas.

**Options:**

### Option A: LiteLLM Proxy `v1.108.36`
- Proxy em Python configurado por YAML. Testado.
- **Pros:** visto no curso; formato já exemplificado no README do `provider-fake`; sobe sem internet; preço declarado junto do modelo; linha com as correções de segurança
- **Cons:** chaves virtuais e orçamento exigem Postgres; mais memória; histórico recente de falhas graves, o que obriga a fixar e acompanhar a versão

### Option B: Bifrost `v2.10.0`
- Gateway em Go configurado por JSON, com SQLite embutido. Testado.
- **Pros:** chaves, orçamentos e limites declarados no arquivo, sem banco nem job; menos memória; menor atraso no streaming
- **Cons:** não sobe sem internet na primeira vez, nem com a tabela de preços local, porque busca outro arquivo em `getbifrost.ai`; cada nome lógico exige `alias` e regra de roteamento

### Option C: LiteLLM Proxy `v1.116.0`
- A versão estável mais recente, publicada em 2026-12-29. Não testada.
- **Pros:** recursos e correções mais novos
- **Cons:** publicada na véspera desta pesquisa; nada na fase 02 ou 03 precisa dela

**Recommendation:** Option A — é a única das duas testadas que sobe sem depender de um site externo, restrição explícita do enunciado. O custo é o Postgres, tratado na TD-05. Vale definir `LITELLM_LOCAL_MODEL_COST_MAP=True` para nem tentar o download da tabela de preços.

**Decision:** A — LiteLLM Proxy `v1.108.36`
**Libraries:** litellm

---

## TD-02: Capacidades lógicas e mapeamento para os modelos físicos

**Scope:** Repo-wide

**Capability:** Gateway mínimo no compose com capacidades lógicas, um modelo large por trás de cada uma, e as chaves dos providers somente nele

**Context:** O nome lógico é o contrato entre `app/` e `gateway/`. Na fase 03, timeout, fallback e a decisão sobre o mini são por feature: a F4 não tolera o mini, e na F1 e na F3 ele deu a mesma saída (`docs/evidence/large-vs-mini.md`).

**Options:**

### Option A: Uma capacidade por feature
- `ticket-classification`, `reply-suggestion`, `topics-report` e `order-extraction`. F1 e F4 em `gpt-fake-large`, F2 e F3 em `claude-fake-large`, como na v1. Testado.
- **Pros:** trocar o modelo ou a política de uma feature não afeta as outras; o nome descreve o negócio
- **Cons:** quatro entradas, com modelos físicos repetidos

### Option B: Uma capacidade por tipo de tarefa
- Por exemplo, `structured-output` (F1, F3 e F4) e `text-generation` (F2).
- **Pros:** menos entradas na configuração
- **Cons:** F1 e F4 dividiriam a mesma política de fallback, embora a evidência peça políticas diferentes

### Option C: Uma capacidade única
- Todas as features pedem o mesmo nome.
- **Pros:** configuração mínima
- **Cons:** trocar o modelo de uma feature troca o de todas, e nenhuma política por feature é possível

**Recommendation:** Option A — a evidência large/mini mostra que a decisão de fallback muda por feature. Manter os providers da v1 limita a mudança desta fase ao caminho da chamada. Cada feature guarda o nome da própria capacidade.

**Decision:** A — Uma capacidade por feature, com os providers da v1

---

## TD-03: Abstração, adaptador e destino de `config`, `schemas` e `llm`

**Scope:** Backend

**Capability:** Features dependentes de uma abstração, com a chamada ao gateway em um único componente que só o ponto de composição conhece

**Context:** Os três estão na zona de dor. O componente que chama o gateway e as features não podem ser declarados como exceção. Um módulo concreto que não importa nenhum outro e é importado por alguém tem sempre I = 0 e D = 1, então reduzir quem usa `config` não o tira da zona.

**Options:**

### Option A: Um módulo de portas, com `config`, `schemas` e `llm` dissolvidos
- `ports` tem os protocolos do modelo e da fonte de tickets. `gateway` e `tickets` os herdam, e só `main` importa os dois e lê o ambiente. As saídas ficam em cada feature e as entradas HTTP em `main`. Prototipado.
- **Pros:** nenhum componente na zona e nenhuma exceção; features testáveis com um modelo falso; 16 de 16 na suíte
- **Cons:** features, `tickets` e `gateway` ficam com I = 0,50, no limite: um segundo importador leva I a 0,33 e põe o componente na zona

### Option B: Portas, mantendo `schemas` como exceção declarada
- Igual à A, mas `schemas` continua único e entra no ADR da métrica como estável por natureza.
- **Pros:** menos código movido; contrato HTTP em um só lugar
- **Cons:** um componente permanece com D = 1,00 e depende de o avaliador aceitar a justificativa, embora os contratos de duas features mudem na fase 03

### Option C: Um protocolo dentro de cada feature
- Cada feature declara o que precisa, e o adaptador atende por ter o mesmo formato, sem importar nada.
- **Pros:** features sem nenhum import interno compartilhado
- **Cons:** o adaptador fica com Ce 0 e Ca 1, ou seja, I 0,00 e D 1,00: cai na zona e não pode ser exceção; protocolo repetido quatro vezes

**Recommendation:** Option A — cumpre a regra sem exceções. O limite de I = 0,50 vira regra escrita no `CLAUDE.md` de `app/`: só `main` importa features, `tickets` e `gateway`.

**Decision:** A — Um módulo de portas, com `config`, `schemas` e `llm` dissolvidos

---

## TD-04: Protocolo, cliente e local dos retries

**Scope:** Backend

**Capability:** Features dependentes de uma abstração, com a chamada ao gateway em um único componente que só o ponto de composição conhece

**Context:** A v1 usa dois SDKs, cada um com 2 retries por padrão. Retries em mais de uma camada se multiplicam, e zerar todos mudaria o que acontece hoje em uma falha passageira. A suíte não cobre falha do provider, então não acusaria essa mudança.

**Options:**

### Option A: SDK da OpenAI para tudo, com retries só no gateway
- Formato Chat Completions nas quatro capacidades, `max_retries=0` no cliente e `num_retries: 2` no `router_settings`. Testado.
- **Pros:** um cliente e um formato; mantém as 3 tentativas da v1; o SDK já está fixado e lê streaming, útil na fase 03
- **Cons:** em falha persistente, o erro chega em cerca de 5 s, contra 1,4 s na v1

### Option B: SDK da OpenAI para tudo, com retries só no cliente
- O gateway fica com 0 e o SDK mantém os 2 dele.
- **Pros:** tempo de falha próximo ao da v1
- **Cons:** a resiliência fica na aplicação, e o fallback da fase 03, no gateway, teria de conviver com ela

### Option C: `httpx` direto
- O adaptador monta a requisição e lê a resposta.
- **Pros:** sem SDK de fornecedor na aplicação; nenhum retry escondido
- **Cons:** tratamento de erro e leitura de SSE viram código próprio

**Recommendation:** Option A — preserva o número de tentativas e já deixa a resiliência onde a fase 03 vai configurá-la. O timeout explícito continua na fase 03. O pacote `anthropic` sai do `requirements.txt`.

**Decision:** A — SDK da OpenAI para tudo, com 2 retries só no gateway
**Libraries:** openai

**Revisions:**
- 2026-12-31 — A partir da fase 03, o gateway passa de 2 para 1 retry e não repete depois de timeout. Rationale: com até três destinos por capacidade, 2 retries levaram a F1 a 21,1 s com tudo em `error_429`, acima do limite de 15 s (`resiliencia-e-modos/TD-01`).

---

## TD-05: Chave da aplicação e banco do gateway

**Scope:** Repo-wide

**Capability:** Gateway mínimo no compose com capacidades lógicas, um modelo large por trás de cada uma, e as chaves dos providers somente nele

**Context:** Depende da TD-01 e supõe o LiteLLM; com o Bifrost, a chave é declarada no arquivo e esta decisão deixa de existir. A chave precisa nascer sem passo manual. Cada serviço além de `app` e `gateway` exige um ADR. Hoje `app` recebe o `.env` inteiro, com as chaves dos providers.

**Options:**

### Option A: Postgres e um job que cria a chave
- `gateway-db` guarda as chaves. `gateway-keys` roda uma vez, cria ou atualiza a chave, e `app` depende dele com `service_completed_successfully`. Testado, inclusive a segunda subida.
- **Pros:** chave virtual desde já, com acesso só às quatro capacidades; a fase 03 acrescenta orçamento e limite no mesmo lugar
- **Cons:** dois serviços a mais, cada um com seu ADR

### Option B: Sem banco, com a master key na aplicação
- Uma única chave, definida no ambiente do gateway. Testado.
- **Pros:** nenhum serviço a mais; atende o mínimo da `v2-decoupled`
- **Cons:** a aplicação recebe a chave de administração; a fase 03 teria de trocar a chave e incluir o banco de qualquer forma

### Option C: Postgres, com a chave criada pelo próprio serviço `gateway`
- Um script de entrada inicia o proxy, cria a chave e só então o healthcheck passa. Não testado.
- **Pros:** um serviço a menos que a A
- **Cons:** o script passa a cuidar de dois processos, e uma falha na criação da chave fica mais difícil de enxergar

**Recommendation:** Option A — a fase 03 exige orçamento, e orçamento exige o banco. Adiar só faria a troca de chave acontecer depois da tag. `app` recebe apenas `GATEWAY_BASE_URL` e `GATEWAY_API_KEY`, por `environment`, sem `env_file`. O `.env.example` ganha `LITELLM_MASTER_KEY`, `GATEWAY_API_KEY` e `GATEWAY_DB_PASSWORD`.

**Decision:** A — Postgres e um job que cria a chave

---

## TD-06: Piloto, ordem da migração e critério de pronto

**Scope:** Backend

**Capability:** Transversal — covers: "Plano em `docs/refactoring-plan.md` com componentes-alvo, estratégia de cada um, critério de pronto pela métrica e registro do handoff para o agente"; "Piloto em um único componente com medição antes e depois, seguido de ao menos uma revisão justificada do plano"

**Context:** O piloto testa o plano em um componente antes de escalar. O D das features **sobe** de 0,25 para 0,50 na refatoração, porque perdem dependências concretas. Um critério do tipo "D diminui em todos" reprovaria a solução correta.

**Options:**

### Option A: `classification`
- Cria `ports` e `gateway` e migra só a F1. Depois vêm `extraction`, `suggestion`, `report` com `tickets` e, por fim, a remoção de `llm`, `config` e `schemas`.
- **Pros:** resposta em cerca de 1 s, então cada volta é rápida; exercita o caminho todo, com JSON e validação; mantém o provider da v1
- **Cons:** não prova a mudança de formato da Anthropic, que só aparece na F2

### Option B: `suggestion`
- Mesma sequência, começando pela F2.
- **Pros:** prova logo a parte mais incerta, a passagem do formato Messages para Chat Completions; é a menor feature
- **Cons:** 16 s por chamada; não exercita a leitura de JSON

### Option C: `llm`
- Transforma o próprio `llm` no adaptador e migra as quatro features de uma vez.
- **Pros:** ataca direto um componente da zona de dor
- **Cons:** muda quatro features juntas, o que contraria a ideia de piloto

**Recommendation:** Option A — tem o ciclo mais curto. O risco do formato da Anthropic já caiu, porque a suíte passou no protótipo. Critério de pronto: nenhum componente na zona de dor, só `main` importando `gateway`, e 16 de 16 na suíte. No protótipo, `config` e `schemas` continuaram com D 1,00 depois do piloto. É preciso medir de novo no piloto real; se o resultado se repetir, ele sustenta uma revisão: de "reduzir quem depende deles" para "dissolvê-los".

**Decision:** A — `classification`

**Revisions:**
- 2026-12-30 — O critério de pronto passa a incluir a conferência em `/admin/calls`, para cada feature migrada: o modelo large e, com o provider em `error_500`, 3 tentativas. Rationale: a suíte não detecta nem um mini na F1 e na F3, nem um número diferente de tentativas.

---

## TD-07: Aceite do trabalho do agente e registro da evidência

**Scope:** Repo-wide

**Capability:** Transversal — covers: "Plano em `docs/refactoring-plan.md` com componentes-alvo, estratégia de cada um, critério de pronto pela métrica e registro do handoff para o agente"; "Comportamento externo preservado, com a mesma suíte de caracterização da `v1-coupled` passando sem alteração"; "Medição da `v2-decoupled` versionada"

**Context:** O enunciado pede o registro do que foi entregue ao agente e de como testes e métrica aceitaram ou rejeitaram o resultado. A suíte leva 43 s e a métrica, menos de 1 s.

**Options:**

### Option A: Verificação a cada componente migrado
- Depois de cada componente: suíte, métrica e `git diff v1-coupled -- tests/characterization` vazio. O resultado vira uma linha no `docs/refactoring-plan.md`, inclusive quando houver rejeição.
- **Pros:** o erro aparece perto da mudança que o causou; o registro nasce junto com o trabalho
- **Cons:** cerca de 1 minuto por componente

### Option B: Verificação no piloto e no fim
- Só dois pontos de medição.
- **Pros:** mais rápido
- **Cons:** uma falha no fim pode vir de qualquer componente; pouco material para registrar o handoff

### Option C: Script de verificação versionado
- Um comando roda os três juízes e devolve aprovado ou reprovado.
- **Pros:** o agente não escolhe o que rodar; repetível
- **Cons:** mais um código para manter; os comandos já existem e são três

**Recommendation:** Option A — é o ciclo que o enunciado descreve, sem código novo. As medições intermediárias ficam como tabela no plano, e `metrics/results/` guarda só as três oficiais. A da `v2-decoupled` sai de um checkout do commit candidato, antes da tag, para entrar no commit que recebe a tag.

**Decision:** A — Verificação a cada componente migrado

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Repo-wide | Ferramenta e versão do AI Gateway | A: LiteLLM Proxy `v1.108.36` | A |
| TD-02 | Repo-wide | Capacidades lógicas e mapeamento | A: uma por feature, com os providers da v1 | A |
| TD-03 | Backend | Abstração, adaptador e destino de `config`, `schemas` e `llm` | A: um módulo de portas, com os três dissolvidos | A |
| TD-04 | Backend | Protocolo, cliente e local dos retries | A: SDK da OpenAI, com 2 retries só no gateway | A |
| TD-05 | Repo-wide | Chave da aplicação e banco do gateway | A: Postgres e job que cria a chave | A |
| TD-06 | Backend | Piloto, ordem da migração e critério de pronto | A: `classification` | A |
| TD-07 | Repo-wide | Aceite do trabalho do agente e registro | A: verificação a cada componente | A |
