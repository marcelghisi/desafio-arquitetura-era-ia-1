# phase-03-resiliencia-e-modos — Progress

**Status:** completed
**SIs:** 10/10 completed

### SI-03.1 — Configurar retry, timeout e fallback no gateway
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Primário em `error_500`: as quatro features responderam pelo large do outro provider, com 2 chamadas no primário antes.
  - Dois large em `error_500`: classificação, sugestão e relatório atendidos pelo mini declarado; a extração falhou com 500 depois de 2 + 2 chamadas, sem nenhuma ao mini.
  - Primário em `timeout`: classificação e extração em 4,1 s, com 1 chamada no primário.
  - Cooldown na 1.108.36: cinco pedidos seguidos em `error_500`, `timeout` e `error_429`, e 20 simultâneos em `error_500`, mantiveram a mesma sequência de chamadas. `disable_cooldowns` não foi necessário. O relatório com 17 lotes simultâneos ainda precisa confirmar isso, na SI-03.5.
  - Suíte de caracterização 16/16, sem alteração.
  - Sugestão e relatório com o primário em `timeout` não foram medidos: ainda são síncronos, e os limites valem para o modo final das SI-03.4 e SI-03.5.

### SI-03.2 — Aplicar orçamento e limite de requisições
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Orçamento: a primeira requisição passa e as seguintes recebem 422. Limite: as duas primeiras passam e as seguintes recebem 429. Nenhuma recusa aumentou `/admin/calls`.
  - `docker compose run --rm gateway-keys` zerou o gasto da chave de demonstração, e o roteiro se repetiu. O gasto da chave da aplicação ficou igual, inclusive depois de nova subida, e a data de renovação mensal não mudou.
  - 68 chamadas com a chave da aplicação, 17 por vez, passaram sem recusa: é o relatório do mês com uma repetição por lote. O relatório real do mês será conferido na SI-03.5.
  - Suíte de caracterização 16/16, sem alteração. O serviço `app` só recebe `GATEWAY_API_KEY` e `GATEWAY_BASE_URL`.
  - As duas chaves de demonstração só acessam `ticket-classification`, sem fallback.
  - Um `.env` anterior a este passo precisa das duas variáveis novas. Sem elas, o compose para e pede para recriar o arquivo. Os testes usaram os valores do `.env.example`, exportados no terminal, porque o agente não lê nem altera o `.env`.

### SI-03.3 — Tornar `ports` assíncrono e dar prazo à classificação e à extração
- **Status:** completed
- **Tests:** 15 unitários e 16 de caracterização passando
- **Observations:**
  - F1 no modo normal: 1,12 a 1,15 s em cinco pedidos pela borda.
  - Dois providers em `timeout`: 503 em 9,1 s na F1 e 6,1 s na F4. Em `error_500`: 6,5 s e 4,3 s. Nenhum 504 da borda.
  - Dois providers em `error_429`: a F1 atingiu o prazo e respondeu 503 em 12,0 s, com a mensagem de prazo; a F4 respondeu em 9,9 s. É o único cenário medido que chega ao prazo da aplicação.
  - Gateway parado: 503 em 0,2 s, e `GET /health` continuou em 200.
  - Limites da chave da aplicação, que a pesquisa não tinha testado: orçamento esgotado e 1 requisição por minuto, ajustados no gateway só para o teste, viraram 503 genérico. O job `gateway-keys` restaurou os valores.
  - No log, orçamento aparece com status 422 e limite com 429. Os dois providers em `error_429` também aparecem como 429; para separar esse caso do limite da chave, é preciso olhar `/admin/calls` ou o log do gateway.
  - Uma resposta do modelo que não seja JSON continua virando 500 na F1 e na F4, como na v1. O catálogo de erros do plano não prevê esse caso.

### SI-03.4 — Entregar a sugestão em streaming
- **Status:** completed
- **Tests:** 25 unitários e 16 de caracterização passando
- **Observations:**
  - Primeiro trecho em 0,82 a 0,84 s pela borda. O teste de caracterização exige até 1,5 s e antes da metade do tempo total, e compara o texto completo com o esperado da v1, sem mudar o arquivo de `expected/`.
  - Primário em `midstream_error`: 150 trechos e um único evento `error`, sem `end`. Não houve troca de modelo depois do primeiro trecho.
  - Os dois providers fora: 503 antes de qualquer trecho, em 7,2 s com `error_500`, 9,1 s com `timeout` e 14,9 s com `error_429`. Nenhum 504 da borda.
  - Gateway derrubado no meio da geração: o cliente também recebe o evento `error`.
  - Quando o cliente desiste, a chamada no provider termina junto (0,9 s em vez de cerca de 16 s), sem gerar o resto do texto.
  - Os prazos de 20 s, até o primeiro trecho e em silêncio, foram provados só em teste unitário, com o tempo reduzido. Nenhum cenário do provider simulado chega a eles.
  - Zona de dor vazia.

