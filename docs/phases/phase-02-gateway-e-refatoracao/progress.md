# phase-02-gateway-e-refatoracao — Progress

**Status:** in_progress
**SIs:** 2/12 completed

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
- **Status:** pending
- **Tests:** —
- **Observations:** none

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

