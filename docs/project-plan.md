# Da integração frágil à arquitetura resiliente — Planejamento Geral do Projeto

## 1. Visão Geral

Um helpdesk com quatro features de IA, recebido acoplado e síncrono, evolui até ficar atrás de um AI Gateway, com cada decisão registrada em ADR e provada por `/admin/calls` ou pela borda.

O contrato completo está em [ENUNCIADO.md](ENUNCIADO.md). Em caso de divergência com este plano, vale o enunciado.

### Stack Tecnológica

- **Aplicação:** Python 3.12 com FastAPI (mantida do repositório base)
- **Gateway:** self-hosted, serviço `gateway` no compose. Ponto de partida: LiteLLM Proxy `v1.102.1`, a versão que o README do provider declara testada; confirmar no research da fase 02
- **Ambiente:** Docker Compose v2
- **Testes e medição:** a decidir no research da fase 01

---

## 2. Arquitetura do Software

```
hoje     cliente ─▶ edge:8000 ─▶ app:8080 ─▶ SDK openai / SDK anthropic ─▶ provider-fake

destino  cliente ─▶ edge:8000 ─▶ app:8080 ─▶ gateway ─▶ provider-fake (openai | anthropic)
                                  │            └─ chaves dos providers, modelos físicos,
                                  │               orçamento, limite, retry, fallback
                                  └─ features ─▶ porta (abstração) ◀─ adaptador do gateway
```

- As features dependem de uma porta. Só o ponto de composição (`main.py`) conhece o adaptador.
- A aplicação pede uma capacidade lógica e usa uma chave do próprio gateway.
- `provider-fake/`, `edge/` e `data/` nunca mudam.

### Subprojects

- `app/` — a aplicação do helpdesk
- `gateway/` — configuração do gateway
- `tests/` — caracterização e testes da versão final
- `metrics/` — script de acoplamento e resultados

Não há frontend.

### Fatos medidos no código do repositório base (2026-12-29)

Obtidos executando `provider-fake/app/tasks.py` sobre os 5.000 tickets, sem subir o compose. Os tempos são calculados pela fórmula do provider (tempo até o primeiro token + tokens / velocidade); a fase 01 os confirma pela borda.

| Tarefa | large | mini | Diferença de saída entre large e mini |
|---|---|---|---|
| `classify` (F1) | até 1,15 s | até 0,39 s | nenhuma em 5.000 tickets |
| `suggest` (F2) | 15,8 a 16,2 s | 2,0 a 2,1 s | todas; o mini gera menos da metade do texto |
| `topics` (F3), 34 lotes de 150 | 331 s em sequência; pior lote 9,9 s | 91 s em sequência | contagem por tema igual no mês; exemplos não comparados |
| `extract` (F4) | até 1,23 s | até 0,37 s | **1.533 tickets (30,7%)**: 717 com pedido diferente, 953 com produto diferente |

Exemplo de `extract`, TK-00002: o large devolve o pedido `#605065`; o mini devolve `#530720`, que é o número da nota fiscal.

Um relatório do mês consome cerca de 222 mil tokens de entrada e 12 mil de saída: US$ 0,85 no `claude-fake-large`, sem contar retries.

Métrica da v1, calculada pela régua do requisito 3 (a fase 01 a reproduz com o script definitivo):

| Componente | Ca | Ce | I | A | D | Zona de dor |
|---|---|---|---|---|---|---|
| `config` | 6 | 0 | 0,00 | 0 | 1,00 | sim |
| `schemas` | 5 | 0 | 0,00 | 0 | 1,00 | sim |
| `llm` | 4 | 1 | 0,20 | 0 | 0,80 | sim |
| `tickets` | 1 | 1 | 0,50 | 0 | 0,50 | não, no limite |
| `classification`, `extraction`, `suggestion` | 1 | 3 | 0,75 | 0 | 0,25 | não |
| `report` | 1 | 4 | 0,80 | 0 | 0,20 | não |
| `main` | 0 | 5 | 1,00 | 0 | 0,00 | não |

### Direção proposta

São hipóteses de partida para o research, não decisões. Cada uma vira ADR só depois de demonstrada.

| Feature | Modo | Por quê | Sem nenhum large |
|---|---|---|---|
| F1 Classificar | síncrono | cliente esperando, resultado em cerca de 1 s | usa o mini: a saída foi idêntica nos 5.000 tickets |
| F2 Sugerir | streaming | 16 s é muito para olhar uma tela parada, e o texto é útil aos poucos | usa o mini: o atendente edita antes de enviar |
| F3 Relatório | 202 + consulta de status | 331 s não cabem nos 30 s da borda, e ninguém espera | usa o mini: a contagem do mês foi igual; comparar os exemplos antes de decidir |
| F4 Extrair | síncrono | automação que precisa do dado, resultado em cerca de 1 s | **falha explícita**: erro em 30,7% dos tickets, sem revisão humana |

### Armadilhas conhecidas

