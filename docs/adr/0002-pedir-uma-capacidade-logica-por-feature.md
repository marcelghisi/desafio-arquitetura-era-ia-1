# 0002. Pedir uma capacidade lógica por feature

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

O nome que a aplicação pede ao gateway é o contrato entre os dois. O requisito 5 exige que trocar o modelo físico altere só a configuração do gateway e reinicie só o gateway.

As features toleram coisas diferentes. Na comparação de [large-vs-mini.md](../evidence/large-vs-mini.md), a extração perde qualidade com o mini, enquanto a classificação e o relatório deram a mesma saída. A política de cada uma pode, portanto, ser diferente.

## Opções consideradas

1. **Uma capacidade por feature.** Quatro entradas, com modelos repetidos.
2. **Uma por tipo de tarefa**, como `structured-output`. Classificação e extração dividiriam a mesma política.
3. **Uma única.** Trocar o modelo de uma feature trocaria o de todas.

## Decisão

Uma capacidade por feature, com os mesmos modelos da v1:

| Feature | Capacidade | Modelo físico |
|---|---|---|
| Classificação | `ticket-classification` | `gpt-fake-large` |
| Extração | `order-extraction` | `gpt-fake-large` |
| Sugestão de resposta | `reply-suggestion` | `claude-fake-large` |
| Relatório de temas | `topics-report` | `claude-fake-large` |

O que depende do provider fica em `gateway/config.yaml`, junto do modelo:

- **`max_tokens: 2000`** nas duas capacidades da Anthropic, que exige o campo. É o valor da v1.
- **Retries:** 2, só no gateway. O cliente da aplicação usa `max_retries=0`. Se os dois repetissem, as tentativas se multiplicariam.

A aplicação usa o formato Chat Completions nas quatro, e o gateway traduz para o da Anthropic.

## Consequências

- **Melhora:** o modelo de uma feature muda sem tocar nas outras nem na aplicação.
- **Piora:** quatro entradas repetem dois modelos. Uma troca geral mexe em mais de uma linha.
- **Piora:** com o provider em erro persistente, a resposta 500 chega em 4,2 a 5,2 s, contra 1,2 a 1,4 s na v1. O número de tentativas é o mesmo, 3.
- **A vigiar:** a suíte de caracterização não percebe um mini na classificação nem no relatório. O modelo usado se confere em `/admin/calls`.

## Evidência

**Troca de modelo.** Rode com o compose no ar. O `perl` altera só `ticket-classification`; o último bloco desfaz a troca.

```bash
classificar() {
  curl -s -o /dev/null localhost:8000/tickets/classification -H 'Content-Type: application/json' \
    -d '{"ticket_id": "TK-1", "text": "Fui cobrado duas vezes no cartao"}'
}
docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q app)"
curl -s -X POST localhost:8090/admin/reset
classificar

perl -0pi -e 's/(ticket-classification.*?gpt-fake-)large/$1mini/s' gateway/config.yaml
docker compose restart gateway && docker compose up -d --wait --no-deps gateway
classificar

perl -0pi -e 's/(ticket-classification.*?gpt-fake-)mini/$1large/s' gateway/config.yaml
docker compose restart gateway && docker compose up -d --wait --no-deps gateway

curl -s 'localhost:8090/admin/calls?last=10'
docker inspect -f '{{.State.StartedAt}}' "$(docker compose ps -q app)"
```

Resultado em 2026-12-31: a primeira chamada foi para `gpt-fake-large` e a segunda, para `gpt-fake-mini`. O horário de início de `app` ficou igual, ou seja, ele não reiniciou.

**Retries.** Uma requisição com a OpenAI em erro:

```bash
curl -s -X POST localhost:8090/admin/reset
curl -s -X POST localhost:8090/admin/failures -H 'Content-Type: application/json' -d '{"provider": "openai", "mode": "error_500"}'
curl -s -w '\n%{http_code} em %{time_total}s\n' localhost:8000/tickets/classification -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-1", "text": "Fui cobrado duas vezes no cartao"}'
curl -s 'localhost:8090/admin/calls?last=10'
curl -s -X POST localhost:8090/admin/reset
```

Resultado em 2026-12-31: HTTP 500 e exatamente 3 chamadas a `gpt-fake-large`. O mesmo vale para as outras três features, como registra o [plano de refatoração](../refactoring-plan.md).
