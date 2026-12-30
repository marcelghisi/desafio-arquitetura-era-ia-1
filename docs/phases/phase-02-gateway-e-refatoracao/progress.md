# phase-02-gateway-e-refatoracao — Progress

**Status:** in_progress
**SIs:** 3/12 completed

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
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.5 — Medir o piloto e revisar o plano (parada humana)
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.6 — Migrar `extraction`
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.7 — Migrar `suggestion`
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.8 — Migrar `report` e `tickets`
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.9 — Remover `llm`, `config` e `schemas`
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.10 — Registrar as decisões em ADRs
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.11 — Atualizar o README e desenhar a arquitetura da fase 2
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-02.12 — Medir e marcar a `v2-decoupled` (parada humana)
- **Status:** pending
- **Tests:** —
- **Observations:** none