- **`config` não sai da zona só reduzindo Ca.** Com Ce = 0 ele tem I = 0 e D = 1 para qualquer Ca > 0. Ou deixa de existir como componente isolado, ou é declarado estável no ADR. Configuração é volátil, então a exceção seria difícil de defender.
- **O adaptador do gateway está no limite.** Importando só a porta e importado só por `main`, tem I = 0,50 e fica fora da zona. Um segundo importador leva a I = 0,33 e à zona de dor, e ele não pode ser exceção.
- **Retries se multiplicam** entre SDK, gateway e aplicação. Só um lugar deve repetir; os outros ficam em zero.
- **Timeout da F2 e da F1 não pode ser o mesmo.** O large leva 16 s para completar a sugestão. No streaming, o limite relevante é o tempo até o primeiro trecho.
- **A F3 precisa falhar em até 60 s.** Em sequência o relatório leva 331 s. Com 12 lotes simultâneos seriam cerca de 30 s (3 ondas de até 9,9 s), o que deixa espaço para um prazo total único. O limite de requisições da chave precisa comportar isso.
- **`midstream_error` pode ser escondido pelo gateway.** Verificar se ele tenta um fallback no meio do stream; o enunciado exige que o cliente receba `event: error`.
- **Orçamento pode não estourar**: sem preço declarado o custo é zero. Verificar também se o gasto é contabilizado com atraso, o que afeta o roteiro de governança.
- **Chaves virtuais sem passo manual.** Se a criação usar um contêiner que termina, confirmar que `docker compose up --wait` continua retornando sucesso.
- **`app/` na v1 é idêntico ao base.** Nenhum arquivo novo lá dentro na fase 01, nem um `CLAUDE.md`.

---

## 3. Fases do Projeto

Três fases, uma para cada marco que o enunciado exige no git. As tags são estados reais, e o plano de refatoração precisa ser revisado com base no que foi medido; por isso cada fase é planejada só depois que a anterior foi medida.

### Fase 01 — Diagnóstico e linha de base

Entender, fixar e medir a aplicação recebida, sem alterar `app/`. Ordem: diagnóstico, caracterização, tag `v1-coupled`, script de métrica, medição da tag.

- Diagnóstico das quatro dores do cenário reproduzido pela borda, cada uma com comando, resultado observado e trecho de código que a causa
- Comparação das quatro tarefas nos modelos large e mini, registrada como evidência para a política de fallback
- Suíte de caracterização em `tests/characterization/` que fixa o corpo das respostas das quatro features pela API HTTP, com ao menos um erro de entrada por feature e um único comando de execução
- Script em `metrics/` que recebe o caminho do código, aplica a régua do requisito 3 e grava o CSV e o gráfico A × I com a Main Sequence
- Medição da `v1-coupled` versionada e reproduzível a partir de um checkout da tag

**Entregáveis:** seção "Diagnóstico da v1" do README, suíte passando, tag `v1-coupled` com `app/` idêntico ao repositório base, `metrics/results/v1-coupled.csv` e gráfico.

**Subprojetos:** `tests`, `metrics`

**Fora do escopo:** qualquer mudança em `app/` e o gateway. A demonstração da troca de modelo altera `app/` temporariamente e é desfeita antes da tag.

### Fase 02 — Refatoração atrás do gateway

Inverter a dependência dos providers mantendo o comportamento externo. Ordem: plano, gateway mínimo, piloto em um componente, medição e revisão do plano, escala, medição, tag `v2-decoupled`.

- Plano em `docs/refactoring-plan.md` com componentes-alvo, estratégia de cada um, critério de pronto pela métrica e registro do handoff para o agente
- Gateway mínimo no compose com capacidades lógicas, um modelo large por trás de cada uma, e as chaves dos providers somente nele
- Piloto em um único componente com medição antes e depois, seguido de ao menos uma revisão justificada do plano
- Features dependentes de uma abstração, com a chamada ao gateway em um único componente que só o ponto de composição conhece
- Comportamento externo preservado, com a mesma suíte de caracterização da `v1-coupled` passando sem alteração
- Medição da `v2-decoupled` versionada

**Entregáveis:** `docs/refactoring-plan.md`, `gateway/`, tag `v2-decoupled`, `metrics/results/v2-decoupled.csv` e gráfico.

**Subprojetos:** `app`, `gateway`

**Fora do escopo:** mudança de modo de execução, orçamento, limite de requisições e política de fallback, que entram na fase 03.

### Fase 03 — Resiliência, modos de execução e entrega

Governança e resiliência no gateway, modo de execução por feature, documentação e verificação final. Ordem: resiliência, governança, F1 e F4, F2, F3, testes do contrato novo, medição, ADRs, README, clone limpo.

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

**Entregáveis:** versão final na `main`, `docs/adr/`, README, `metrics/results/main.csv` e gráfico, todos os critérios de aceite conferidos com evidência.

**Subprojetos:** `app`, `gateway`, `tests`

**Fora do escopo:** cache, RAG, observabilidade além de logs, evals, segurança de prompt, autenticação, frontend, nuvem, circuit breaker, deduplicação de relatórios, sobrevivência de tarefas a reinício e cancelamento da geração no provider.

---

## 4. ADRs previstos

| ADR | Nível | Fase |
|---|---|---|
| Providers aceitos e teto mensal de gasto com IA | corporativa | 03 |
| Escolha e posição do gateway | solução | 02 |
| Capacidades lógicas e mapeamento para modelos físicos | solução | 02 |
| Banco de dados do gateway, se as chaves virtuais o exigirem | solução | 02 ou 03 |
| Modo de execução, uma seção por feature | solução | 03 |
| Política de fallback, uma seção por feature | solução | 03 |
| Chaves, orçamentos e limites | solução | 03 |
| Leitura da métrica e exceções declaradas | software | 02, concluído na 03 |

O relatório assíncrono pode rodar dentro do próprio processo da aplicação: sobreviver a reinício está fora do escopo do enunciado, e uma fila ou worker precisaria de outro ADR.

## 5. Git

- Trabalho em branches `feature/fase-NN-*` a partir da `main` do fork, integradas com merge commit. Sem squash nem rebase depois da tag: os commits marcados precisam continuar no histórico da `main`.
- A tag `v1-coupled` é criada no meio da fase 01, antes do script de métrica.
- Nada é enviado ao `upstream`.
