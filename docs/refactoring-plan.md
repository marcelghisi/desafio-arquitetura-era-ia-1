# Plano de refatoração: da `v1-coupled` à `v2-decoupled`

O objetivo é inverter a dependência dos providers sem mudar o comportamento externo. Hoje cada feature escolhe o provider e o modelo físico. No fim, cada uma pede uma capacidade lógica a uma abstração, e um único componente chama o gateway.

As decisões que sustentam este plano estão em [technical-decisions-gateway-e-refatoracao.md](decisions/technical-decisions-gateway-e-refatoracao.md).

## Ponto de partida

Medição da `v1-coupled`, em [metrics/results/v1-coupled.csv](../metrics/results/v1-coupled.csv). Um componente está na zona de dor quando tem A < 0,5, I < 0,5 e D ≥ 0,5.

| Componente | Ca | Ce | I | A | D | Zona de dor |
|---|---|---|---|---|---|---|
| `config` | 6 | 0 | 0,00 | 0,00 | 1,00 | sim |
| `schemas` | 5 | 0 | 0,00 | 0,00 | 1,00 | sim |
| `llm` | 4 | 1 | 0,20 | 0,00 | 0,80 | sim |
| `tickets` | 1 | 1 | 0,50 | 0,00 | 0,50 | não, no limite |
| `classification` | 1 | 3 | 0,75 | 0,00 | 0,25 | não |
| `extraction` | 1 | 3 | 0,75 | 0,00 | 0,25 | não |
| `suggestion` | 1 | 3 | 0,75 | 0,00 | 0,25 | não |
| `report` | 1 | 4 | 0,80 | 0,00 | 0,20 | não |
| `main` | 0 | 5 | 1,00 | 0,00 | 0,00 | não |

## Componentes-alvo e estratégia

| Componente | Estratégia | O que muda |
|---|---|---|
| `ports` (novo) | Aumentar A | Só protocolos: o modelo de linguagem e a fonte de tickets. É o componente de que muitos dependem, então precisa ser abstrato |
| `gateway` (novo) | Inverter a dependência | Implementa o protocolo do modelo e é o único que chama o AI Gateway. Só o `main` o importa |
| `classification`, `extraction`, `suggestion`, `report` | Inverter a dependência | Recebem o protocolo, pedem uma capacidade lógica e não conhecem provider nem modelo |
| `tickets` | Inverter a dependência | Implementa o protocolo da fonte de tickets; o `report` deixa de importá-lo |
| `llm` | Eliminar | Seu papel passa para `gateway`, atrás da abstração |
| `config` | Reduzir Ca | Cada feature guarda o que é só dela; o ambiente é lido no `main` |
| `schemas` | Reduzir Ca | Cada feature guarda o próprio formato de saída |
| `main` | Mantém | Continua como ponto de composição: monta os objetos e os entrega às features |

**Hipótese a testar.** "Reduzir Ca" de `config` e `schemas` é o ponto de partida, mas há motivo para duvidar dela. Um protótipo descartável, feito na pesquisa desta fase, indicou que os dois continuam com D = 1,00 depois do piloto. A razão está na fórmula: sem dependências de saída, I é 0 enquanto existir um único dependente. O piloto real confirma ou desmente isso, e a revisão registra o que ele medir.

## Ordem

1. Gateway mínimo no compose, sem que a aplicação o use.
2. **Piloto: `classification`.** Responde em cerca de 1 s e exercita o caminho todo, com leitura e validação de JSON.
3. Medição do piloto e revisão deste plano. A migração só continua depois de aprovação humana.
4. `extraction`.
5. `suggestion`, a primeira a trocar o formato da Anthropic pelo da OpenAI.
6. `report`, junto com `tickets`.
7. Remoção de `llm`, `config` e `schemas`.

Um componente por vez. O próximo só começa com a verificação padrão do anterior aprovada.

## Critério de pronto

- Nenhum componente na zona de dor.
- Só `main` importa `gateway`.
- A verificação padrão está aprovada nas quatro features.

**O D das features vai subir, e isso não é regressão.** Elas passam de 0,25 (0,20 no `report`) para cerca de 0,50, porque trocam várias dependências concretas por uma só, abstrata. Com menos dependências de saída, I cai; como elas continuam concretas, D sobe. O ganho aparece em de quem elas dependem. Por isso "D diminui em todos os componentes" não serve como critério: reprovaria a solução correta.

**Cuidado com o limite.** Com I = 0,50, uma feature, `tickets` ou `gateway` fica na borda da zona de dor. Um segundo módulo que os importe derruba I para 0,33 e os coloca dentro dela. Só `main` pode importá-los.

## Verificação padrão

Feita depois de cada componente migrado. Um item reprovado rejeita o trabalho, e a rejeição também é registrada.