### SI-03.5 — Entregar o relatório de forma assíncrona
- **Status:** completed
- **Tests:** 33 unitários e 19 de caracterização passando
- **Observations:**
  - Mês inteiro no modo normal: 202 em menos de 0,01 s, `done` em 21,5 s, `total_tickets` 5000 e 34 chamadas `topics`. A F1, pedida dez vezes durante o relatório, levou no máximo 1,30 s.
  - Primário em `error_500`: `done` em 25,1 s, com 68 chamadas no primário e 34 no equivalente. Primário em `timeout`: `done` em 44,3 s, com 34 e 34. Com 17 lotes simultâneos, o cooldown do gateway também não mudou o número de chamadas.
  - Dois providers em `error_500`: `failed` com motivo em 7,1 s. Em `timeout`: 37,3 s.
  - Dois large em `timeout`, com o mini de pé, não foi medido nesta fase; na pesquisa terminou em 54,0 s, a 1 s do prazo.
  - `progress` avança em saltos: os 17 primeiros lotes terminam quase juntos.
  - Os pedidos ficam na memória até a aplicação reiniciar, sem limpeza; o plano não prevê uma.
  - Zona de dor vazia. Nenhum 504 da borda.

### SI-03.6 — Automatizar os cenários de falha em `tests/resilience/`
- **Status:** completed
- **Tests:** 14 de resiliência, 19 de caracterização e 33 unitários passando
- **Observations:**
  - Duas execuções completas em sequência, sem espera manual: 14/14 nas duas, em 3 min 22 s cada. Ao final, todos os modelos em `normal`.
  - Teste contrário: sem os fallbacks na lista da chave, os três cenários de `error_500` de `test_fallback.py` falharam. A alteração foi desfeita.
  - **Correção na SI-03.2:** zerar o gasto da chave de demonstração logo depois de usá-la às vezes não funcionava. O gateway grava o gasto no banco a cada 10 a 15 s, e o gasto pendente reaparecia. O job agora espera 16 s antes de zerar, só quando a chave já existe. Uma nova subida do ambiente demora esses 16 s a mais; a primeira, não.
  - **Desvio do plano:** o comando da suíte é `docker compose -f compose.yaml -f tests/resilience/compose.yaml run --rm resilience`. O compose isolado do plano não alcançaria a porta 4000, publicada só em `127.0.0.1`, a partir de um contêiner no Linux, nem leria o `.env` da raiz.
  - Dois large em `timeout`, com o mini de pé, foi medido com um lote do relatório e nas outras três features: segue a tabela de fallback. Com o mês inteiro, continua sem medição nesta fase.
  - Verificado só em macOS, com Docker Desktop.

### SI-03.7 — Medir a `main`
- **Status:** completed
- **Tests:** 37 do script de métrica passando
- **Observations:**
  - Candidato medido: `36a22b0`, em um checkout isolado com `git worktree`. `app/helpdesk/` não pode mudar depois dele; se mudar, a medição é refeita.
  - Zona de dor vazia. O script e os testes dele não mudaram desde a `v2-decoupled`.
  - As medições de `v1-coupled` e `v2-decoupled`, refeitas a partir das tags, são idênticas às versionadas, CSV e gráfico.
  - Diferença para a `v2-decoupled`: `ports` passou de A = 1,00 e D = 0,00 para A = 0,67 e D = 0,33, porque ganhou a exceção `ModelUnavailable`, que é concreta, e `main` passou a importá-lo. Os demais não mudaram.
  - `classification`, `extraction`, `gateway`, `report`, `suggestion` e `tickets` continuam no limite, com I = 0,50 e D = 0,50: um segundo importador de qualquer um deles o põe na zona de dor.

