---
scope_type: phase
related_phases: [1]
status: decided
date: 2026-12-30
scope_description: "Suíte de caracterização (biblioteca, execução, asserções e períodos da F3) e script de métrica (imports e gráfico) da fase 01, e evidência do diagnóstico e da comparação large/mini"
---

# Technical Decisions — Linha de base: caracterização, métrica e evidência

_Subprojects in scope:_

- `tests/` — a criar; recebe a suíte de caracterização (TD-01 a TD-04)
- `metrics/` — a criar; recebe o script de acoplamento e os resultados (TD-05 a TD-07) e, conforme a TD-08, o de comparação dos modelos
- `app/` — sem decisão: só é observado e medido, e fica idêntico ao repositório base
- `gateway/` — sem decisão: entra na fase 02

Não há frontend.

## Evidência usada

Medições de 2026-12-30, em um clone descartável fora do repositório, com o compose original e o provider em modo `normal`. Tempos medidos pela borda (`localhost:8000`).

| Período da F3 | Tickets | Lotes | Tempo | Status |
|---|---|---|---|---|
| 2026-07-01 a 2026-07-02 | 0 | 0 | 0,1 s | 200, `topics: []` |
| 2026-07-31 a 2026-08-01 | 137 | 1 | 9,8 s | 200 |
| 2026-08-01 | 137 | 1 | 9,9 s | 200 |
| **2026-08-18** | 157 | 2 | 13,1 s | 200 |
| 2026-08-27 (dia com mais tickets) | 186 | 2 | 18,8 s | 200 |
| 2026-08-01 a 2026-08-02 | 274 | 2 | 19,7 s | 200 |
| 2026-08-27 a 2026-08-28 | 361 | 3 | 28,1 s | 200 |
| 2026-08-01 a 2026-08-03 | 443 | 3 | 29,6 s | 200, a 0,4 s do corte |

- **Determinismo:** todos os casos rodaram duas vezes, com corpos idênticos.
- **Outras features:** F1 e F4 levam cerca de 1,2 s; a F2 leva 16,0 s.
- **Erro de entrada:** campo ausente ou vazio devolve 422 com `detail` em lista. Período invertido devolve 422 com `{"detail": "A data inicial é posterior à data final"}`.
- **Provider em `error_500`:** as quatro features devolvem 500 com o texto `Internal Server Error` em cerca de 1,4 s, após 3 tentativas cada em `/admin/calls`.
- **Versões na imagem da aplicação:** `fastapi 0.115.6` é fixada no `requirements.txt`. `pydantic 2.14.4` não é: veio como dependência indireta e pode mudar em outro build.

Comparação large/mini pela API HTTP do provider (`localhost:8090`), com 250 chamadas simultâneas. Durou 64 s no total:

| Tarefa | Entradas | Saídas diferentes | Detalhe |
|---|---|---|---|
| `classify` | 5.000 tickets | 0 | — |
| `extract` | 5.000 tickets | 1.533 (30,7%) | 717 com pedido diferente, 953 com produto diferente |
| `topics` | 34 lotes de 150 | 0 | contagens e exemplos iguais |
| `suggest` | 50 tickets | 50 | em média 2.429 caracteres no large e 1.066 no mini |

Executar `provider-fake/app/tasks.py` direto, sem HTTP, deu os mesmos totais em `classify` e `extract`, e 5.000 diferenças em `suggest`, em 0,2 s.

O context7 não estava disponível nesta sessão. As versões vêm do PyPI, e o comportamento das opções marcadas como testadas foi observado em execução.

---

## TD-01: Biblioteca da suíte de caracterização

**Scope:** Backend

**Capability:** Suíte de caracterização em `tests/characterization/` que fixa o corpo das respostas das quatro features pela API HTTP, com ao menos um erro de entrada por feature e um único comando de execução

**Context:** A suíte só fala HTTP com a borda, e precisa ser a mesma nas duas tags. Nada dela pode importar código de `app/`, porque a estrutura interna muda na fase 02.

**Options:**

### Option A: pytest + httpx
- Testes parametrizados que chamam a borda com `httpx`. Testado com `pytest 9.2.0` e `httpx 0.29.0`.
- **Pros:** mesma dupla dos testes do `provider-fake`; mostra a diferença entre os corpos quando falha; `httpx` lê streaming, o que ajuda nos testes da `main` na fase 03
- **Cons:** duas dependências para instalar e fixar

