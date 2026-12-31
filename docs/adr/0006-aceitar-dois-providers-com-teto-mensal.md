# 0006. Aceitar dois providers de IA, com um teto mensal de gasto

- Status: aceita
- Data: 2026-12-31
- Nível: corporativa

## Contexto

O requisito 5 pede que, com um provider fora do ar, outro equivalente responda. Isso só é possível se a empresa aceitar mais de um fornecedor. O gasto com IA também precisa de um limite que não dependa de alguém olhar a fatura.

O maior custo unitário é o relatório do mês: 34 chamadas e US$ 0,85, medidos nesta fase pelo gasto que o gateway registrou. Não há dado de volume real do helpdesk.

## Opções consideradas

1. **Dois providers aceitos e teto de US$ 100 por mês.**
2. **Dois providers, sem teto.** O helpdesk nunca para por orçamento, mas o primeiro sinal de uso anormal é a fatura.
3. **Um provider, com o outro só em emergência aprovada.** Um contrato no dia a dia, mas o fallback automático deixa de ser possível.

## Decisão

Aceitar OpenAI e Anthropic, sempre por meio do AI Gateway, com teto de **US$ 100 por mês** para o helpdesk.

A conta: US$ 100 ÷ US$ 0,85 ≈ 117 relatórios do mês inteiro, sem contar as outras features. O valor é uma premissa, a rever com o uso real.

## Consequências

- **Melhora:** a queda de um provider não para o helpdesk, como descreve [0008](0008-trocar-de-provider-e-decidir-o-modelo-fraco-por-feature.md).
- **Melhora:** o próprio gateway aplica o teto, na chave da aplicação ([0009](0009-limitar-gasto-e-requisicoes-por-chave.md)).
- **Piora:** são dois contratos e duas políticas de dados para acompanhar. O texto dos tickets pode ir para qualquer um dos dois.
- **Piora:** se o teto estourar, as quatro features param até o mês seguinte ou até alguém aumentá-lo.
- **A vigiar:** nada avisa quando o gasto se aproxima do teto. Hoje é preciso consultá-lo.

## Evidência

Os providers em uso, o teto e o gasto acumulado da chave da aplicação:

```bash
grep -oE 'model: (openai|anthropic)/' gateway/config.yaml | sort | uniq -c
docker compose exec -T gateway-db psql -U litellm -d litellm -Atc \
  'select max_budget, budget_duration, spend from "LiteLLM_VerificationToken" where max_budget = 100'
```

Resultado em 2026-12-31: só `anthropic` (6 destinos) e `openai` (5 destinos); teto de `100` por `1mo`. O gasto subiu US$ 0,8488 depois de um relatório do mês.
