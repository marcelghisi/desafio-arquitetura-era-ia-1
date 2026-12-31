---
scope_type: phase
related_phases: [3]
status: decided
date: 2026-12-31
scope_description: "Timeout, retry, fallback e modelo fraco por feature, modo de execução de cada feature, relatório assíncrono, erro no streaming, governança de chaves e testes da versão final"
---

# Technical Decisions — Resiliência e modos de execução

_Subprojects in scope:_

- `gateway/` — tentativas, tempos limite, destinos de fallback, preços e chaves (TD-01, TD-02, TD-03, TD-07, TD-09)
- `app/` — modos de execução, prazos totais e formato dos erros (TD-02, TD-04, TD-05, TD-06)
- `tests/` — contrato novo e cenários de falha (TD-08)

Não há frontend.

## Evidência usada

Testes de 2026-12-31 em dois laboratórios descartáveis fora do repositório, com cópias de `provider-fake/`, `edge/` e `data/`, o LiteLLM `v1.108.36` e um protótipo assíncrono da aplicação. Tempos medidos pela borda e chamadas conferidas em `/admin/calls`. Cada cenário rodou uma vez, salvo indicação, só no Docker Desktop para macOS (arm64).

Configuração comum: timeout de 3 s por tentativa na F1, na F4 e até o primeiro trecho da F2; destinos na ordem large primário, large do outro provider e, menos na F4, um mini.

### Falhas na F1, com 1 ou 2 retries no gateway

| Cenário | 1 retry (chamadas por destino; tempo) | 2 retries (chamadas por destino; tempo) |
|---|---|---|
| Primário em `error_500` | 2 + 1; sucesso em 3,5 s | 3 + 1; sucesso em 5,1 s |
| Primário em `error_429` | 2 + 1; sucesso em 5,8 s | 3 + 1; sucesso em 8,9 s |
| Primário em `timeout` | 1 + 1; sucesso em 4,2 s | 1 + 1; sucesso em 4,2 s |
| Os dois large em `error_500` | 2 + 2 + 1 no mini; sucesso em 5,6 s | 3 + 3 + 1 no mini; sucesso em 10,4 s |
| Tudo em `error_500` | 2 + 2 + 2; erro em 6,9 s | 3 + 3 + 3; erro em 14,3 s |
| Tudo em `error_429` | 2 + 2 + 2; erro em 13,9 s | 3 + 3 + 3; erro em **21,1 s** |
| Tudo em `timeout` | 1 + 1 + 1; erro em 9,2 s | 1 + 1 + 1; erro em 9,1 s |

- **Timeout não é repetido** porque o teste usou `TimeoutErrorRetries: 0`.
- **F4, sem mini:** com 1 retry, o pior caso foi 10,2 s (tudo em `error_429`); com 2, 15,5 s.
- **O fallback é pulado se a chave não tiver acesso ao destino.** Com a chave restrita às quatro capacidades, como está hoje, nenhum fallback aconteceu. O log do gateway diz `was skipped because the caller is not authorized to call it`. Com os destinos incluídos na chave, funcionou.

### Streaming na F2

| Cenário | Resultado, com 1 retry |
|---|---|
| Normal | primeiro trecho em 0,8 a 1,2 s; total de 17,4 a 17,7 s; 613 trechos |
| Primário em `error_500` | primeiro trecho em 2,9 s, pelo outro provider |
| Primário em `timeout` | primeiro trecho em 3,9 s, pelo outro provider |
| Primário em `slow` | primeiro trecho em 8,7 s, depois de 2 chamadas ao primário |
| Primário em `midstream_error` | 153 trechos, depois erro em 5,0 s. **Uma chamada só: o gateway não tentou outro modelo** |
| Tudo em `error_429` | erro em 14,5 s, sem nenhum trecho |

A borda não segurou os trechos: o resultado foi o mesmo com e sem o cabeçalho `X-Accel-Buffering: no`.

### Relatório do mês na F3