### Option B: unittest + urllib (biblioteca padrão)
- Mesmos casos, sem dependência externa.
- **Pros:** nada para instalar; roda em qualquer Python recente
- **Cons:** `urllib` trata 4xx como exceção, o que exige código auxiliar; parametrização mais limitada; ler SSE na fase 03 vira código próprio

### Option C: Tavern
- Casos descritos em YAML, executados como plugin do pytest (versão atual 4.1.0; não testada).
- **Pros:** casos legíveis como contrato
- **Cons:** mais dependências transitivas; o texto longo da F2 e as listas da F3 ficam ruins em YAML; sintaxe nova para poucos casos

**Recommendation:** Option A — segue o padrão que o repositório base já usa e atende também à fase 03, ao custo de duas dependências fixadas.

**Decision:** A — pytest + httpx
**Libraries:** pytest, httpx

---

## TD-02: Forma de execução da suíte

**Scope:** Repo-wide

**Capability:** Suíte de caracterização em `tests/characterization/` que fixa o corpo das respostas das quatro features pela API HTTP, com ao menos um erro de entrada por feature e um único comando de execução

**Context:** O enunciado exige um único comando contra a aplicação no compose, e só garante Docker e Git na máquina do avaliador. A resposta afeta README, compose e suíte. O enunciado também pede um ADR para todo serviço do compose além de `provider-fake`, `edge`, `app` e `gateway`. Depende da TD-01.

**Options:**

### Option A: Compose próprio da suíte
- `docker compose -f tests/characterization/compose.yaml run --rm characterization`, com `python:3.12-slim`, a pasta montada somente para leitura e acesso à borda por `host.docker.internal`. Testado no Docker Desktop: 12 s com um teste, incluindo a instalação.
- **Pros:** só exige Docker; Python fixo em 3.12; não altera o `compose.yaml` principal
- **Cons:** reinstala as dependências a cada execução e precisa do PyPI; em Linux depende de `host-gateway`, que um firewall local pode bloquear (não testado em Linux)

### Option B: Serviço no compose principal, com `profiles`
- `docker compose run --rm characterization`, na mesma rede da borda.
- **Pros:** comando mais curto; acessa `http://edge` sem passar pelo host
- **Cons:** adiciona um serviço ao compose avaliado, o que pede um ADR; muda o `compose.yaml` já na `v1-coupled`

### Option C: uv no host
- `uv run --no-project --python 3.12 --with-requirements tests/characterization/requirements.txt pytest tests/characterization`. Testado: 3,7 s com um teste.
- **Pros:** o mais rápido; não toca em compose; fixa a versão do Python
- **Cons:** exige `uv`, que não está entre as tecnologias obrigatórias

### Option D: venv e pip no host
- Criar o ambiente, instalar o `requirements.txt` e chamar o `pytest`.
- **Pros:** ferramentas conhecidas, sem contêiner
- **Cons:** são vários passos, não um comando; usa o Python que houver na máquina (nesta, 3.15.0)

**Recommendation:** Option A — só depende do que o enunciado já exige e não cria serviço a justificar. O comando da Option C pode constar no README como alternativa rápida.

**Decision:** A — Compose próprio da suíte

---

## TD-03: O que fixar do corpo das respostas

**Scope:** Backend

**Capability:** Suíte de caracterização em `tests/characterization/` que fixa o corpo das respostas das quatro features pela API HTTP, com ao menos um erro de entrada por feature e um único comando de execução

**Context:** O critério de aceite exige campos e valores, não só status. As respostas de sucesso são determinísticas. Nos erros de validação, `msg` e `ctx` são redigidos pelo pydantic, que não tem versão fixada, então podem mudar em um build da fase 02 sem que a aplicação tenha mudado.

**Options:**

### Option A: Igualdade total em tudo
- Status e corpo JSON inteiro iguais ao observado, inclusive nos erros 422.
- **Pros:** regra única; detecta qualquer mudança
- **Cons:** pode falhar por causa de uma versão nova do pydantic, e a suíte não pode ser corrigida entre as tags

