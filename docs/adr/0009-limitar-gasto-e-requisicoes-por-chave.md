# 0009. Limitar gasto e requisições por chave do gateway

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

O requisito 5 pede uma chave com orçamento e outra com limite de requisições, e a recusa precisa acontecer antes de a chamada chegar ao provider. O teto de US$ 100 por mês vem de [0006](0006-aceitar-dois-providers-com-teto-mensal.md).

Demonstrar as recusas com a chave da aplicação pararia o helpdesk.

## Opções consideradas

1. **Limites na chave da aplicação e duas chaves de demonstração.**
2. **Limites só nas chaves de demonstração.** Cumpre o critério, mas não freia o gasto real.
3. **Uma chave por feature.** Um relatório caro não consumiria o orçamento da classificação, mas são quatro segredos e quatro valores sem evidência que os sustente.

## Decisão

A opção 1. O job `gateway-keys`, de [0004](0004-criar-a-chave-da-aplicacao-com-um-job.md), cria e atualiza as três:

| Chave no `.env` | Orçamento | Limite | Acesso |
|---|---|---|---|
| `GATEWAY_API_KEY` | US$ 100 por mês | 600 por minuto | as quatro capacidades e os destinos de fallback |
| `GATEWAY_BUDGET_DEMO_KEY` | US$ 0,0001 | não tem | só `ticket-classification` |
| `GATEWAY_RATE_DEMO_KEY` | não tem | 2 por minuto | só `ticket-classification` |

O limite de 600 fica bem acima das 34 chamadas de um relatório do mês.

O orçamento só funciona porque `gateway/config.yaml` declara o preço por token de cada modelo. Sem preço, o LiteLLM registra gasto zero.

## Consequências

- **Melhora:** o mesmo mecanismo da demonstração limita o gasto real.
- **Melhora:** o roteiro se repete sem tocar na chave da aplicação. O job zera só o gasto da chave de demonstração.
- **Piora:** as quatro features dividem um orçamento e um limite. Se um deles estourar, todas param: F1, F2 e F4 respondem 503, e a F3 termina em falha com motivo.
- **Piora:** quem usa o helpdesk recebe a mesma mensagem de indisponibilidade. A causa fica no log da aplicação, e lá um 429 não diz se veio da chave ou dos providers.
- **Limitação do LiteLLM:** o gasto vai para o banco com 10 a 15 s de atraso. Zerado antes disso, ele reaparece. Por isso o job espera 16 s quando a chave já existe, e as subidas seguintes à primeira demoram mais.
- **A vigiar:** o orçamento é conferido antes da chamada, e a que o ultrapassa é aceita.
- **A porta 4000 do gateway** é publicada só em `127.0.0.1`, para permitir chamadas diretas na máquina local.

## Evidência

O job roda antes, para zerar o gasto. As chamadas saem de um contêiner que já tem as chaves, então nenhuma aparece no terminal:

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

Resultado em 2026-12-31: com a chave de orçamento, um 200 e três 422 (`Budget has been exceeded`); com a de limite, dois 200 e dois 429 (`Rate limit exceeded`). Das 8 requisições, só as 3 aceitas chegaram ao provider.

Para repetir, rode o bloco inteiro de novo. Se a execução anterior foi há menos de um minuto, a chave de limite ainda recusa todas.
