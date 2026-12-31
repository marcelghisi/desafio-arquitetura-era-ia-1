# 0008. Trocar de provider no gateway e decidir o modelo fraco por feature

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

Na v1, um provider fora do ar derruba as features que o usam, e um provider travado segura a conexão até o 504 da borda. O requisito 5 pede timeout, retry limitado e fallback para outro provider. Pede também uma decisão de produto por feature: sem nenhum modelo large, vale responder com um mini?

Classificação e extração precisam responder em até 15 s, mesmo com falha. Cada retry, portanto, disputa tempo com o próximo destino.

## Opções consideradas

**Onde ficam retry e fallback, e quantas tentativas:**

1. **No gateway, com 1 retry por destino.**
2. **No gateway, com 2 retries.** Com tudo em `error_429`, a classificação levou 21,1 s na pesquisa, acima do limite.
3. **Fallback na aplicação.** Ela saberia quem respondeu, mas mudar a política exigiria reconstruí-la. Não foi testado.

**Modelo fraco:**

1. **Em todas, menos na extração.**
2. **Só onde a saída foi idêntica,** na classificação e no relatório.
3. **Em nenhuma.**

## Decisão

Retry e fallback no gateway, com 1 retry, e o mini em todas as features menos na extração.

### Onde mora cada mecanismo

| Mecanismo | Lugar | Valor |
|---|---|---|
| Timeout por tentativa | gateway | 3 s na F1, na F4 e na espera por cada trecho da F2; 12 s na F3 |
| Retry | gateway | 1 depois de `error_500` ou `error_429`, com espera; nenhum depois de timeout |
| Fallback | gateway | large primário, large do outro provider e, menos na F4, um mini |
| Prazo total | aplicação | 12 s na F1 e na F4; 20 s até o primeiro trecho da F2; 55 s na F3 |

São, no máximo, **2 tentativas por destino**, e 1 quando ele trava. O cliente da aplicação não repete nada. O prazo total fica na aplicação porque ele vale para qualquer causa de demora, inclusive um gateway travado.

### Modelo fraco

A pergunta é a mesma nas quatro: uma resposta pior é melhor que nenhuma, para quem a consome? A evidência completa está em [large-vs-mini.md](../evidence/large-vs-mini.md).

**F1 Classificar: usa o `gpt-fake-mini`.** O mini deu a mesma saída nos 5.000 tickets. Falhar deixaria o cliente sem resposta, sem nenhum ganho de qualidade.

**F2 Sugerir resposta: usa o `claude-fake-mini`.** O texto mudou nos 50 tickets comparados e ficou com menos da metade do tamanho, 1.066 caracteres contra 2.429. Um atendente lê e edita antes de enviar, então um rascunho curto ainda poupa trabalho.

**F3 Relatório de temas: usa o `claude-fake-mini`.** Os temas e as contagens foram iguais nos 34 lotes do mês.

**F4 Extrair dados: falha com 503.** O mini errou em 1.533 de 5.000 tickets (30,7%). Em 717, devolveu o número da nota fiscal no lugar do número do pedido. O dado alimenta uma automação de trocas sem revisão humana, e um pedido errado custa frete e estoque. Aqui, nenhuma resposta é melhor.

## Consequências

- **Melhora:** a queda de um provider não aparece para quem usa o helpdesk, só como demora.
- **Melhora:** a política muda em `gateway/config.yaml`, sem reconstruir a aplicação.
- **Piora:** o atendente recebe um rascunho mais curto sem saber que veio do modelo fraco. A aplicação também não sabe.
- **Piora:** os tempos ficam em dois lugares e precisam continuar coerentes: o prazo da aplicação tem de caber a troca de destino.
- **Limitação do LiteLLM:** um destino fora da lista da chave é pulado sem erro para quem chama. Por isso os destinos entram também em `gateway/create_key.py`.
- **Sem fallback no meio do texto:** depois do primeiro trecho da F2, a falha vira o evento `error`, como descreve [0007](0007-escolher-o-modo-de-execucao-por-feature.md).
- **A vigiar:** o relatório do mês com os dois large travados. Na pesquisa, terminou pelo mini em 54,0 s, a 1 s do prazo. Ele pode concluir ou falhar com motivo.
- **A vigiar:** o provider é simulado. A igualdade do mini na F1 e na F3 precisa ser medida de novo com modelos reais.

## Evidência

**Os dois large fora do ar.** A classificação responde pelo mini, e a extração falha:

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

Resultado em 2026-12-31: a classificação devolveu 200, com 2 chamadas a cada large e 1 ao `gpt-fake-mini`. A extração devolveu 503, com 2 chamadas a cada large e nenhuma a um mini.

**As quatro features, em `error_500` e `timeout`,** com o número de chamadas a cada destino, são conferidas pela suíte de resiliência, em cerca de 3 minutos e meio:

```bash
docker compose -f compose.yaml -f tests/resilience/compose.yaml run --rm resilience
```

Resultado em 2026-12-31: 14 de 14, em duas execuções seguidas.

**Tudo fora do ar, medido pela borda nesta fase:**

| Modo nos dois providers | F1 | F4 | F2 | F3, mês inteiro |
|---|---|---|---|---|
| `error_500` | 503 em 6,5 s | 503 em 4,3 s | 503 em 7,2 s | falha em 7,1 s |
| `timeout` | 503 em 9,1 s | 503 em 6,1 s | 503 em 9,1 s | falha em 37,3 s |
| `error_429` | 503 em 12,0 s, pelo prazo | 503 em 9,9 s | 503 em 14,9 s | não medido |