São 34 lotes, e o mais lento leva 9,9 s. O prazo total do protótipo era de 55 s.

| Cenário | Lotes simultâneos | Timeout por chamada | Resultado |
|---|---|---|---|
| Normal | 12 | 15 s | 5.000 tickets em 29,6 s |
| Normal | 17 | 15 s | 5.000 em 20,1 s |
| Normal | 34 | 15 s | 5.000 em 10,0 s |
| Primário em `error_500` | 12 | 15 s | 5.000 em 36,7 s |
| Primário em `timeout` | 12 | 15 s | **falha pelo prazo**, com 3.600 prontos |
| Primário em `timeout` | 17 | 15 s | 5.000 em 50,1 s |
| Primário em `timeout` | 17 | 12 s | 5.000 em 45,2 s |
| Primário em `timeout` | 34 | 15 s | 5.000 em 25,3 s |
| Os dois large em `error_500` | 12 | 15 s | 5.000 em 23,1 s, pelo mini |
| Os dois large em `timeout` | 17 | 12 s | 5.000 em 54,0 s, pelo mini, a 1 s do prazo |
| Tudo em `error_500` | 12 | 15 s | falha em 6,5 s |
| Tudo em `timeout` | 34 | 15 s | falha em 46,0 s |

**Desistir não cancela.** Depois que a aplicação marcou a falha e cancelou as tarefas, as 12 chamadas em andamento no provider terminaram. Em outra execução, 10 lotes abandonados ainda geraram chamadas ao segundo provider.

### Orçamento e limite

| Verificação | Resultado |
|---|---|
| Chave com orçamento de US$ 0,0001, 5 chamadas em sequência | 200 e depois quatro 422; 1 chegou ao provider |
| Chave nova, 8 chamadas simultâneas | um 200 e sete 422; 1 chegou |
| Repetir sem zerar o gasto | só 422, nenhuma chegou |
| Zerar com `/key/update` e `spend: 0`, e repetir | igual à primeira vez |
| Apagar e recriar a chave com o mesmo valor | **continuou recusando**: o gasto antigo permaneceu em memória |
| Limite de 2 por minuto, 4 chamadas | 200, 200, 429, 429; 2 chegaram; voltou a aceitar em 62 s |

O preço por token foi declarado na configuração, a partir da tabela do `provider-fake`. A documentação do LiteLLM veio do context7, que não garante corresponder à versão usada; o que decide aqui é o que foi observado.

---

## TD-01: Onde moram retry e fallback, e quantas tentativas por destino

**Scope:** Repo-wide

**Capability:** Transversal — covers: "Timeout explícito, retry limitado com backoff e fallback técnico em outro provider para toda capacidade, com o máximo de tentativas por destino declarado"; "Troca do modelo físico de uma capacidade alterando só a configuração do gateway e reiniciando só o gateway"

**Context:** A fase 02 deixou 2 retries só no gateway (`gateway-e-refatoracao/TD-04`). O número foi escolhido para imitar a v1, sem fallback. Com até três destinos, cada retry se multiplica pela quantidade deles, e a F1 e a F4 precisam responder em até 15 s.

**Options:**

### Option A: Tudo no gateway, com 1 retry
- Até 2 tentativas por destino, com espera crescente, e nenhum retry depois de timeout. A troca para o outro provider é configuração do gateway. Testado.
- **Pros:** o pior caso da F1 fica em 13,9 s e o da F4, em 10,2 s; trocar destino não toca a aplicação; o número é fácil de declarar e de conferir
- **Cons:** muda o número da fase 02; uma falha passageira de mais de 1 a 2 s já leva ao outro provider

### Option B: Tudo no gateway, com 2 retries
- Mantém o número da fase 02: até 3 tentativas por destino. Testado.
- **Pros:** insiste mais no primário; nada muda no que já existe
- **Cons:** com tudo em `error_429`, a F1 levou 21,1 s e a F4, 15,5 s, acima do limite de 15 s; só um prazo na aplicação as cortaria