### Option B: Igualdade total no que a aplicação escreve; `type` e `loc` no que o pydantic escreve
- Sucesso e período invertido: corpo inteiro. Validação: status e a lista exata de `type` e `loc`, sem `msg`, `ctx` e `input`.
- **Pros:** fixa todo valor sob controle da aplicação; o erro ainda identifica campo e motivo
- **Cons:** duas regras; uma mudança só no texto da mensagem passa despercebida

### Option C: Estrutura e valores permitidos
- Confere campos, tipos e enumerações, sem comparar valores.
- **Pros:** quase nunca quebra
- **Cons:** não cumpre o critério, que pede valores; deixaria passar a troca por um mini na F2 e na F4

**Recommendation:** Option B — mantém o rigor onde a aplicação decide e evita um falso alarme que não poderia ser corrigido entre as tags.

Casos que a suíte precisa ter para essa regra valer:

- **F4 com nota fiscal e pedido no mesmo texto**, com produto citado. É o caso em que o mini erra (`#530720` em vez de `#605065`).
- **F4 sem pedido nem produto**, para fixar os dois `null`.
- **F2 com o texto completo**, guardado em arquivo de valor esperado por ter cerca de 2.400 caracteres.
- **Falha de provider fica fora da suíte.** O requisito pede erro de entrada; a falha é registrada no diagnóstico e muda de propósito na fase 03.

Limite conhecido: a suíte não detecta um mini na F1 nem na F3, porque a saída é idêntica. Isso se confere em `/admin/calls`.

**Decision:** B — Igualdade total no que a aplicação escreve; `type` e `loc` no que o pydantic escreve

---

## TD-04: Períodos da F3 na suíte

**Scope:** Backend

**Capability:** Suíte de caracterização em `tests/characterization/` que fixa o corpo das respostas das quatro features pela API HTTP, com ao menos um erro de entrada por feature e um único comando de execução

**Context:** A borda corta em 30 s, e a fase 02 ainda acrescenta o gateway ao caminho. O período precisa passar de 150 tickets, senão a junção dos lotes não é exercitada. Simulei sete defeitos em cada dia do mês: data em UTC, data final excluída, só o primeiro lote, lotes fora de ordem, exemplos sem corte em 3, exemplos só do último lote e empate sem ordem alfabética.

**Options:**

### Option A: Um dia de um lote (2026-08-01)
- 137 tickets, 9,9 s.
- **Pros:** o mais rápido, com 20 s de folga
- **Cons:** detecta 2 dos 7 defeitos; não testa a junção dos lotes

### Option B: Um dia de dois lotes, mais um intervalo curto e um vazio
- 2026-08-18 (13,1 s), 2026-07-31 a 2026-08-01 (9,8 s) e 2026-07-01 a 2026-07-02 (0,1 s).
- **Pros:** 2026-08-18 detecta os 7 defeitos e tem um tema cujos exemplos só se completam com o segundo lote; o intervalo cobre início diferente do fim; folga mínima de cerca de 17 s
- **Cons:** cerca de 23 s de execução em sequência; o intervalo só tem tickets em um dos dois dias

### Option C: Vários dias com dados (2026-08-01 a 2026-08-03)
- 443 tickets em 3 lotes, 29,6 s.
- **Pros:** mais próximo do uso real
- **Cons:** 0,4 s de folga; qualquer latência do gateway vira 504 e quebra a suíte na `v2-decoupled`

**Recommendation:** Option B — cobre a junção dos lotes com folga para o gateway da fase 02. O mês inteiro fica no diagnóstico, onde o 504 é o resultado esperado. O cliente da suíte deve esperar mais de 30 s, para que um corte apareça como 504 e não como timeout do teste.

**Decision:** B — Um dia de dois lotes, mais um intervalo curto e um vazio

---

## TD-05: Análise dos imports

**Scope:** Backend

**Capability:** Script em `metrics/` que recebe o caminho do código, aplica a régua do requisito 3 e grava o CSV e o gráfico A × I com a Main Sequence

**Context:** O script mede qualquer checkout de `app/helpdesk/`, inclusive a v1, que só importa com variáveis de ambiente e SDKs presentes. Por isso a análise é estática. A mesma régua vale para as três medições.

**Options:**