| # | O que confere | Como | Aprova quando |
|---|---|---|---|
| 1 | Comportamento externo | `docker compose -f tests/characterization/compose.yaml run --rm characterization` | 16 de 16 |
| 2 | Testes intactos | `git diff v1-coupled -- tests/characterization` | sem diferença |
| 3 | Acoplamento | `metrics/coupling.py` sobre `app/helpdesk` | valores registrados e coerentes com a estratégia do componente |
| 4 | Modelo usado | uma chamada à feature e `GET /admin/calls` | só o modelo large da feature |
| 5 | Tentativas | o mesmo, com o provider em `error_500` | 3 chamadas ao provider e HTTP 500 |

Os itens 4 e 5 existem porque a suíte não os cobre: ela não distingue o mini do large na classificação nem no relatório, e não testa falha do provider. Antes e depois de cada cenário de falha, `POST /admin/reset`.

A métrica intermediária fica só nas tabelas deste plano. `metrics/results/` guarda apenas as três medições oficiais: `v1-coupled`, `v2-decoupled` e `main`.

## Registro das verificações

| Data | Etapa | Suíte | Testes intactos | Zona de dor | Modelo por feature | Tentativas em `error_500` | Veredito |
|---|---|---|---|---|---|---|---|
| 2026-12-30 | Linha de base, `v1-coupled` | 16/16 | sim | `config`, `llm`, `schemas` | `classification` e `extraction`: `gpt-fake-large`; `suggestion` e `report`: `claude-fake-large` | 3 nas quatro, com 500 em 1,2 a 1,4 s | referência |
| 2026-12-31 | Piloto, `classification` | 16/16 | sim | `config`, `llm`, `schemas` | `classification`: `gpt-fake-large`, pelo gateway; as outras três, sem mudança | 3 nas quatro, com 500 em 4,4 s na `classification` e em 1,3 a 1,4 s nas outras | aprovado |
| 2026-12-31 | `extraction` | 16/16 | sim | `config` (D 1,00), `llm` (D 0,67), `schemas` (D 1,00) | `extraction`: `gpt-fake-large`, pelo gateway; as outras, sem mudança | 3 nas quatro, com 500 em 5,1 s na `extraction` | aprovado |
| 2026-12-31 | `suggestion` | 16/16 | sim | `config` (D 1,00), `schemas` (D 1,00); `llm` no limite, com I e D em 0,50 | `suggestion`: `claude-fake-large`, pelo gateway; as outras, sem mudança | 3 nas quatro, com 500 em 4,4 s na `suggestion` | aprovado |
| 2026-12-31 | `report` e `tickets` | 16/16 | sim | `config` (D 1,00), `schemas` (D 1,00), com um dependente cada; `llm` sem dependentes | os dois large esperados, todas as features pelo gateway | 3 nas quatro, com 500 em 4,2 a 5,1 s | aprovado |
| 2026-12-31 | Remoção de `llm`, `config` e `schemas` | 16/16 | sim | nenhum componente | só os large, nas quatro, pelo gateway | 3 nas quatro, com 500 em 4,5 a 5,1 s | aprovado |

O tempo até o erro subiu de 1,2 a 1,4 s para 4,2 a 5,2 s, porque os retries passaram para o gateway. A resposta e o número de tentativas não mudaram.

**Critério de pronto, conferido em 2026-12-31**

| Critério | Resultado |
|---|---|
| Nenhum componente na zona de dor | atendido: `ports` com A = 1,00 e D = 0,00; `main` com D = 0,00; os outros seis no limite, com I = 0,50 e D = 0,50 |
| Só `main` importa `gateway` | atendido; ele também é o único que importa as features e `tickets` |
| Verificação padrão aprovada nas quatro features | atendido, na linha acima |

## Medição do piloto

Medido em 2026-12-31, sobre o commit `823c251`, com só `classification` migrada. Para repetir, da raiz do repositório e sem gravar em `metrics/results/`:

```bash
M="$(mktemp -d)"
git archive 823c251 app metrics | tar -x -C "$M"
python3 "$M/metrics/coupling.py" "$M/app/helpdesk" --name piloto
cat "$M/metrics/results/piloto.csv"
```

Cada célula traz o valor antes → depois.

