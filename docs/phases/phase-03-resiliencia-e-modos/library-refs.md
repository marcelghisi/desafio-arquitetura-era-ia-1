---
libs:
  "litellm":
    version: "1.108.36"
    context7_id: "/websites/litellm_ai"
    fetched_at: "2026-12-31T04:00:28+0100"
  "openai":
    version: "3.19.0"
    context7_id: "/openai/openai-python"
    fetched_at: "2026-12-31T04:00:28+0100"
sources_mtime:
  docs/decisions/technical-decisions-resiliencia-e-modos.md: "2026-12-31T04:00:28+0100"
---

# Library references

As versões são as já fixadas no projeto. O context7 devolveu a documentação atual do LiteLLM, sem garantir que corresponda à 1.108.36, e a do cliente da OpenAI na 3.19.2. O que está marcado como testado foi observado no laboratório da pesquisa, com as versões do projeto.

### litellm

Uso na fase: tentativas, tempos limite, fallback, preço, orçamento e limite de requisições (TD-01, TD-02, TD-07).

```yaml
model_list:
  - model_name: ticket-classification
    litellm_params:
      model: openai/gpt-fake-large
      api_base: http://provider-fake:8090/openai/v1
      api_key: os.environ/FAKE_OPENAI_KEY
      input_cost_per_token: 0.0000025
      output_cost_per_token: 0.00001
      timeout: 3
  - model_name: ticket-classification-equivalent   # nome ilustrativo
    litellm_params:
      model: anthropic/claude-fake-large
      api_base: http://provider-fake:8090/anthropic
      api_key: os.environ/FAKE_ANTHROPIC_KEY
      input_cost_per_token: 0.000003
      output_cost_per_token: 0.000015
      max_tokens: 2000
      timeout: 3

router_settings:
  num_retries: 1
  retry_policy: {"TimeoutErrorRetries": 0, "RateLimitErrorRetries": 1, "InternalServerErrorRetries": 1}
  fallbacks: [{"ticket-classification": ["ticket-classification-equivalent"]}]
```

- **Tempo limite:** `timeout` limita a resposta completa. `stream_timeout` limita a espera por cada trecho do stream, inclusive o primeiro. Testado na F2: `timeout: 30` com `stream_timeout: 3`. Na F3, `timeout: 12`.
- **Retry:** `num_retries` vale 2 por padrão. `retry_policy` ajusta por tipo de erro; o que não tem campo próprio usa `DefaultRetries`.
- **Fallback:** a lista é percorrida em ordem. Testado: **a chave precisa ter acesso também aos nomes de destino**; sem isso, o gateway os pula, e só o log avisa.
- **Cooldown:** o padrão documentado de `cooldown_time` é 5 s, e `disable_cooldowns` desliga. Um destino em espera pode mudar o número de chamadas vistas em `/admin/calls`, então os testes de resiliência precisam levar isso em conta. Não verificado na 1.108.36.
- **Falha no meio do stream:** `enable_mid_stream_fallback_continuation` vem desligado. Testado: depois do primeiro trecho não há troca de modelo.
- **Preço por milhão de tokens, entrada e saída, em US$** (`provider-fake/README.md`): `gpt-fake-large` 2,50 e 10,00; `gpt-fake-mini` 0,15 e 0,60; `claude-fake-large` 3,00 e 15,00; `claude-fake-mini` 0,80 e 4,00.
- **Limites da chave:** `/key/generate` e `/key/update` aceitam `max_budget` em US$, `budget_duration` (mensal: `1mo`) e `rpm_limit`.
- **Zerar gasto:** testado com `POST /key/update` e `spend: 0`. A documentação atual também traz `POST /key/{key}/reset_spend` com `reset_to`, não testado. Apagar e recriar a chave com o mesmo valor não zera.
- **Recusas testadas:** orçamento estourado devolve 422 e limite de requisições, 429, os dois sem chegar ao provider. A aplicação os converte em 503 com motivo genérico (revisão da TD-07).

Fontes: `docs.litellm.ai/docs/routing`, `/proxy/timeout`, `/proxy/config_settings`, `/router/api_reference/configuration`, `/proxy/key_budgets`, `/proxy/rate_limits`.

### openai

Uso na fase: cliente assíncrono do adaptador `gateway`, com streaming na F2 e prazo total por chamada (TD-02, TD-05, TD-06).

```python
client = AsyncOpenAI(base_url=..., api_key=..., max_retries=0)

response = await client.chat.completions.create(model="ticket-classification", messages=[...], timeout=12)

stream = await client.chat.completions.create(model="reply-suggestion", messages=[...], stream=True)
async for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        yield chunk.choices[0].delta.content
```

- `max_retries=0` continua obrigatório: o padrão é 2 e multiplicaria os retries do gateway.
- **`timeout` numérico não é prazo total.** Ele vale para cada operação de rede, inclusive cada leitura. O prazo total usa `asyncio.timeout`, testado na F3; na F2, ele cobre só até o primeiro trecho.
- Ao ler um stream, timeout lança `APITimeoutError` e outras falhas de conexão, `APIConnectionError`. A leitura não é repetida automaticamente. Todas herdam de `openai.APIError`, que cobre também o erro no meio da geração.
- Status 422 lança `UnprocessableEntityError`, 429 `RateLimitError` e 500 ou mais `InternalServerError`, subclasses de `APIStatusError`, com `status_code`.
- `client.chat.completions.stream()` é a alternativa com gerenciador de contexto, que fecha a resposta ao sair. Com `create(stream=True)`, o fechamento fica por conta do código.

Fontes: `README.md` e `helpers.md` de `openai/openai-python`.