### Option C: Retry no gateway e fallback na aplicação
- A aplicação pede o segundo nome lógico quando o primeiro falha. Não testado.
- **Pros:** a aplicação sabe quando a resposta veio de um substituto
- **Cons:** cada feature passa a conhecer a lista de destinos; mudar a política exige reconstruir a aplicação

**Recommendation:** Option A — é a que cabe em 15 s com três destinos. O retry continua em um só lugar, como na TD-04 da fase 02, que recebe uma revisão do número de 2 para 1. A chave da aplicação precisa listar também os destinos de fallback; sem isso, o gateway os pula, e só o log avisa.

**Decision:** A — Tudo no gateway, com 1 retry
**Libraries:** litellm

---

## TD-02: Tempo limite por tentativa e prazo total por feature

**Scope:** Backend

**Capability:** Transversal — covers: "Classificação e extração com prazo total de até 15 s quando o provider trava, e classificação em até 3 s no modo normal"; "Sugestão com o primeiro trecho em até 1,5 s e falha no meio da geração entregue como evento de erro"; "Timeout explícito, retry limitado com backoff e fallback técnico em outro provider para toda capacidade, com o máximo de tentativas por destino declarado"

**Context:** Depende da TD-01. O provider travado segura a conexão por 300 s, e a borda desiste após 30 s sem receber nada. O gateway limita cada tentativa, mas não a soma de tentativas, esperas e destinos.

**Options:**

### Option A: Limite por tentativa no gateway e prazo total na aplicação

| Feature | Por tentativa (gateway) | Prazo total (aplicação) | Pior caso medido |
|---|---|---|---|
| F1 e F4 | 3 s | 12 s | F1 13,9 s sem prazo; com ele, erro em 12,0 s |
| F2 | 3 s sem receber nada | 20 s até o primeiro trecho | 14,5 s |
| F3 | 12 s | 55 s | ver TD-05 |

- **Pros:** o gateway ainda tem tempo de trocar de provider; a aplicação garante o limite mesmo se a configuração do gateway mudar
- **Cons:** dois lugares com tempos, que precisam ser mantidos coerentes; o prazo de 20 s da F2 não foi testado

### Option B: Só o limite por tentativa, no gateway
- A aplicação espera o que o gateway levar.
- **Pros:** um único lugar com tempos
- **Cons:** a F1 chegou a 13,9 s, com 1,1 s de folga e esperas que variam a cada execução; um gateway travado deixaria a aplicação esperando

### Option C: Só o prazo total, na aplicação
- O gateway fica com o tempo padrão, de minutos.
- **Pros:** configuração mínima no gateway
- **Cons:** o provider travado consome o prazo inteiro, e o fallback nunca acontece: a feature falha em um caso que poderia responder

**Recommendation:** Option A — só ela garante ao mesmo tempo o fallback e o limite. O caso normal cabe com folga nos 3 s por tentativa: o large leva até 1,23 s na F1 e na F4. Quando o prazo da aplicação vence, a resposta é 503 com o motivo.

**Decision:** A — Limite por tentativa no gateway e prazo total na aplicação
**Libraries:** litellm, openai

---

## TD-03: Modelo fraco quando não há nenhum large

**Scope:** Repo-wide

**Capability:** Política de modelo fraco decidida por feature, com a evidência observada no provider simulado

**Context:** É decisão de produto: uma resposta pior é melhor que nenhuma, para quem consome esta feature? A evidência completa está em `docs/evidence/large-vs-mini.md`.

| Feature | Diferença do mini para o large | Quem usa a resposta |
|---|---|---|
| F1 Classificar | 0 de 5.000 tickets | o cliente, esperando a confirmação |
| F2 Sugerir | 50 de 50, com menos da metade do texto | um atendente, que edita antes de enviar |
| F3 Relatório | 0 de 34 lotes | um painel interno |
| F4 Extrair | 1.533 de 5.000; em 717, o número da nota fiscal no lugar do pedido | uma automação de troca, sem revisão humana |