### SI-03.8 — Registrar as decisões da fase em ADRs
- **Status:** completed
- **Tests:** no tests (documentos); os blocos de evidência dos nove ADRs foram executados como estão escritos, menos a suíte de resiliência do 0008, executada na SI-03.6, e a parada do banco do 0003, medida com um script equivalente
- **Observations:**
  - Criados 0006 (corporativa), 0007, 0008 e 0009 (solução). O 0005 (software) foi concluído com a medição da `main`.
  - Corrigidos nos ADRs da fase 02: retries de 2 para 1, 503 no lugar de 500, porta 4000 publicada em `127.0.0.1`, três chaves no banco e a espera de 16 s do job. A evidência de retries do 0002 saiu, porque agora está no 0008.
  - O comando de subida sem internet do 0001 passou a tirar também a porta do gateway, que conflitaria com o ambiente principal.
  - Medido nesta fase: um relatório do mês custa US$ 0,8488 (34 chamadas). Depois de uma falha, ainda chegaram 1 e 2 chamadas ao provider, em duas execuções; o limite de 17 é o número de lotes simultâneos, não um valor observado.
  - Repetir o roteiro do 0009 em menos de um minuto faz a chave de limite recusar todas as requisições. O ADR avisa.
  - `app/helpdesk/` não mudou desde o candidato medido, `36a22b0`.

### SI-03.9 — Concluir o README e desenhar a arquitetura da fase 3
- **Status:** completed
- **Tests:** no tests (documentação); 33 unitários passando pelo comando do README
- **Observations:**
  - As dez seções obrigatórias estão no README. "Como rodar" e "Fluxos" vêm antes do diagnóstico, que é longo e vale só para a `v1-coupled`.
  - Executados como estão escritos: Fluxos, Tabela de fallback, Troca de modelo, Roteiro de governança e testes unitários. A troca apareceu em `/admin/calls`, o horário de início de `app` não mudou, e a configuração voltou ao large.
  - Os comandos do diagnóstico da v1 não foram repetidos nesta fase; o texto não mudou. Subida, caracterização e métrica pelo README serão conferidas no clone limpo, na SI-03.10.
  - `phase3` tem seis visões. `likec4 validate` passa sem avisos, e os 13 imports desenhados são os do código.
  - A pedido do usuário, o README explica o tradeoff do I = 0,50 e mostra as imagens do C4 e da zona de dor. `phase3/png/` ganhou três cópias em PNG dos gráficos da métrica; se a medição mudar, elas precisam ser exportadas de novo.
  - O aspecto visual dos PNGs não foi conferido pelo agente: um hook de segredos corrompeu a leitura das imagens. Precisa de um olhar humano.

### SI-03.10 — Conferir a entrega em um clone limpo (parada humana)
- **Status:** completed
- **Tests:** no clone limpo do commit `7591eec`: 14 de resiliência, 19 de caracterização, 33 unitários e 37 do script de métrica passando
- **Observations:**
  - **Subida:** `cp .env.example .env && docker compose up -d --build --wait`, com volume vazio, terminou com código 0 em 21 s, e `/health` respondeu 200 em seguida. As imagens base já estavam na máquina.
  - **Diagnóstico e caracterização:** `app/` da `v1-coupled` igual ao do `upstream/main`; `tests/characterization/` igual nas duas tags; suíte original 16/16 em cada tag, em projetos isolados. As quatro dores estão no README, mas os comandos do diagnóstico não foram repetidos nesta fase.
  - **Métrica:** as três medições, refeitas pelo README, não geraram diferença no git. Zona de dor vazia na versão final. Só `main` importa `gateway`.
  - **Gateway:** nenhum modelo nem chave de provider em `app/` ou no serviço `app`. A troca de modelo apareceu em `/admin/calls` sem reiniciar `app`. Governança: 200 e três 422; dois 200 e dois 429; 3 chamadas ao provider. Fallback com um provider fora e com os dois large fora conferido pela suíte de resiliência.
  - **Fluxos, pela borda:** F1 em 1,1 s; F1 com o primário travado em 4,1 s; F2 com o primeiro byte em 0,8 s, de 17,2 s; F3 aceita em menos de 0,01 s e concluída com 5000 tickets. Os dois providers em `error_500`: relatório em `failed` com motivo, dentro dos 60 s que a suíte exige. `midstream_error`: um evento `error`. Nenhum 504 na borda do clone.
  - **Decisões e README:** nove ADRs, com os três níveis; as dez seções obrigatórias; nenhum link quebrado. `gateway-db` e `gateway-keys` têm ADR.
  - **Não verificado:** Linux; e o relatório do mês inteiro com os dois large travados.
  - **Depois do merge:** a `main` (`6c3e18b`) tem o mesmo conteúdo do commit conferido, sem squash; as duas tags estão no histórico e publicadas; a medição de um checkout dela não gerou diferença.
