# phase-01-linha-de-base — Progress

**Status:** in_progress
**SIs:** 6/10 completed

### SI-01.1 — Registrar as dores do relatório e da sugestão
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - README do enunciado substituído; o texto original segue em `docs/ENUNCIADO.md`.
  - Relatório do mês: 504 em 30,0 s; os 34 lotes terminaram 311 s depois do corte.
  - `.env` criado a partir de `.env.example` (ignorado pelo git).

### SI-01.2 — Registrar as dores da queda de provider e da troca de modelo
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - `error_500` testado nos dois providers; `timeout`, só na classificação.
  - Padrão medido nos SDKs instalados (openai 3.19.0, anthropic 1.8.0): 600 s e 2 novas tentativas. As versões são fixadas em `app/requirements.txt`.
  - Troca de modelo desfeita; `git diff upstream/main -- app` vazio.

### SI-01.3 — Comparar large e mini nas quatro tarefas
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Duas execuções completas deram os mesmos números; a última levou 67 s, com 240 chamadas simultâneas.
  - Além do plano: as diferenças da extração são separadas em campo perdido, inventado e trocado.
  - Achado para o ADR de fallback: nos 717 tickets que citam nota fiscal e pedido, o mini sempre devolve o número da nota fiscal.
  - O README ainda não cita o script; isso está previsto na SI-01.10.

### SI-01.4 — Preparar a execução da suíte de caracterização
- **Status:** completed
- **Tests:** no tests
- **Observations:**
  - Sem casos ainda, o comando termina com código 5 em 5 s; o contêiner alcança a borda por `host.docker.internal`.
  - Verificado só no Docker Desktop para macOS; Linux não verificado.
  - O `run --rm` remove o contêiner, mas deixa a rede `helpdesk-characterization_default`.

### SI-01.5 — Fixar classificação e extração
- **Status:** completed
- **Tests:** 8 passing
- **Observations:**
  - Prova de detecção feita em cópias fora do repositório, com 4 valores esperados alterados; cada um fez falhar só o caso correspondente.
  - `conftest.py` ganhou `register_assert_rewrite("checks")`, para a falha mostrar a diferença entre os corpos.

### SI-01.6 — Fixar sugestão e relatório
- **Status:** completed
- **Tests:** 16 passing (suíte completa; 8 desta SI)
- **Observations:**
  - Valores esperados capturados duas vezes, com `/admin/reset` entre elas; as capturas são iguais entre si e às do research.
  - Prova de detecção em 3 cópias fora do repositório: uma letra na sugestão, os exemplos de um tema e uma contagem.

### SI-01.7 — Marcar a tag `v1-coupled` (parada humana)
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-01.8 — Calcular a métrica de acoplamento
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-01.9 — Gerar o gráfico A × I
- **Status:** pending
- **Tests:** —
- **Observations:** none

### SI-01.10 — Medir e versionar a `v1-coupled`
- **Status:** pending
- **Tests:** —
- **Observations:** none
