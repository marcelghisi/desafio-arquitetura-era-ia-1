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

| Feature | Capacidade | Modelo físico principal |
|---|---|---|
| Classificação | `ticket-classification` | `gpt-fake-large` |
| Extração | `order-extraction` | `gpt-fake-large` |
| Sugestão de resposta | `reply-suggestion` | `claude-fake-large` |
| Relatório de temas | `topics-report` | `claude-fake-large` |

O que depende do provider fica em `gateway/config.yaml`, junto do modelo:

- **`max_tokens: 2000`** nas duas capacidades da Anthropic, que exige o campo. É o valor da v1.
- **Retries:** só no gateway. O cliente da aplicação usa `max_retries=0`. Se os dois repetissem, as tentativas se multiplicariam. Eram 2 na `v2-decoupled`; a fase 03 reduziu para 1, porque passou a haver outros destinos, como explica [0008](0008-trocar-de-provider-e-decidir-o-modelo-fraco-por-feature.md).

Cada capacidade tem ainda destinos de fallback, com os sufixos `-equivalent` e `-weak`. A aplicação nunca os pede: só o gateway os usa.

A aplicação usa o formato Chat Completions nas quatro, e o gateway traduz para o da Anthropic.

## Consequências

- **Melhora:** o modelo de uma feature muda sem tocar nas outras nem na aplicação.
- **Piora:** quatro entradas repetem dois modelos. Uma troca geral mexe em mais de uma linha.
- **Piora:** com um provider em erro, a resposta demora mais que na v1, porque o gateway repete e troca de destino antes de responder.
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

O número de tentativas e a troca de provider são demonstrados em [0008](0008-trocar-de-provider-e-decidir-o-modelo-fraco-por-feature.md).