**Options:**

### Option A: Mini na F1, na F2 e na F3; falha explícita na F4
- As três respondem com o mini, e a F4 devolve 503. Testado.
- **Pros:** o helpdesk segue atendendo sem nenhum large; a automação não recebe pedido errado
- **Cons:** o atendente recebe um texto mais curto sem saber que veio do modelo fraco

### Option B: Mini só na F1 e na F3; falha na F2 e na F4
- Aceita o mini apenas onde a saída foi idêntica.
- **Pros:** regra simples de defender: nenhuma perda de qualidade medida
- **Cons:** o atendente fica sem nenhuma sugestão, embora um rascunho curto ainda poupe trabalho

### Option C: Nenhuma feature usa o mini
- Sem large, as quatro falham.
- **Pros:** qualidade constante; menos destinos para configurar
- **Cons:** interrompe a F1 e a F3 sem ganho, já que a saída medida é a mesma

**Recommendation:** Option A — segue quem consome a resposta. Na F2 há uma pessoa revisando; na F4, não, e o erro custa frete e estoque. A F1 usa o `gpt-fake-mini`; a F2 e a F3, o `claude-fake-mini`. O provider é simulado, então a igualdade na F1 e na F3 vale para este ambiente e teria de ser medida de novo com modelos reais.

**Decision:** A — Mini na F1, na F2 e na F3; falha explícita na F4

---

## TD-04: Modo de execução de cada feature

**Scope:** Backend

**Capability:** Transversal — covers: "Classificação e extração com prazo total de até 15 s quando o provider trava, e classificação em até 3 s no modo normal"; "Sugestão com o primeiro trecho em até 1,5 s e falha no meio da geração entregue como evento de erro"; "Relatório do mês aceito em até 1 s, acompanhado por status e concluído com os 5.000 tickets, ou em estado de falha com motivo em até 60 s"

**Context:** Hoje as quatro são síncronas. A sugestão leva cerca de 16 s sem mostrar nada, e o relatório do mês termina em 504. Três perguntas decidem cada caso: alguém está esperando agora, cabe no tempo que se tolera e é útil aos poucos?

**Options:**

### Option A: F1 e F4 síncronas, F2 em streaming, F3 assíncrona

| Feature | Alguém espera? | Cabe no tempo? | Útil aos poucos? | Modo |
|---|---|---|---|---|
| F1 | sim, o cliente | sim, cerca de 1,2 s | não, são dois valores | síncrono |
| F2 | sim, o atendente | não, cerca de 17 s | sim, é texto para ler | streaming |
| F3 | não | não, 10 a 30 s ou mais | não, os totais só fecham no fim | 202 e consulta de status |
| F4 | sim, a automação | sim, cerca de 1,2 s | não, o dado precisa estar inteiro | síncrono |

- **Pros:** cada custo aparece só onde resolve um problema; F1 e F4 mantêm o contrato
- **Cons:** três formas de entrega para manter e documentar

### Option B: Como a A, com a F4 também assíncrona
- A automação consulta o resultado depois, já que nenhuma pessoa espera.
- **Pros:** a automação tolera indisponibilidade maior que 15 s
- **Cons:** acrescenta estado e consultas a uma chamada de 1,2 s; muda o contrato de quem já consome

### Option C: F2 assíncrona, no lugar do streaming
- O atendente recebe 202 e a tela consulta até o texto ficar pronto.
- **Pros:** reaproveita o mecanismo da F3; não prende a conexão
- **Cons:** o atendente continua 16 s sem ver nada, que é a dor original, e o primeiro trecho em 1,5 s fica impossível

**Recommendation:** Option A — é a única em que cada modo responde às três perguntas sem estado desnecessário. Atende aos limites medidos: F1 em 1,2 s e o primeiro trecho da F2 em até 1,2 s.

**Decision:** A — F1 e F4 síncronas, F2 em streaming, F3 assíncrona

---

## TD-05: Execução do relatório: estado, lotes simultâneos e prazo total

