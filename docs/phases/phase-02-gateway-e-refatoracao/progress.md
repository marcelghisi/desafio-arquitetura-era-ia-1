# phase-02-gateway-e-refatoracao — Progress

**Status:** completed
**SIs:** 12/12 completed

### SI-02.1 — Escrever o plano de refatoração
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Linha de base verificada em execução: suíte 16/16 em 43 s, 3 tentativas por feature em `error_500`, medição repetida idêntica à versionada.
  - A seção de handoff tem a estrutura; as linhas entram a partir do primeiro passo que altera código.

### SI-02.2 — Subir o gateway e o banco no compose
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Subida em 18 s com o volume vazio e imagens já baixadas; segunda subida, mantendo o volume, também com código 0.
  - Pelo gateway, com o provider em `error_500`: 3 chamadas por capacidade e erro em 4,2 a 5,2 s. Depois do reset, as quatro voltaram a responder na primeira chamada.
  - Suíte 16/16, com `app/` igual à `v1-coupled`.
  - A porta 4000 não é publicada no host; o gateway só é alcançado de dentro do compose.
  - `.env` criado antes desta fase precisa das três variáveis novas. Sem elas, o compose para e pede para recriar o arquivo. O README trata disso na SI-02.11.
  - Verificado só em macOS (arm64), com Docker Desktop.

### SI-02.3 — Criar a chave da aplicação sem passo manual
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Volume vazio: chave criada. Segunda subida: chave atualizada. As duas com código 0, e uma só chave no banco.
  - A chave chama as quatro capacidades; modelo fora da lista recebe 403, chave inválida e `/key/generate` recebem 401, sem nenhuma chamada ao provider.
  - Uma lista de capacidades alterada no gateway volta ao valor do script na execução seguinte.
  - Trocar `GATEWAY_API_KEY` no `.env` cria uma chave nova, mas não revoga a antiga. Só um volume novo ou a remoção manual a elimina.
  - Até a SI-02.9, o `env_file` ainda entrega ao `app` todas as variáveis do `.env`, inclusive a master key e a senha do banco do gateway.
  - Suíte 16/16, com `app/` igual à `v1-coupled`.

### SI-02.4 — Migrar o piloto: `classification`
- **Status:** completed
- **Tests:** 3 unitários e 16/16 na suíte de caracterização
- **Observations:**
  - `TK-00042` com o mesmo corpo da v1, byte a byte, e uma linha `classify` em `gpt-fake-large`.
  - OpenAI em `error_500`: HTTP 500 em 4,4 s, com 3 chamadas ao provider. Gateway parado: F1 com 500 imediato e as outras três com 200.
  - Métrica: `config` (D 1,00), `schemas` (D 1,00) e `llm` (D 0,75) continuam na zona de dor; `classification` e `gateway` ficam em I = 0,50.
  - `config.CLASSIFICATION_MODEL` ficou sem uso; sai com o arquivo na SI-02.9.
  - `ports.TicketSource` ainda não tem quem o use; entra em uso na SI-02.8.

### SI-02.5 — Medir o piloto e revisar o plano (parada humana)
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Medição e revisão 1 escritas em `docs/refactoring-plan.md`. O usuário aprovou a revisão em 2026-12-31.

### SI-02.6 — Migrar `extraction`
- **Status:** completed
- **Tests:** 7 unitários (4 novos) e 16/16 na suíte de caracterização
- **Observations:**
  - `TK-00002`, com nota fiscal 530720 e pedido #605065: `order_number` igual a `#605065`, com uma linha `extract` em `gpt-fake-large`.
  - OpenAI em `error_500`: HTTP 500 em 5,1 s, com 3 chamadas ao provider.
  - Métrica: `extraction` em I = 0,50 e D = 0,50; `llm` com 2 dependentes e D 0,67; `config` e `schemas` com D 1,00.

### SI-02.7 — Migrar `suggestion`
- **Status:** completed
- **Tests:** 16/16 na suíte de caracterização; os 7 unitários continuam passando
- **Observations:**
  - `TK-00042` com a resposta igual à da v1, byte a byte (2.586 bytes), e uma linha `suggest` em `claude-fake-large`, com `stream: false`.
  - Anthropic em `error_500`: HTTP 500 em 4,4 s, com 3 chamadas ao provider.
  - Métrica: `suggestion` em I = 0,50 e D = 0,50; `llm` com um dependente, no limite e fora da zona de dor; `config` e `schemas` com D 1,00.