### Option A: `ast` da biblioteca padrão, com resolvedor próprio
- Lista os arquivos, converte cada caminho em nome com pontos e resolve cada import contra essa lista. O protótipo reproduziu Ca, Ce e I da tabela do `project-plan.md` nos 9 componentes.
- **Pros:** sem dependência; a mesma leitura fornece as classes para o cálculo de A; cada regra da régua fica visível no código
- **Cons:** a resolução de nomes é nossa e precisa de testes próprios

### Option B: grimp
- Biblioteca do grafo de imports usada pelo import-linter. Testado com `grimp 3.21`: mesmas dependências na v1.
- **Pros:** resolução de nomes mantida por terceiros
- **Cons:** trata `__init__.py` como módulo, o que exige filtro; o pacote precisa estar no caminho do Python; não informa classes, então o `ast` continua necessário para A

**Recommendation:** Option A — o `ast` já é necessário para A, e a resolução restante é pequena e testável. O grimp serve para conferência pontual, sem virar dependência.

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

**Decision:** A — `ast` da biblioteca padrão, com resolvedor próprio

---

## TD-06: Dependência que passa por `__init__.py`

**Scope:** Backend

**Capability:** Script em `metrics/` que recebe o caminho do código, aplica a régua do requisito 3 e grava o CSV e o gráfico A × I com a Main Sequence

**Context:** A régua exclui os `__init__.py` dos componentes. Se `adapters/__init__.py` reexporta uma classe e `main.py` faz `from .adapters import Gateway`, o import aponta para algo que não é componente. No protótipo, a dependência de `main` para `adapters.gateway` sumiu da medição. A v1 não tem esse caso, mas a fase 02 pode criar subpastas. Depende da TD-05.

**Options:**

### Option A: Não contar e avisar
- Segue a régua ao pé da letra e emite um aviso no `stderr` com arquivo e linha.
- **Pros:** números iguais aos de quem aplicar a régua à mão; a omissão fica visível; implementação mínima
- **Cons:** a dependência continua fora do CSV até o import ser corrigido

### Option B: Seguir a reexportação
- Abre o `__init__.py` e atribui a dependência ao componente que define o nome.
- **Pros:** mede a dependência real
- **Cons:** interpreta a régua além do texto, e o avaliador pode obter outro número; exige tratar apelidos, cadeias e `import *`

### Option C: Não contar, em silêncio
- Segue a régua sem aviso.
- **Pros:** o mais simples
- **Cons:** esconde acoplamento, justamente no componente que chama o gateway

**Recommendation:** Option A — preserva a comparação com a medição do avaliador e não deixa a lacuna passar despercebida. A convenção que a acompanha é manter os `__init__.py` de `app/helpdesk/` vazios, como já é hoje.

**Decision:** A — Não contar e avisar

---

## TD-07: Geração do gráfico A × I

**Scope:** Backend

**Capability:** Transversal — covers: Script em `metrics/` que recebe o caminho do código, aplica a régua do requisito 3 e grava o CSV e o gráfico A × I com a Main Sequence; Medição da `v1-coupled` versionada e reproduzível a partir de um checkout da tag

**Context:** São três gráficos versionados em `metrics/results/` e exibidos no README. O avaliador vai rodar o script de novo. Na v1 há pontos sobrepostos: `config` e `schemas` em I = 0, e `classification`, `extraction` e `suggestion` em I = 0,75, todos com A = 0. Nas duas opções, componentes no mesmo ponto dividem um rótulo.

**Options:**

### Option A: SVG escrito com a biblioteca padrão
- O script monta o SVG com eixos, reta A + I = 1, zona de dor e pontos.
- **Pros:** `python3 metrics/<script>.py` roda sem instalar nada; mesma entrada gera o mesmo arquivo; diff legível no git; pode ser exibido no README
- **Cons:** posição de eixos e rótulos fica por nossa conta

### Option B: matplotlib
- Gera PNG ou SVG com a biblioteca de gráficos (versão atual 3.11.2; não testada).
- **Pros:** eixos, legenda e escala prontos
- **Cons:** traz numpy, pillow e outras dependências para três gráficos simples; exige ambiente instalado para reproduzir a medição; o PNG não tem diff legível

**Recommendation:** Option A — com a TD-05 também sem dependências, o avaliador reproduz CSV e gráfico com um comando e sem instalação. O custo é escrever o desenho à mão.

**Decision:** A — SVG escrito com a biblioteca padrão

---

