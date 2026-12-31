# Helpdesk com IA: da integração frágil à arquitetura resiliente

Solução do desafio "Da integração frágil à arquitetura resiliente", da Full Cycle. O enunciado está em [`docs/ENUNCIADO.md`](docs/ENUNCIADO.md) e o plano do projeto em [`docs/project-plan.md`](docs/project-plan.md).

## Visão geral

O helpdesk usa IA em quatro tarefas: classificar tickets, sugerir respostas, extrair dados e agrupar os temas de um período. A aplicação pede uma capacidade lógica, como `ticket-classification`, a um AI Gateway (LiteLLM), que decide qual modelo de qual provider responde. As chaves dos providers, os nomes dos modelos, os retries e o fallback ficam só no gateway. Classificação e extração respondem na hora, a sugestão chega em streaming e o relatório roda em segundo plano.

**Quando um provider cai**, o gateway repete uma vez e passa para o modelo equivalente do outro. Quem usa o helpdesk percebe só uma demora maior. Sem nenhum modelo large, classificação, sugestão e relatório respondem com um modelo menor. A extração devolve 503, porque o modelo menor erra o número do pedido, e uma automação age sobre ele sem revisão humana. Todo erro chega antes dos 30 s em que a borda cortaria a conexão.

## Como rodar

### Subir o ambiente

Só exige Docker e Git:

```bash
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

O helpdesk responde em `http://localhost:8000`, pela borda, e o provider simulado em `http://localhost:8090`.

| Serviço | Papel |
|---|---|
| `edge` | borda, a única entrada do helpdesk |
| `app` | a aplicação |
| `gateway` | AI Gateway (LiteLLM), em `http://localhost:4000`, só na própria máquina |
| `gateway-db` | banco do gateway, com as chaves e o gasto de cada uma |
| `gateway-keys` | cria as chaves do gateway e termina; `Exited (0)` é o estado esperado |
| `provider-fake` | simula a OpenAI e a Anthropic |

A partir da segunda subida, `gateway-keys` leva 16 s a mais, para zerar o gasto da chave de demonstração.

**Se você já tinha um `.env` de uma versão anterior**, recrie-o com `cp .env.example .env`. Sem as variáveis novas, o compose para e pede isso.

### Testes de caracterização

Com o ambiente no ar:

```bash
docker compose -f tests/characterization/compose.yaml run --rm characterization
```

São 19 casos em cerca de 45 s, com ao menos dois erros de entrada em cada feature. Nas tags `v1-coupled` e `v2-decoupled`, a suíte tem 16 casos e é a mesma nas duas. Na `main`, ela descreve o contrato novo da sugestão e do relatório, com os mesmos valores esperados. O provider precisa estar no modo normal; se um cenário de falha ficou ligado, chame antes `curl -s -X POST localhost:8090/admin/reset`.