### SI-02.8 — Migrar `report` e `tickets`
- **Status:** completed
- **Tests:** 16/16 na suíte de caracterização; os 7 unitários continuam passando
- **Observations:**
  - Dois lotes, um lote e período vazio: respostas iguais às da v1, byte a byte, com 2, 1 e 0 chamadas `topics` em `claude-fake-large`. Os lotes continuam em sequência.
  - Anthropic em `error_500`: HTTP 500 em 4,2 s, com 3 chamadas ao provider.
  - Métrica: `report` e `tickets` em I = 0,50 e D = 0,50; `llm` sem dependentes; `config` e `schemas` com um dependente e D 1,00.
  - O relatório longo continua terminando em 504 na borda, como na v1; é assunto da fase 03. Não foi medido de novo neste passo.

### SI-02.9 — Remover `llm`, `config` e `schemas`
- **Status:** completed
- **Tests:** 16/16 na suíte de caracterização e 7 unitários, sem alteração
- **Observations:**
  - Nenhum componente na zona de dor. `ports` com A = 1,00 e D = 0,00; as features, `tickets` e `gateway` em I = 0,50 e D = 0,50, no limite.
  - Sem o `env_file`, `app` recebe só `GATEWAY_BASE_URL` e `GATEWAY_API_KEY`, no contêiner e em `docker compose config`. O pacote `anthropic` saiu da imagem.
  - As buscas por modelo físico e por chave de provider em `app/` não retornam nada.
  - Provider em `error_500`: HTTP 500 em 4,5 a 5,1 s, com 3 chamadas em cada feature.
  - O diagnóstico do README cita linhas de `llm.py` e `config.py`, que agora só existem na `v1-coupled`. Ajustar na SI-02.11.

### SI-02.10 — Registrar as decisões em ADRs
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - ADRs 0001 a 0005. Os blocos de evidência foram extraídos dos arquivos e executados; na queda do banco, a medição foi feita com chamadas repetidas.
  - Sem o `gateway-db`, a chave vale enquanto está em cache (200 até 47 s, 500 aos 57 s). Com o banco de volta, 200 em 17 s, sem reiniciar o gateway. Uma medição de cada.
  - O gateway encerra se `gateway/config.yaml` sumir durante a subida, o que acontece quando um editor substitui o arquivo. Salve antes de reiniciar.

### SI-02.11 — Atualizar o README e desenhar a arquitetura da fase 2
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - README e `docs/architecture/phase2/` escritos. O clone foi feito pelo usuário, porque o hook do ambiente bloqueia `git clone` para o agente.
  - Clone limpo do commit `0bdf140`, sem volumes antigos: `docker compose up -d --build --wait` com código 0 e `/health` com `{"status":"ok"}` logo em seguida. Nele, 16/16 na suíte, 7 unitários e 37 testes da métrica.
  - Instruções do README para rodar a v1 em pasta à parte e voltar: conferidas nesse clone.
  - Em um projeto compose separado, com volumes vazios: subida com código 0 em 20 s, com as imagens já baixadas, e `/health` em 200.
  - Troca de modelo com os comandos do README: a chamada seguinte foi para `gpt-fake-mini`, e o início de `app` não mudou. A configuração voltou ao large.
  - Troca para o outro provider: a classificação foi atendida por `claude-fake-large` só com mudança em `gateway/config.yaml`.
  - `likec4 validate` sem avisos. Os 12 imports da visão de acoplamento são os do código; só o gateway aponta para os providers. O layout dos PNGs não foi conferido visualmente.

### SI-02.12 — Medir e marcar a `v2-decoupled` (parada humana)
- **Status:** completed
- **Tests:** 16/16 na suíte, 7 unitários e 37 testes da métrica, no clone limpo do commit `0bdf140`; o candidato `1f7877c` só acrescenta documentação
- **Observations:**
  - Medição oficial sobre um checkout do commit candidato `1f7877c`: nenhum componente na zona de dor.
  - Tag anotada `v2-decoupled` criada no commit `bca97e2`, com aprovação do usuário. Só local, sem push.
  - Medição repetida sobre um checkout da tag: arquivos idênticos. Suíte em 16/16 e 7 unitários no ambiente construído a partir desse commit.