**Scope:** Backend

**Capability:** Relatório do mês aceito em até 1 s, acompanhado por status e concluído com os 5.000 tickets, ou em estado de falha com motivo em até 60 s

**Context:** Depende da TD-01, da TD-02 e da TD-04. O enunciado dispensa sobreviver a reinício. A tarefa nunca pode ficar presa em `running`, e qualquer serviço novo exige um ADR.

**Options:**

### Option A: No processo da aplicação, 17 lotes simultâneos e prazo de 55 s
- Uma tarefa `asyncio` por relatório e o estado em memória. O primeiro lote que falha cancela os outros. Testado com 12 s por chamada.
- **Pros:** nenhum serviço novo; termina mesmo com o primário travado (45,2 s); o prazo vale para qualquer causa de demora
- **Cons:** reiniciar a aplicação perde as tarefas; só funciona com um processo; com os dois large travados sobra 1 s, então esse caso pode virar falha

### Option B: Igual, com os 34 lotes de uma vez
- Sem controle de quantos rodam juntos. Testado com 15 s por chamada.
- **Pros:** o mais rápido: 10,0 s no normal e 25,3 s com o primário travado
- **Cons:** cerca de 222 mil tokens de uma vez, o que em um provider real tende a esbarrar no limite por minuto; a carga cresce com o período pedido, sem teto

### Option C: Fila e worker separados, com estado persistido
- A aplicação grava o pedido, e outro serviço o processa. Não testado.
- **Pros:** sobrevive a reinício; permite vários processos da aplicação
- **Cons:** ao menos um serviço a mais, com ADR, para um requisito que o enunciado declara fora do escopo

**Recommendation:** Option A — cumpre o prazo com o primário fora do ar e mantém um teto de carga. O protocolo de `ports` passa a ser assíncrono, porque só assim o prazo interrompe as chamadas da aplicação. Desistir não cancela o que já está no provider: até 17 chamadas em andamento ainda são cobradas, o que o ADR deve dizer.

**Decision:** A — No processo da aplicação, 17 lotes simultâneos e prazo de 55 s
**Libraries:** openai

---

## TD-06: Falha da sugestão antes e durante o streaming

**Scope:** Backend

**Capability:** Sugestão com o primeiro trecho em até 1,5 s e falha no meio da geração entregue como evento de erro

**Context:** Depois do primeiro byte, o status 200 já foi enviado. O gateway faz fallback enquanto nenhum texto saiu e repassa o erro depois disso. Falta decidir o que o cliente recebe quando a falha acontece antes de qualquer texto.

**Options:**

### Option A: 503 antes do primeiro trecho, evento `error` depois
- A aplicação espera o primeiro trecho para enviar o cabeçalho. Se nada chegar, responde 503 em JSON, como as outras features. O evento `error` durante o texto foi testado; o 503, não.
- **Pros:** quem olha só o status percebe a falha total; o erro no meio segue o contrato do enunciado
- **Cons:** o cliente trata dois formatos de erro; nada é enviado durante a espera, que chegou a 14,5 s

### Option B: Sempre 200 e evento `error`
- O stream abre na hora, e toda falha vira evento. Testado.
- **Pros:** um só formato de erro para o cliente
- **Cons:** uma indisponibilidade total aparece como 200 em logs e monitoramento

### Option C: Retomar com outro modelo no meio do texto
- O gateway tem uma opção, desligada por padrão, que continua o texto em outro modelo. Não testada.
- **Pros:** o atendente talvez nem perceba a falha
- **Cons:** o enunciado exige que `midstream_error` chegue ao cliente como evento `error`; dois modelos no mesmo texto podem se contradizer

**Recommendation:** Option A — deixa cada falha no lugar em que o HTTP consegue expressá-la. A espera cabe nos 30 s da borda, com o prazo de 20 s da TD-02. O texto já recebido permanece na tela, e o evento usa o formato do enunciado, com `ticket_id` e `message`, sem repassar a mensagem interna do gateway.

