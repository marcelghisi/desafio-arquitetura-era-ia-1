# Large e mini nas quatro tarefas

Arquivo gerado por `metrics/compare_models.py`; não edite à mão. Para refazer, com o compose no ar:

```bash
python3 metrics/compare_models.py
```

A execução enche o `/admin/calls`, que guarda só as últimas 5.000 chamadas, e chama `/admin/reset` no início e no fim. Não rode junto com outro cenário que dependa desse registro.

Cada entrada foi enviada aos dois tamanhos, no provider que a feature usa na v1. O provider é determinístico, então os números se repetem a cada execução.

## Resumo

| Feature | Tarefa | Modelos | Entradas | Saídas diferentes |
|---|---|---|---|---|
| F1 Classificar | `classify` | `gpt-fake-large` e `gpt-fake-mini` | 5.000 tickets | 0 (0,0%) |
| F2 Sugerir | `suggest` | `claude-fake-large` e `claude-fake-mini` | 50 tickets | 50 (100,0%) |
| F3 Relatório | `topics` | `claude-fake-large` e `claude-fake-mini` | 34 lotes | 0 (0,0%) |
| F4 Extrair | `extract` | `gpt-fake-large` e `gpt-fake-mini` | 5.000 tickets | 1.533 (30,7%) |

## F3: temas

Os 34 lotes de até 150 tickets são os mesmos que a v1 monta para o mês inteiro. Lotes com temas ou contagens diferentes: 0. Lotes com exemplos diferentes: 0.

## F4: onde o mini erra na extração

Perdido: o large achou e o mini devolveu `null`. Inventado: o large devolveu `null` e o mini, um valor. Trocado: os dois devolveram valores diferentes.

| Campo | Perdido | Inventado | Trocado | Total |
|---|---|---|---|---|
| `order_number` | 0 | 0 | 717 | 717 |
| `product` | 953 | 0 | 0 | 953 |

Tickets com ao menos um campo diferente: 1.533 de 5.000 (30,7%), 137 deles nos dois campos.

Dos 717 pedidos trocados, em 717 o mini devolveu o número da nota fiscal citada no ticket no lugar do número do pedido.

Exemplos:

- `order_number` trocado, TK-00002: "Tenho aqui a nota fiscal 530720. O produto veio quebrado na caixa, pedido #605065. Sou cliente da loja há bastante tempo. Fico no aguardo de uma solução." — large `"#605065"`, mini `"#530720"`
- `product` perdido, TK-00007: "Não consigo acompanhar o rastreio da entrega de o notebook 14 polegadas. Fico no aguardo de uma solução. Podem me ajudar, por favor? Já tentei resolver pelo chat, sem sucesso." — large `"notebook 14 polegadas"`, mini `null`

## F2: tamanho e texto da sugestão

Tamanho médio em 50 tickets: 2.429 caracteres no large e 1.066 no mini.

Exemplo, TK-00001: "O código de rastreio do pedido não mostra nenhuma atualização. Aguardo retorno. Obrigado desde já. Sou cliente da loja há bastante tempo. Moro em Campinas, caso ajude."

Início da sugestão do large (2.402 caracteres):

> Olá! Sinto muito pelo transtorno com a entrega do seu pedido.
>
> Já abri uma solicitação de verificação junto à transportadora responsável pelo envio.
>
> O prazo de retorno da transportadora costuma ser de até dois dias úteis.

Início da sugestão do mini (1.066 caracteres):

> Olá! Sinto muito pelo transtorno com a entrega do seu pedido.
>
> Assim que tivermos a posição atualizada, você recebe um aviso por e-mail.
>
> Caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.