| Componente | Ca | Ce | I | A | D | Zona de dor |
|---|---|---|---|---|---|---|
| `config` | 6 → 5 | 0 → 0 | 0,00 → 0,00 | 0,00 → 0,00 | 1,00 → 1,00 | sim → sim |
| `schemas` | 5 → 4 | 0 → 0 | 0,00 → 0,00 | 0,00 → 0,00 | 1,00 → 1,00 | sim → sim |
| `llm` | 4 → 3 | 1 → 1 | 0,20 → 0,25 | 0,00 → 0,00 | 0,80 → 0,75 | sim → sim |
| `classification` | 1 → 1 | 3 → 1 | 0,75 → 0,50 | 0,00 → 0,00 | 0,25 → 0,50 | não → não, no limite |
| `ports` | novo → 2 | novo → 0 | novo → 0,00 | novo → 1,00 | novo → 0,00 | não |
| `gateway` | novo → 1 | novo → 1 | novo → 0,50 | novo → 0,00 | novo → 0,50 | não, no limite |
| `main` | 0 → 0 | 5 → 6 | 1,00 → 1,00 | 0,00 → 0,00 | 0,00 → 0,00 | não → não |
| `tickets` | 1 → 1 | 1 → 1 | 0,50 → 0,50 | 0,00 → 0,00 | 0,50 → 0,50 | não → não, no limite |
| `extraction` | 1 → 1 | 3 → 3 | 0,75 → 0,75 | 0,00 → 0,00 | 0,25 → 0,25 | não → não |
| `suggestion` | 1 → 1 | 3 → 3 | 0,75 → 0,75 | 0,00 → 0,00 | 0,25 → 0,25 | não → não |
| `report` | 1 → 1 | 4 → 4 | 0,80 → 0,80 | 0,00 → 0,00 | 0,20 → 0,20 | não → não |

**O que a medição mostra**
- `config` e `schemas` perderam um dependente cada um, e o D não saiu de 1,00. A hipótese se confirmou.
- `ports` nasceu com D = 0,00, embora tenha dependentes e nenhuma dependência, como `config`. A diferença está em A: ele é abstrato.
- `classification` subiu de 0,25 para 0,50, como o critério de pronto já previa. Nenhum componente novo entrou na zona de dor.

## Revisões do plano

### Revisão 1 — dissolver `config` e `schemas` em vez de reduzir Ca

**Data:** 2026-12-31. **Situação:** aprovada pelo responsável em 2026-12-31, antes da migração de `extraction`.

**O que muda.** A estratégia dos dois componentes. A tabela "Componentes-alvo e estratégia" fica como foi escrita, para mostrar o plano original; para estes dois vale o que está aqui.

| Componente | Plano original | Plano revisado |
|---|---|---|
| `config` | Reduzir Ca | Dissolver: cada valor vai para quem o usa, e o arquivo deixa de existir |
| `schemas` | Reduzir Ca | Dissolver: cada classe vai para quem a produz ou recebe, e o arquivo deixa de existir |

**Por quê.** No piloto, o Ca de `config` caiu de 6 para 5 e o de `schemas`, de 5 para 4, e o D dos dois continuou em 1,00. Repetir o movimento não resolveria: com Ce = 0, I = Ce / (Ca + Ce) é 0 para qualquer Ca de 1 em diante, e com A = 0 o D é sempre 1. Um único dependente já basta para manter o componente na zona de dor.

**Para onde vai cada parte**

| Hoje | Destino |
|---|---|
| Modelos físicos, URLs dos providers e `MAX_OUTPUT_TOKENS`, em `config` | Já estão em `gateway/config.yaml` |
| Chaves dos providers, em `config` | Só no ambiente do serviço `gateway` |
| `TICKETS_FILE`, em `config` | `main`, que entrega o caminho à fonte de tickets |
| `TICKETS_PER_CALL`, em `config` | `report` |
| `OrderData`, `ReplySuggestion`, `Topic` e `TopicsReport`, em `schemas` | A feature que produz cada um |
| `TicketInput` e `PeriodInput`, em `schemas` | `main`, que recebe o pedido HTTP |

**Alternativas descartadas**
- **Dar uma dependência a `config` ou `schemas`** para subir I. Criaria um import só para mudar o número.
- **Aceitar os dois como exceção.** São dados estáveis, mas guardam decisões de features diferentes: mudar o formato de uma mexe em um arquivo de que as outras dependem.

**O que não muda.** A ordem, o critério de pronto, a verificação padrão e a estratégia dos demais componentes, que o piloto não contrariou.

**Consequência para a medição.** `config` e `schemas` devem aparecer na zona de dor até o último passo, a remoção. Isso não reprova os passos intermediários.

## Resultado: `v1-coupled` e `v2-decoupled`

Medições oficiais: [v1-coupled.csv](../metrics/results/v1-coupled.csv) e [v2-decoupled.csv](../metrics/results/v2-decoupled.csv), com os gráficos [da v1](../metrics/results/v1-coupled.svg) e [da v2](../metrics/results/v2-decoupled.svg). A segunda foi feita em 2026-12-31, sobre um checkout do commit `1f7877c`.