**Decision:** A — 503 antes do primeiro trecho, evento `error` depois
**Libraries:** openai

---

## TD-07: Chaves, orçamento, limite e roteiro de governança

**Scope:** Repo-wide

**Capability:** Governança com uma chave com orçamento e outra com limite de requisições, criadas sem passo manual, e recusa antes de chegar ao provider

**Context:** O avaliador vai seguir o roteiro, talvez mais de uma vez. Esgotar a chave da aplicação pararia o helpdesk. Sem preço declarado, o gasto é zero e nada estoura.

**Options:**

### Option A: Limites na chave da aplicação e duas chaves de demonstração
- A chave da aplicação ganha um orçamento mensal e um limite folgados. Outras duas, com valores mínimos, servem ao roteiro. O job `gateway-keys` cria as três e zera o gasto das de demonstração; rodá-lo de novo prepara a repetição. O mecanismo foi testado; o job e os limites na chave da aplicação, não.
- **Pros:** a governança protege o uso real, não só a demonstração; o roteiro se repete sem afetar o helpdesk
- **Cons:** três chaves para manter; se o teto mensal estourar, as quatro features param

### Option B: Só as duas chaves de demonstração têm limites
- A chave da aplicação continua sem teto.
- **Pros:** nenhum risco de o próprio limite parar o helpdesk
- **Cons:** cumpre o critério, mas não limita o gasto de verdade: um relatório pedido em repetição não teria freio

### Option C: Uma chave por feature, cada uma com seu orçamento e limite
- A aplicação usa quatro chaves.
- **Pros:** um relatório caro não consome o orçamento da classificação
- **Cons:** a aplicação passa a escolher a chave por capacidade; mais quatro segredos e valores sem evidência que os sustente

**Recommendation:** Option A — é a única que limita o gasto real com o mesmo mecanismo da demonstração. Valores propostos: orçamento de US$ 0,0001 e limite de 2 por minuto nas chaves de demonstração, já testados. Na da aplicação, o teto da TD-09 e 600 requisições por minuto, bem acima das 34 a 68 chamadas de um relatório. No roteiro, o gasto é zerado com `spend: 0`, porque apagar e recriar a chave não funciona. Quem repetir o limite precisa esperar cerca de 1 minuto.

**Decision:** A — Limites na chave da aplicação e duas chaves de demonstração
**Libraries:** litellm

**Revisions:**
- 2026-12-31 — Quando o gateway recusa a chave da aplicação, por orçamento ou por limite de requisições, a F1, a F2 e a F4 respondem 503 com motivo genérico, e a F3 termina em estado de falha com o motivo equivalente. A causa exata vai só para o log. Rationale: quem usa o helpdesk não tem como agir sobre o orçamento; quem opera encontra a causa no log.
- 2026-12-31 — O gateway declara o preço por token de cada modelo simulado, com os valores da tabela do `provider-fake`, os mesmos dos testes da pesquisa. Rationale: sem preço o gasto fica em zero e nada é recusado; outra tabela obrigaria a recalcular os US$ 0,0001 e os US$ 100.

---

## TD-08: Testes da versão final

**Scope:** Repo-wide

**Capability:** Transversal — covers: "Testes da versão final para o contrato novo e medição da `main` sem componente na zona de dor fora das exceções declaradas"; "README com todas as seções obrigatórias e fluxo do avaliador conferido em um clone limpo"

**Context:** F2 e F3 mudam de contrato, então parte da suíte de caracterização deixa de valer na `main`. As tags guardam a versão antiga. Hoje nenhum teste automatizado cobre falha do provider, que é o que o avaliador vai provocar.

**Options:**

### Option A: Atualizar a caracterização e criar uma suíte de resiliência
- `tests/characterization/` passa a descrever o contrato novo da F2 e da F3, com F1 e F4 intactas. Uma pasta nova, `tests/resilience/`, provoca as falhas pelo `/admin/failures` e confere `/admin/calls`.
- **Pros:** cada linha da tabela de fallback do README ganha um teste que a sustenta; o conteúdo do texto e do relatório continua comparado com o da v1
- **Cons:** cenários de falha são lentos e não podem rodar ao mesmo tempo, porque o modo de falha vale para o provider inteiro