## TD-08: Execução e registro da evidência do diagnóstico e da comparação large/mini

**Scope:** Repo-wide

**Capability:** Transversal — covers: Diagnóstico das quatro dores do cenário reproduzido pela borda, cada uma com comando, resultado observado e trecho de código que a causa; Comparação das quatro tarefas nos modelos large e mini, registrada como evidência para a política de fallback

**Context:** O enunciado já fixa o destino do diagnóstico: a seção "Diagnóstico da v1" do README, com o comando executado em cada dor. Para a comparação, ele só exige que o ADR de fallback, na fase 03, cite a evidência observada no provider simulado. Falta decidir como cada uma é executada, quanto a comparação cobre e onde ela fica até lá. São quatro dores, contra mais de 20 mil chamadas na comparação completa.

**Options:**

### Option A: Comandos manuais para tudo, com amostra
- `curl` para as dores e para alguns tickets nos dois tamanhos. Tudo é registrado no README.
- **Pros:** nenhum código novo; qualquer pessoa repete copiando o comando
- **Cons:** a amostra mostra que o mini erra na F4, mas não a frequência; e não sustenta que a F1 é igual em todos os tickets, que é o argumento para aceitar o mini nela

### Option B: Dores com comandos manuais; comparação com script versionado
- Dores: `curl` pela borda e `/admin/calls`, registrados no README. Comparação: `metrics/compare_models.py`, só com a biblioteca padrão, chama o provider por HTTP e grava `docs/evidence/large-vs-mini.md`.
- Cobertura: 5.000 tickets em `classify` e `extract`, os 34 lotes do mês em `topics` e 50 tickets em `suggest`.
- **Pros:** cada parte usa o meio adequado; a proporção de erro é exata e pode ser refeita em cerca de 1 minuto; o ADR da fase 03 cita um arquivo que já existe
- **Cons:** um script e um arquivo a mais para declarar no README; a execução enche o `/admin/calls`, que guarda só as últimas 5.000 chamadas, então deve rodar separada do diagnóstico

### Option C: Script versionado para tudo
- O script também provoca as quatro dores e gera o texto do diagnóstico.
- **Pros:** diagnóstico repetível por inteiro
- **Cons:** a dor da troca de modelo exige editar `app/` e reconstruir a imagem, o que é arriscado automatizar; o README perde o comando simples que o critério pede; código para algo executado uma vez, já que a v1 deixa de existir na fase 02

### Option D: Dores com comandos manuais; comparação offline
- Igual à Option B, mas o script importa `provider-fake/app/tasks.py` em vez de usar HTTP.
- **Pros:** 0,2 s para os 5.000 tickets em três tarefas; não precisa do compose no ar
- **Cons:** depende do código interno do provider; a evidência não passa pela API nem aparece em `/admin/calls`, o que a enfraquece como algo "observado no provider simulado"

**Recommendation:** Option B — a política de fallback depende de proporções, que uma amostra não dá, e a comparação completa custa cerca de 1 minuto. O diagnóstico continua como comandos que o avaliador pode copiar. Na `suggest` bastam 50 tickets: o que importa ali é o tamanho e o tipo do texto, e comparar os 5.000 por HTTP levaria mais tempo sem mudar a conclusão.

**Decision:** B — Dores com comandos manuais; comparação com script versionado

---

## Decisions Summary

| ID | Scope | Decision | Recommendation | Choice |
|----|-------|----------|---------------|--------|
| TD-01 | Backend | Biblioteca da suíte de caracterização | A: pytest + httpx | A |
| TD-02 | Repo-wide | Forma de execução da suíte | A: compose próprio da suíte | A |
| TD-03 | Backend | O que fixar do corpo das respostas | B: igualdade total, com `type` e `loc` nos erros do pydantic | B |
| TD-04 | Backend | Períodos da F3 na suíte | B: 2026-08-18, mais intervalo curto e vazio | B |
| TD-05 | Backend | Análise dos imports | A: `ast` com resolvedor próprio | A |
| TD-06 | Backend | Dependência que passa por `__init__.py` | A: não contar e avisar | A |
| TD-07 | Backend | Geração do gráfico A × I | A: SVG com a biblioteca padrão | A |
| TD-08 | Repo-wide | Execução e registro da evidência | B: comandos manuais nas dores, script na comparação | B |
