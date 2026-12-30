# Helpdesk com IA: da integração frágil à arquitetura resiliente

Solução do desafio "Da integração frágil à arquitetura resiliente", da Full Cycle. O enunciado está em [`docs/ENUNCIADO.md`](docs/ENUNCIADO.md) e o plano do projeto em [`docs/project-plan.md`](docs/project-plan.md).

## Diagnóstico da v1

As dores foram reproduzidas na aplicação como recebida, pela borda (`localhost:8000`), com o provider simulado como testemunha (`localhost:8090/admin/calls`). Para repetir, suba o ambiente:

```bash
cp .env.example .env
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

## Como rodar

### Subir o ambiente

Só exige Docker e Git:

```bash
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

O helpdesk responde em `http://localhost:8000`, pela borda, e o provider simulado em `http://localhost:8090`.

### Testes de caracterização

Com o ambiente no ar:

```bash
docker compose -f tests/characterization/compose.yaml run --rm characterization
```

São 16 casos em cerca de 45 s. Eles fixam o corpo das respostas das quatro features, com ao menos dois erros de entrada em cada uma, e são os mesmos nas tags `v1-coupled` e `v2-decoupled`. O provider precisa estar no modo normal; se um cenário de falha ficou ligado, chame antes `curl -s -X POST localhost:8090/admin/reset`.

Quem já tem o [uv](https://docs.astral.sh/uv/) pode rodar a mesma suíte sem contêiner:

```bash
uv run --no-project --python 3.12 --with-requirements tests/characterization/requirements.txt pytest -p no:cacheprovider tests/characterization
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

O resultado fica em `metrics/results/`: a tabela em [CSV](metrics/results/v1-coupled.csv) e o [gráfico A × I](metrics/results/v1-coupled.svg). Repetir a medição da mesma tag gera arquivos idênticos. Um aviso no terminal indica import que passa por um `__init__.py` e não foi contado.

Os testes do script rodam com `python3 -m unittest discover -s metrics/tests`.

### Comparação dos modelos large e mini

Com o ambiente no ar, em cerca de um minuto:

```bash
python3 metrics/compare_models.py
```

O resultado fica em [docs/evidence/large-vs-mini.md](docs/evidence/large-vs-mini.md).