| Componente | Ca | Ce | I | A | D | Zona de dor |
|---|---|---|---|---|---|---|
| `config` | 6 → não existe | 0 → não existe | 0,00 → não existe | 0,00 → não existe | 1,00 → não existe | **sim** → — |
| `schemas` | 5 → não existe | 0 → não existe | 0,00 → não existe | 0,00 → não existe | 1,00 → não existe | **sim** → — |
| `llm` | 4 → não existe | 1 → não existe | 0,20 → não existe | 0,00 → não existe | 0,80 → não existe | **sim** → — |
| `ports` | não existe → 6 | não existe → 0 | não existe → 0,00 | não existe → 1,00 | não existe → 0,00 | — → não |
| `gateway` | não existe → 1 | não existe → 1 | não existe → 0,50 | não existe → 0,00 | não existe → 0,50 | — → não |
| `main` | 0 → 0 | 5 → 6 | 1,00 → 1,00 | 0,00 → 0,00 | 0,00 → 0,00 | não → não |
| `tickets` | 1 → 1 | 1 → 1 | 0,50 → 0,50 | 0,00 → 0,00 | 0,50 → 0,50 | não → não |
| `classification` | 1 → 1 | 3 → 1 | 0,75 → 0,50 | 0,00 → 0,00 | 0,25 → 0,50 | não → não |
| `extraction` | 1 → 1 | 3 → 1 | 0,75 → 0,50 | 0,00 → 0,00 | 0,25 → 0,50 | não → não |
| `suggestion` | 1 → 1 | 3 → 1 | 0,75 → 0,50 | 0,00 → 0,00 | 0,25 → 0,50 | não → não |
| `report` | 1 → 1 | 4 → 1 | 0,80 → 0,50 | 0,00 → 0,00 | 0,20 → 0,50 | não → não |

- **Zona de dor:** de três componentes para nenhum, sem exceção declarada.
- **Imports internos:** de 20 para 12. Seis são do `main`, que monta os objetos; os outros seis apontam para `ports`.
- **D das features:** subiu para 0,50, como o critério de pronto previa. A leitura está no [ADR 0005](adr/0005-ler-a-metrica-sem-declarar-excecoes.md).
- **Comportamento externo:** a mesma suíte passa em 16 de 16 nas duas versões, sem alteração nos testes. A diferença observada é o tempo até o erro quando o provider falha, registrada acima.

## Handoff para o agente de IA

A refatoração é feita com o Claude Code, um passo do [plano da fase](phases/phase-02-gateway-e-refatoracao/phase-02-gateway-e-refatoracao.md) por vez.

**O que o agente recebe em cada passo**
- As decisões já tomadas por uma pessoa. O agente não escolhe arquitetura.
- O passo do plano, com ações, dependências e critérios de aceite.
- As restrições: `tests/characterization/`, `provider-fake/`, `edge/` e `data/` não mudam, e nenhum import ou classe é criado só para mexer no número da métrica.

**Quem julga o resultado.** Os juízes são a verificação padrão, não a opinião do agente sobre o próprio trabalho. A pessoa aprova a revisão do plano depois do piloto e a criação da tag.

**O que foi entregue e o que os juízes disseram**

| Etapa | Entregue ao agente | Aceito ou rejeitado, e por quê |
|---|---|---|
| Piloto, `classification` | Passo SI-02.4: criar `ports` e `gateway` e migrar só a F1, sem tocar nas outras features nem nos testes da suíte | Aceito. Mesmo corpo da v1 para o `TK-00042`, suíte em 16/16, modelo large e 3 tentativas. Com o gateway parado, só a F1 devolve 500. A zona de dor não diminuiu, o que se avalia na medição do piloto |
| `extraction` | Passo SI-02.6: levar a F4 para a mesma forma do piloto | Aceito. Suíte em 16/16, modelo large e 3 tentativas. No `TK-00002`, com nota fiscal e pedido no mesmo texto, devolve o pedido `#605065`. A zona de dor segue como a revisão 1 previu |
| `suggestion` | Passo SI-02.7: levar a F2 para a mesma forma, trocando o formato da Anthropic pelo da OpenAI | Aceito. Texto completo e igual ao da v1, suíte em 16/16, modelo large e 3 tentativas. O `llm` saiu da zona de dor só porque restou um dependente, não porque melhorou; continua marcado para eliminação |
| `report` e `tickets` | Passo SI-02.8: fazer a F3 receber duas portas, o modelo e a fonte de tickets, sem mudar os lotes em sequência | Aceito. Três relatórios iguais aos da v1, suíte em 16/16, modelo large e 3 tentativas. `report` não importa mais `tickets`. Com um único dependente, `config` e `schemas` continuam com D 1,00, o que confirma a revisão 1 |
| Remoção de `llm`, `config` e `schemas` | Passo SI-02.9: apagar o caminho da v1 e tirar da aplicação as chaves dos providers, conforme a revisão 1 | Aceito. Zona de dor vazia, suíte em 16/16, modelo large e 3 tentativas. O ambiente de `app` tem só o endereço e a chave do gateway |