Quem já tem o [uv](https://docs.astral.sh/uv/) pode rodar a mesma suíte sem contêiner:

```bash
uv run --no-project --python 3.12 --with-requirements tests/characterization/requirements.txt pytest -p no:cacheprovider tests/characterization
```

### Testes de resiliência

Derrubam os providers e conferem em `/admin/calls` quem respondeu e quantas vezes cada destino foi chamado. São 14 casos em cerca de 3 minutos e meio, porque os cenários rodam um de cada vez. Não use a aplicação durante a execução:

```bash
docker compose -f compose.yaml -f tests/resilience/compose.yaml run --rm resilience
```

### Testes unitários

Cobrem o que as outras suítes não alcançam pela borda, como respostas inválidas do modelo e prazos vencidos:

```bash
docker compose build app
docker compose run --rm --no-deps -v "$PWD/tests/unit:/unit:ro" app python -m unittest discover -s /unit
```

### Métrica de acoplamento

O script mede qualquer versão do código. Para medir uma tag, use um checkout dela em uma pasta à parte. Só exige Python 3.12 ou mais novo, sem instalar nada:

```bash
git worktree add ../v1 v1-coupled
python3 metrics/coupling.py ../v1/app/helpdesk --name v1-coupled
git worktree remove ../v1
```

Quem só tem Docker troca a segunda linha por:

```bash
docker run --rm -v "$PWD:/repo" -v "$PWD/../v1:/v1:ro" -w /repo python:3.12-slim python metrics/coupling.py /v1/app/helpdesk --name v1-coupled
```

Para a v2, troque `v1-coupled` por `v2-decoupled` e `../v1` por `../v2`. Para a versão atual, não é preciso outra pasta:

```bash
python3 metrics/coupling.py app/helpdesk --name main
```

O resultado fica em `metrics/results/`, com a leitura em [Métrica](#métrica).

Repetir a medição da mesma tag gera arquivos idênticos. Um aviso no terminal indica import que passa por um `__init__.py` e não foi contado.

Os testes do script rodam com `python3 -m unittest discover -s metrics/tests`.

### Comparação dos modelos large e mini

Com o ambiente no ar, em cerca de um minuto:

```bash
python3 metrics/compare_models.py
```

O resultado fica em [docs/evidence/large-vs-mini.md](docs/evidence/large-vs-mini.md).

## Fluxos

Os motivos de cada modo estão no ADR [0007](docs/adr/0007-escolher-o-modo-de-execucao-por-feature.md).

### F1 Classificar: síncrono

```bash
curl -s localhost:8000/tickets/classification -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
```

A resposta chega em cerca de 1 s, com `category` e `priority`.

### F2 Sugerir resposta: streaming (SSE)

```bash
curl -sN localhost:8000/tickets/reply-suggestion -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
```

O texto começa em cerca de 1 s e termina em 16 a 17 s. Cada evento `chunk` traz um trecho, e o `end` fecha a sugestão. Se a geração parar no meio, o último evento é `error`, com `ticket_id` e `message`; o texto recebido até ali continua válido como rascunho.

### F3 Relatório de temas: assíncrono

1. Peça o relatório. A resposta é 202, sem corpo, com o endereço do status em `Location`:

   ```bash
   status="$(curl -s -D - -o /dev/null localhost:8000/reports/topics -H 'Content-Type: application/json' \
     -d '{"start": "2026-08-01", "end": "2026-08-31"}' | tr -d '\r' | awk 'tolower($1) == "location:" {print $2}')"
   echo "$status"
   ```

2. Consulte o status a cada 5 s, como sugere o `Retry-After`:

   ```bash
   curl -s -w '\n%{http_code}\n' "localhost:8000$status"
   ```

   | Resposta | Significado |
   |---|---|
   | 200, `{"state": "pending"}` | aceito, ainda não começou |
   | 200, `{"state": "running", "progress": "2550/5000"}` | tickets já analisados |
   | 200, `{"state": "failed", "reason": "..."}` | falhou, com o motivo; peça outro relatório |
   | 303, com `Location` | pronto, no endereço indicado |
   | 404 | relatório desconhecido, inclusive depois de reiniciar a aplicação |

3. Busque o resultado, seguindo o 303:

   ```bash
   curl -sL "localhost:8000$status"
   ```

O mês inteiro leva cerca de 20 s, ou 44 s com o provider principal travado, e nunca passa de 60 s sem terminar ou falhar. O resultado pedido antes da hora, em `/reports/topics/{id}`, devolve 404.

### F4 Extrair dados: síncrono

```bash
curl -s localhost:8000/tickets/extraction -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
```

A resposta chega em cerca de 1 s, com `order_number` e `product`; o que não está no texto vem como `null`.

### Erros comuns às quatro

Entrada inválida devolve 422. Quando nenhum modelo permitido responde, F1, F2 e F4 devolvem 503 com `detail`: "indisponível no momento" se todos falharam, ou "não respondeu dentro do prazo" se o tempo acabou antes.

## Tabela de capacidades

Tudo nesta tabela está em [`gateway/config.yaml`](gateway/config.yaml):

| Capacidade lógica | Feature | Modelo primário | Fallback técnico | Modelo fraco | Tentativas por destino |
|---|---|---|---|---|---|
| `ticket-classification` | F1 Classificar | `gpt-fake-large` | `claude-fake-large` | `gpt-fake-mini` | até 2 |
| `reply-suggestion` | F2 Sugerir | `claude-fake-large` | `gpt-fake-large` | `claude-fake-mini` | até 2 |
| `topics-report` | F3 Relatório | `claude-fake-large` | `gpt-fake-large` | `claude-fake-mini` | até 2, por lote |
| `order-extraction` | F4 Extrair | `gpt-fake-large` | `claude-fake-large` | não usa: falha | até 2 |

São 2 tentativas quando o provider responde com erro, e **1 quando ele trava**: repetir gastaria o prazo antes de tentar o outro provider. Só o gateway repete; o cliente da aplicação não.

A aplicação chama o gateway apenas em [`app/helpdesk/gateway.py`](app/helpdesk/gateway.py). As features o recebem do `main`, por uma abstração de [`ports.py`](app/helpdesk/ports.py).

## Tabela de fallback

O que acontece quando **nenhum modelo large** está disponível:

| Feature | Quem responde | Status | O que o cliente recebe |
|---|---|---|---|
| F1 Classificar | `gpt-fake-mini` | 200 | a classificação; nos 5.000 tickets, igual à do large |
| F2 Sugerir | `claude-fake-mini` | 200, em streaming | um rascunho com menos da metade do tamanho |
| F3 Relatório | `claude-fake-mini` | 303 para o resultado | o relatório; nos 34 lotes do mês, igual ao do large |
| F4 Extrair | ninguém | **503** | `{"detail": "O serviço de IA está indisponível no momento"}` |

Se os minis também caírem, F1 e F2 devolvem 503, e o relatório termina em `failed` com o motivo.

**Um limite conhecido:** com os dois large travados, o relatório do mês inteiro fica perto do prazo de 55 s. Ele pode terminar pelo mini ou falhar com motivo.

Para ver, derrube os dois large, chame a classificação e a extração e confira quem foi chamado:

```bash
curl -s -o /dev/null -X POST localhost:8090/admin/reset
for alvo in '"openai", "model": "gpt-fake-large"' '"anthropic", "model": "claude-fake-large"'; do
  curl -s -o /dev/null -X POST localhost:8090/admin/failures -H 'Content-Type: application/json' \
    -d "{\"provider\": $alvo, \"mode\": \"error_500\"}"
done
for rota in classification extraction; do
  curl -s -w '\n%{http_code} em %{time_total}s\n' "localhost:8000/tickets/$rota" -H 'Content-Type: application/json' \
    -d '{"ticket_id": "TK-1", "text": "Meu pedido #481516 não chegou"}'
done
curl -s 'localhost:8090/admin/calls?last=20' \
  | python3 -c 'import json, sys; [print(c["task"], c["model"], c["status"]) for c in reversed(json.load(sys.stdin))]'
curl -s -o /dev/null -X POST localhost:8090/admin/reset
```

A classificação devolve 200, com 2 chamadas a cada large e 1 ao `gpt-fake-mini`. A extração devolve 503, com 2 chamadas a cada large.

Para derrubar um provider inteiro, omita `model`: `{"provider": "openai", "mode": "error_500"}`. Os outros modos estão no [README do provider](provider-fake/README.md). O porquê de cada decisão está no ADR [0008](docs/adr/0008-trocar-de-provider-e-decidir-o-modelo-fraco-por-feature.md), e a comparação dos modelos, em [large-vs-mini.md](docs/evidence/large-vs-mini.md).

## Troca de modelo

Altere só `gateway/config.yaml` e reinicie só o `gateway`. A aplicação não é reconstruída nem reiniciada.

1. Em `gateway/config.yaml`, mude `model` na capacidade desejada. Este comando troca a classificação para o mini:

   ```bash
   perl -0pi -e 's/(ticket-classification.*?gpt-fake-)large/$1mini/s' gateway/config.yaml
   ```

2. Salve o arquivo e reinicie o gateway:

   ```bash
   docker compose restart gateway && docker compose up -d --wait --no-deps gateway
   ```

3. Faça uma chamada e veja o modelo usado e o horário de início de `app`, que não muda:

   ```bash
   curl -s -X POST localhost:8000/tickets/classification -H 'Content-Type: application/json' \
     -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
   curl -s -w '\n' 'localhost:8090/admin/calls?last=1'
   docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q app)"
   ```

4. Para desfazer, volte o valor e reinicie o gateway de novo:

   ```bash
   perl -0pi -e 's/(ticket-classification.*?gpt-fake-)mini/$1large/s' gateway/config.yaml
   docker compose restart gateway && docker compose up -d --wait --no-deps gateway
   ```

Mude também os dois preços por token, `input_cost_per_token` e `output_cost_per_token`, se a troca for definitiva: o orçamento é calculado com eles. Para usar um modelo do outro provider, copie ainda `api_base` e `api_key` de uma capacidade que já usa esse provider. A Anthropic exige `max_tokens`.

Os destinos de fallback, `-equivalent` e `-weak`, são trocados do mesmo jeito.

## Roteiro de governança

Duas chaves de demonstração, com valores mínimos, mostram as recusas sem afetar a chave da aplicação. As chamadas saem de um contêiner que já tem as chaves:

```bash
docker compose run --rm gateway-keys
curl -s -o /dev/null -X POST localhost:8090/admin/reset
docker compose run --rm --no-deps -T gateway-keys python - <<'PY'
import json, os, urllib.error, urllib.request
for name in ("GATEWAY_BUDGET_DEMO_KEY", "GATEWAY_RATE_DEMO_KEY"):
    for _ in range(4):
        body = {"model": "ticket-classification", "messages": [{"role": "user", "content": "TASK: classify\nFui cobrado duas vezes"}]}
        headers = {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ[name]}
        request = urllib.request.Request("http://gateway:4000/v1/chat/completions", json.dumps(body).encode(), headers)
        try:
            print(name, urllib.request.urlopen(request).status)
        except urllib.error.HTTPError as error:
            print(name, error.code, json.load(error)["error"]["message"][:24])
PY
curl -s 'localhost:8090/admin/calls?last=20' | python3 -c 'import json, sys; print(len(json.load(sys.stdin)), "chamadas ao provider")'
```

O resultado esperado:

```
GATEWAY_BUDGET_DEMO_KEY 200
GATEWAY_BUDGET_DEMO_KEY 422 Budget has been exceeded
GATEWAY_BUDGET_DEMO_KEY 422 Budget has been exceeded
GATEWAY_BUDGET_DEMO_KEY 422 Budget has been exceeded
GATEWAY_RATE_DEMO_KEY 200
GATEWAY_RATE_DEMO_KEY 200
GATEWAY_RATE_DEMO_KEY 429 Rate limit exceeded for 
GATEWAY_RATE_DEMO_KEY 429 Rate limit exceeded for 
3 chamadas ao provider
```

Das 8 requisições, só as 3 aceitas chegam ao provider. Para repetir, espere um minuto e rode o bloco inteiro: a primeira linha zera o gasto, e o limite por minuto se renova sozinho.

A chave da aplicação tem os próprios limites, US$ 100 por mês e 600 requisições por minuto, como explica o ADR [0009](docs/adr/0009-limitar-gasto-e-requisicoes-por-chave.md).

## Métrica

Um componente está na zona de dor quando é concreto e outros dependem dele: A < 0,5, I < 0,5 e D ≥ 0,5. Mudar um componente assim é caro.

| Versão | Na zona de dor | Dados |
|---|---|---|
| `v1-coupled` | `config` (D 1,00), `schemas` (D 1,00) e `llm` (D 0,80) | [CSV](metrics/results/v1-coupled.csv) |
| `v2-decoupled` | nenhum | [CSV](metrics/results/v2-decoupled.csv) |
| `main` | nenhum | [CSV](metrics/results/main.csv) |

![Gráfico A × I da v1-coupled](metrics/results/v1-coupled.svg)

**Na v1**, três componentes concretos sustentavam os demais. `config` juntava chaves, modelos e parâmetros de todas as features, `schemas` juntava os formatos, e `llm` expunha os dois providers.

![Gráfico A × I da v2-decoupled](metrics/results/v2-decoupled.svg)

**Da v1 para a v2**, os três deixaram de existir. Modelos e chaves dos providers foram para a configuração do gateway, e cada formato, para a feature que o usa. As features passaram a depender de `ports`, que só tem abstrações, e apenas o `main` conhece o componente `gateway`. O D das features subiu para 0,50 porque elas têm menos dependências; o que mudou para melhor foi de quem elas dependem.

![Zona de dor da versão final (v3)](docs/architecture/phase3/png/zona-de-dor-v3.png)

A imagem é uma cópia em PNG do gráfico oficial, [main.svg](metrics/results/main.svg).

**Da v2 para a `main`**, a sugestão virou streaming e o relatório, assíncrono, sem nenhum componente entrar na zona. Só `ports` se moveu, de D = 0,00 para 0,33, porque ganhou uma exceção concreta, `ModelUnavailable`. Ela permite que as features tratem a falta de resposta sem conhecer os erros do SDK.

**Exceções declaradas: nenhuma.**

### O tradeoff do I = 0,50

As quatro features, `gateway` e `tickets` estão no mesmo ponto, com I = 0,50 e D = 0,50. Só o `main` importa cada um, e cada um só importa `ports`: 1 saída ÷ (1 entrada + 1 saída) = 0,50. A zona de dor exige I menor que 0,50, então eles estão fora dela, mas no limite.

- **O que se ganha:** cada um depende só de uma abstração. Trocar modelo, provider ou SDK não mexe nas features.
- **O que se paga:** não há folga. Se um segundo componente importar um deles, I cai para 0,33 e ele entra na zona. Por isso só o `main` pode importá-los, regra escrita em [`app/CLAUDE.md`](app/CLAUDE.md).
- **Por que não subir o número:** I maior exigiria mais dependências. Na v1, as features tinham I de 0,75 e 0,80, mas dependiam dos três componentes da zona de dor. Dividir `ports` só para criar imports também não ajudaria: um módulo só com `ModelUnavailable` seria concreto, teria quatro dependentes e entraria na zona, com D = 1,00.

A leitura completa está no ADR [0005](docs/adr/0005-ler-a-metrica-sem-declarar-excecoes.md), e o caminho da refatoração, no [plano de refatoração](docs/refactoring-plan.md).

## Mapa de decisões

| ADR | Nível | Decisão |
|---|---|---|
| [0001](docs/adr/0001-colocar-o-litellm-entre-a-aplicacao-e-os-providers.md) | solução | LiteLLM entre a aplicação e os providers, por ser o único dos dois testados que sobe sem internet |
| [0002](docs/adr/0002-pedir-uma-capacidade-logica-por-feature.md) | solução | Uma capacidade lógica por feature; trocar o modelo só mexe no gateway |
| [0003](docs/adr/0003-manter-um-banco-para-o-gateway.md) | solução | Um Postgres para as chaves e o gasto do gateway |
| [0004](docs/adr/0004-criar-a-chave-da-aplicacao-com-um-job.md) | solução | Um job cria as chaves a cada subida, sem passo manual |
| [0005](docs/adr/0005-ler-a-metrica-sem-declarar-excecoes.md) | software | Métrica lida sem declarar exceções; os três componentes da zona de dor foram dissolvidos |
| [0006](docs/adr/0006-aceitar-dois-providers-com-teto-mensal.md) | corporativa | OpenAI e Anthropic aceitos, com teto de US$ 100 por mês |
| [0007](docs/adr/0007-escolher-o-modo-de-execucao-por-feature.md) | solução | Classificação e extração síncronas, sugestão em streaming, relatório assíncrono |
| [0008](docs/adr/0008-trocar-de-provider-e-decidir-o-modelo-fraco-por-feature.md) | solução | Retry e fallback no gateway; modelo fraco em todas as features, menos na extração |
| [0009](docs/adr/0009-limitar-gasto-e-requisicoes-por-chave.md) | solução | Orçamento e limite por chave, com duas chaves só para demonstração |

## Diagnóstico da v1

As dores foram reproduzidas na aplicação como recebida, pela borda (`localhost:8000`), com o provider simulado como testemunha (`localhost:8090/admin/calls`).

> **Os comandos, os resultados e os trechos de código desta seção valem para a tag `v1-coupled`.** Arquivos como `llm.py` e `config.py` não existem mais na versão atual.

Para repetir, pare o ambiente atual, que usa as mesmas portas, e suba a v1 em uma pasta à parte:

```bash
docker compose down
git worktree add ../v1 v1-coupled
cd ../v1
cp .env.example .env
docker compose up -d --build --wait
```

Ao terminar, volte para a versão atual, a partir de `../v1`:

```bash
docker compose down
cd -
git worktree remove --force ../v1
docker compose up -d --build --wait
```

Cada cenário começa e termina com `POST /admin/reset`, que volta o provider ao modo normal e limpa o registro de chamadas.

### 1. O relatório do mês não chega

**Comando**

```bash
curl -s -o /dev/null -X POST localhost:8090/admin/reset

curl -s -X POST localhost:8000/reports/topics \
  -H 'Content-Type: application/json' \
  -d '{"start": "2026-08-01", "end": "2026-08-31"}' \
  -w '\nstatus=%{http_code} total=%{time_total}s\n'

# repita nos minutos seguintes: o número continua subindo até 34
curl -s 'localhost:8090/admin/calls?last=100' \
  | python3 -c 'import json, sys; print(len(json.load(sys.stdin)), "chamadas")'

# só depois que o número parar de subir
curl -s -o /dev/null -X POST localhost:8090/admin/reset
```

**Resultado observado**

```
status=504 total=30.038058s
```

- A borda devolve 504 em 30 s, e quem pediu não recebe nada. Nesse momento, só 3 dos 34 lotes estavam prontos.
- A aplicação continua trabalhando para ninguém: 30 s depois do 504 já eram 6 lotes concluídos, e os 34 terminaram 311 s depois do corte.
- As 34 chamadas `topics` ao `claude-fake-large`, todas com status 200, somam 331 s de geração, 222.114 tokens de entrada e 12.162 de saída. Pelos preços do provider, são cerca de US$ 0,85 por pedido, pagos mesmo sem entregar o relatório. Cada nova tentativa do usuário repete o custo.

**Causa**

- `app/helpdesk/report.py:15-22`: a função `topics` divide o período em lotes de 150 tickets e chama o modelo para um lote depois do outro, dentro da própria requisição. São 34 lotes de cerca de 10 s cada.
- `app/helpdesk/main.py:30-32`: a rota só responde quando o relatório inteiro está pronto, então nenhum byte sai antes disso.
- `edge/nginx.conf:21`: `proxy_read_timeout 30s` encerra a requisição. A borda não é o defeito: ela só expõe que esse trabalho não cabe em uma requisição síncrona. E desistir não é cancelar: a aplicação não percebe o corte e continua chamando o modelo.

### 2. A sugestão deixa o atendente sem ver nada

**Comando**

```bash
curl -s -o /dev/null -X POST localhost:8090/admin/reset

curl -sN -o /dev/null -X POST localhost:8000/tickets/reply-suggestion \
  -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' \
  -w 'status=%{http_code} primeiro_byte=%{time_starttransfer}s total=%{time_total}s\n'

curl -s -w '\n' 'localhost:8090/admin/calls?last=5'
curl -s -o /dev/null -X POST localhost:8090/admin/reset
```

**Resultado observado**

```
status=200 primeiro_byte=15.969079s total=15.969160s
```

- O primeiro byte chega junto com o último: são 16 s de tela parada, e depois o texto inteiro de uma vez.
- `/admin/calls` mostra uma chamada `suggest` ao `claude-fake-large`, com `stream: false`, status 200, 606 tokens de saída e `duration_ms` 15954. Praticamente todo o tempo é a geração do texto.

**Causa**

- `app/helpdesk/llm.py:20-26`: `call_anthropic` usa `messages.create` sem streaming e só retorna com a resposta completa.
- `app/helpdesk/suggestion.py:5-7`: `suggest` espera esse texto e o devolve em um único objeto JSON, então a rota não tem como entregar o começo antes do fim.

### 3. Com um provider fora do ar ou travado, parte do helpdesk para

**Comando: provider fora do ar**

```bash
curl -s -o /dev/null -X POST localhost:8090/admin/reset

# repita o bloco trocando "openai" por "anthropic"
curl -s -o /dev/null -X POST localhost:8090/admin/failures \
  -H 'Content-Type: application/json' -d '{"provider": "openai", "mode": "error_500"}'

for rota in tickets/classification tickets/extraction tickets/reply-suggestion; do
  curl -s -o /dev/null -X POST localhost:8000/$rota -H 'Content-Type: application/json' \
    -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' \
    -w "$rota status=%{http_code} total=%{time_total}s\n"
done
curl -s -o /dev/null -X POST localhost:8000/reports/topics -H 'Content-Type: application/json' \
  -d '{"start": "2026-08-18", "end": "2026-08-18"}' \
  -w 'reports/topics status=%{http_code} total=%{time_total}s\n'

curl -s -w '\n' 'localhost:8090/admin/calls?last=50'
curl -s -o /dev/null -X POST localhost:8090/admin/reset
```

**Resultado observado**

| Feature | OpenAI em `error_500` | Anthropic em `error_500` |
|---|---|---|
| F1 Classificar | **500** em 1,3 s | 200 em 1,1 s |
| F2 Sugerir | 200 em 16,0 s | **500** em 1,4 s |
| F3 Relatório (2026-08-18) | 200 em 13,1 s | **500** em 1,4 s |
| F4 Extrair | **500** em 1,3 s | 200 em 1,1 s |

- Metade do helpdesk para em cada caso, embora o outro provider esteja saudável e tenha um modelo equivalente.
- `/admin/calls` mostra 3 tentativas com status 500 por pedido que falhou, todas no mesmo modelo e no mesmo provider. Nenhuma chamada tenta o outro.
- O cliente recebe `Internal Server Error` em texto puro, sem motivo.

**Comando: provider travado**

```bash
curl -s -o /dev/null -X POST localhost:8090/admin/reset

curl -s -o /dev/null -X POST localhost:8090/admin/failures \
  -H 'Content-Type: application/json' -d '{"provider": "openai", "mode": "timeout"}'

curl -s -o /dev/null -X POST localhost:8000/tickets/classification \
  -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' \
  -w 'status=%{http_code} total=%{time_total}s\n'

curl -s -w '\n' 'localhost:8090/admin/calls?last=5'
curl -s -o /dev/null -X POST localhost:8090/admin/reset
docker compose restart app && docker compose up -d --wait   # encerra a chamada que ficou presa
```

**Resultado observado**

```
status=504 total=30.034309s
```

- Uma classificação que normalmente leva 1 s prende o cliente por 30 s, e quem desiste é a borda, não a aplicação.
- Em `/admin/calls`, a chamada `classify` ao `gpt-fake-large` continua aberta depois do 504, com `duration_ms` nulo.

**Causa**

- `app/helpdesk/config.py:10-13`: cada feature tem um único modelo físico fixo, sem alternativa.
- `app/helpdesk/llm.py:12-26`: `call_openai` e `call_anthropic` falam direto com o SDK de um provider e não tratam a falha. A exceção sobe até a rota e vira 500.
- `app/helpdesk/llm.py:8-9`: os clientes são criados sem timeout nem política de novas tentativas, então valem os padrões dos SDKs instalados: 600 s de espera e 2 novas tentativas. São 20 vezes os 30 s da borda.

### 4. Trocar o modelo de uma feature exige mudar código e reconstruir a aplicação

**Comando**

```bash
classificar() {
  curl -s -o /dev/null -X POST localhost:8000/tickets/classification \
    -H 'Content-Type: application/json' \
    -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
  curl -s -w '\n' 'localhost:8090/admin/calls?last=1'
}
curl -s -o /dev/null -X POST localhost:8090/admin/reset

# altera o código da aplicação
perl -pi -e 's/^CLASSIFICATION_MODEL = .*/CLASSIFICATION_MODEL = "gpt-fake-mini"/' app/helpdesk/config.py

classificar                                              # código alterado, nada reconstruído
docker compose restart app && docker compose up -d --wait
classificar                                              # aplicação reiniciada
docker compose up -d --build --wait app
classificar                                              # imagem reconstruída

# desfaz a alteração
git restore app/ && docker compose up -d --build --wait app
curl -s -o /dev/null -X POST localhost:8090/admin/reset
```

**Resultado observado**

| Momento | Modelo em `/admin/calls` |
|---|---|
| Código alterado | `gpt-fake-large` |
| Aplicação reiniciada | `gpt-fake-large` |
| Imagem reconstruída | `gpt-fake-mini` |
| Alteração desfeita e imagem reconstruída | `gpt-fake-large` |

- Nem alterar o arquivo nem reiniciar o serviço muda o modelo. Só a reconstrução da imagem muda, e ela troca o contêiner que atende as quatro features.

**Causa**

- `app/helpdesk/config.py:10-13`: o nome do modelo físico é uma constante no código, copiado para dentro da imagem.
- `app/helpdesk/classification.py`, `extraction.py`, `suggestion.py` e `report.py`: cada feature escolhe `call_openai` ou `call_anthropic`. Trocar para um modelo do outro provider exige mudar também o código da feature, não só a constante.

## Diagramas

[`docs/architecture/`](docs/architecture) tem um projeto [LikeC4](https://likec4.dev) por fase: `phase1` é a v1; `phase2`, a versão atrás do gateway; `phase3`, a atual. As imagens estão na pasta `png/` de cada um. Para navegar, com o LikeC4 instalado: `likec4 start docs/architecture`.

As imagens abaixo são da versão atual; clique em uma para ampliá-la.

**Serviços do compose**

[![Serviços do compose e chamadas entre eles](docs/architecture/phase3/png/index.png)](docs/architecture/phase3/png/index.png)

**Componentes da aplicação**

[![Componentes da aplicação e a capacidade que cada feature pede](docs/architecture/phase3/png/componentes.png)](docs/architecture/phase3/png/componentes.png)

**Imports entre os módulos**

[![Os 13 imports entre os módulos da aplicação](docs/architecture/phase3/png/acoplamento.png)](docs/architecture/phase3/png/acoplamento.png)

**Classificação com a OpenAI fora do ar**

[![Fallback da classificação para a Anthropic](docs/architecture/phase3/png/provider-fora.png)](docs/architecture/phase3/png/provider-fora.png)

**Sugestão em streaming, com falha no meio**

[![Fluxo da sugestão em streaming](docs/architecture/phase3/png/sugestao-streaming.png)](docs/architecture/phase3/png/sugestao-streaming.png)

**Relatório assíncrono**

[![Fluxo do relatório assíncrono](docs/architecture/phase3/png/relatorio-assincrono.png)](docs/architecture/phase3/png/relatorio-assincrono.png)
