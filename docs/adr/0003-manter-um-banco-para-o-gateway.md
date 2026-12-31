# 0003. Manter um banco de dados para o gateway

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

O requisito 5 pede que a aplicação use uma chave do próprio gateway e que haja uma chave com orçamento e outra com limite de requisições. No LiteLLM, escolhido em [0001](0001-colocar-o-litellm-entre-a-aplicacao-e-os-providers.md), chaves virtuais e gasto acumulado ficam em um Postgres.

O banco guarda as três chaves e o gasto de cada uma, como descreve [0009](0009-limitar-gasto-e-requisicoes-por-chave.md).

## Opções consideradas

1. **Postgres em um serviço `gateway-db`.**
2. **Sem banco, com a master key na aplicação.** Atende o mínimo da `v2-decoupled`, mas entrega à aplicação a chave de administração. O orçamento exigiria incluir o banco depois.
3. **Bifrost, que dispensa o banco.** Descartado em [0001](0001-colocar-o-litellm-entre-a-aplicacao-e-os-providers.md).

## Decisão

Manter o serviço `gateway-db`, com `postgres:17-alpine` e um volume próprio. Só o gateway o usa: a aplicação não recebe a senha, e a porta não é publicada.

## Consequências

- **Melhora:** a aplicação tem uma chave com acesso só às capacidades dela, e essa chave sobrevive ao reinício do gateway.
- **Piora:** o banco vira ponto de falha das quatro features. Se ele cai, o gateway aceita a chave enquanto ela está em cache; depois, recusa tudo, e a aplicação devolve 503, mesmo com os providers no ar.
- **Piora:** um serviço a mais para operar, com cerca de 37 MiB de memória. Uma instalação real precisaria de backup e de alta disponibilidade, fora do escopo aqui.
- **A vigiar:** `docker compose down -v` apaga as chaves e o gasto acumulado. A próxima subida recria as chaves, como descreve [0004](0004-criar-a-chave-da-aplicacao-com-um-job.md).

## Evidência

**As chaves estão no banco e sobrevivem ao reinício do gateway.** O job que cria a chave não roda neste teste:

```bash
docker compose exec -T gateway-db psql -U litellm -d litellm -Atc \
  'select max_budget, rpm_limit, array_length(models, 1) from "LiteLLM_VerificationToken" order by 1'
docker compose restart gateway && docker compose up -d --wait --no-deps gateway
curl -s -w '\n%{http_code}\n' localhost:8000/tickets/classification -H 'Content-Type: application/json' \
  -d '{"ticket_id": "TK-1", "text": "Fui cobrado duas vezes no cartao"}'
```

Resultado em 2026-12-31: três linhas, `0.0001||1`, `100|600|11` e `|2|1`, e a classificação respondeu 200 depois do reinício.

**O que acontece quando o banco cai.** Pare o banco, repita a chamada acima a cada poucos segundos e depois o inicie de novo:

```bash
docker compose stop gateway-db
docker compose start gateway-db
```

Resultado de uma medição em 2026-12-31, na classificação: o primeiro 503 veio 35 s depois da parada. Com o banco de volta, a primeira resposta 200 veio em 10 s, sem reiniciar o gateway.