### Option B: Atualizar a caracterização e conferir as falhas à mão
- Os cenários de falha ficam como comandos no README.
- **Pros:** menos código; o avaliador usa os mesmos comandos
- **Cons:** uma mudança na configuração do gateway pode quebrar o fallback sem que nada acuse, como aconteceu no laboratório com o acesso da chave

### Option C: Congelar a caracterização e criar uma suíte nova para a `main`
- A pasta antiga fica como registro, e `tests/contract/` cobre as quatro features.
- **Pros:** o comportamento antigo continua visível na `main`
- **Cons:** deixa na `main` testes que falham de propósito, e as tags já cumprem esse papel

**Recommendation:** Option A — o fallback pulado em silêncio mostra que esse mecanismo precisa de teste automatizado. A medição da `main` repete o procedimento da `v2-decoupled`, e o clone limpo roda as duas suítes.

**Decision:** A — Atualizar a caracterização e criar uma suíte de resiliência

---

## TD-09: Providers aceitos e teto mensal de gasto com IA

**Scope:** Repo-wide

**Capability:** ADRs mínimos do requisito 7, cobrindo os níveis corporativa, solução e software

**Context:** O requisito 7 pede ao menos uma decisão de nível corporativo. Ela limita as outras: o fallback técnico só existe se a empresa aceitar mais de um provider, e a chave da aplicação precisa de um teto (TD-07). Um relatório do mês custa cerca de US$ 0,85 no large. Não há dado de volume real, então o teto é uma premissa.

**Options:**

### Option A: Dois providers aceitos e teto de US$ 100 por mês
- OpenAI e Anthropic, sempre pelo gateway. O teto cobre cerca de 117 relatórios do mês inteiro, sem contar as outras features.
- **Pros:** sustenta o fallback entre providers; o teto é aplicado pelo próprio gateway
- **Cons:** dois contratos e duas políticas de dados para acompanhar; o valor precisa ser revisto com uso real

### Option B: Dois providers aceitos, sem teto
- O gasto é só acompanhado.
- **Pros:** o helpdesk nunca para por orçamento
- **Cons:** o primeiro sinal de um uso anormal é a fatura

### Option C: Um provider principal, com o outro só em emergência aprovada
- **Pros:** um só contrato no dia a dia
- **Cons:** o fallback automático exigido pelo requisito 5 deixa de ser possível

**Recommendation:** Option A — é a única coerente com o fallback automático e com um limite de gasto que funcione. O valor é seu: troque os US$ 100 pelo que fizer sentido para o cenário.

**Decision:** A — Dois providers aceitos e teto de US$ 100 por mês

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Repo-wide | Retry e fallback, e tentativas por destino | A: tudo no gateway, com 1 retry | A |
| TD-02 | Backend | Tempo limite por tentativa e prazo total | A: tentativa no gateway, total na aplicação | A |
| TD-03 | Repo-wide | Modelo fraco sem nenhum large | A: mini na F1, F2 e F3; falha na F4 | A |
| TD-04 | Backend | Modo de execução de cada feature | A: F1 e F4 síncronas, F2 streaming, F3 assíncrona | A |
| TD-05 | Backend | Execução do relatório | A: no processo, 17 lotes, prazo de 55 s | A |
| TD-06 | Backend | Falha antes e durante o streaming | A: 503 antes do primeiro trecho, evento `error` depois | A |
| TD-07 | Repo-wide | Chaves, orçamento, limite e roteiro | A: limites na aplicação e duas chaves de demonstração | A |
| TD-08 | Repo-wide | Testes da versão final | A: caracterização atualizada e suíte de resiliência | A |
| TD-09 | Repo-wide | Providers aceitos e teto mensal | A: dois providers e US$ 100 por mês | A |
