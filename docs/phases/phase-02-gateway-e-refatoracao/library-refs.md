---
libs:
  "litellm":
    version: "1.108.36"
    context7_id: "/websites/litellm_ai"
    fetched_at: "2026-12-30T22:02:35+0100"
  "openai":
    version: "3.19.0"
    context7_id: "/openai/openai-python"
    fetched_at: "2026-12-30T22:02:35+0100"
sources_mtime:
  docs/decisions/technical-decisions-gateway-e-refatoracao.md: "2026-12-30T22:02:06+0100"
---

# Library references

As versões são a escolhida na TD-01 e a já fixada em `app/requirements.txt`. Os trechos do context7 vêm da documentação atual de cada projeto, não dessas versões. O que está marcado como testado foi observado no laboratório da pesquisa.

### litellm

Uso na fase: serviço `gateway`, com quatro capacidades lógicas, retries e chave virtual (TD-01, TD-02, TD-04, TD-05).

```yaml
model_list:
  - model_name: ticket-classification      # nome lógico que a aplicação pede
    litellm_params:
      model: openai/gpt-fake-large         # prefixo define o formato do provider
      api_base: http://provider-fake:8090/openai/v1
      api_key: os.environ/FAKE_OPENAI_KEY
  - model_name: reply-suggestion
    litellm_params:
      model: anthropic/claude-fake-large
      api_base: http://provider-fake:8090/anthropic
      api_key: os.environ/FAKE_ANTHROPIC_KEY

router_settings:
  num_retries: 2

general_settings:
  master_key: os.environ/LITELLM_MASTER_KEY
  database_url: os.environ/DATABASE_URL
```

- `os.environ/NOME` lê a variável do ambiente do gateway. `LITELLM_MASTER_KEY` e `DATABASE_URL` também valem só como variáveis, sem constar no YAML.
- **Base da OpenAI termina em `/v1`; a da Anthropic, não:** o LiteLLM acrescenta `/v1/messages` sozinho.
- **`max_tokens` na Anthropic:** o `provider-fake` responde 400 sem ele, e a v1 envia 2000 na F2 e na F3 e nada na F1 e na F4. `max_tokens` é aceito em `litellm_params`. O plano precisa dizer onde esse valor fica.
- **Chave virtual:** `POST /key/generate` com `Authorization: Bearer <master key>` e `models` com os nomes lógicos permitidos; `POST /key/update` recebe `key` e altera uma existente. Testado: a chave precisa ter 16 caracteres ou mais.
- **Saúde:** `/health/liveliness` e `/health/readiness`, na porta 4000. `/health` exige autenticação e pode chamar os modelos, então não serve para o healthcheck do compose.
- **Preço:** sem declarar o custo dos modelos simulados, o gasto é zero e nenhum orçamento estoura. Só importa na fase 03.

Fontes: `docs.litellm.ai/docs/proxy/configs`, `/proxy/virtual_keys`, `/proxy/health`, `/router/api_reference/configuration`, `/providers/anthropic`, `/providers/openai_compatible`; `provider-fake/README.md`.

### openai

Uso na fase: único cliente do adaptador `gateway`, no formato Chat Completions (TD-04).

```python
client = OpenAI(base_url=..., api_key=..., max_retries=0)
response = client.chat.completions.create(model="ticket-classification", messages=[...])
text = response.choices[0].message.content
```

- **`max_retries` vale 2 por padrão.** Precisa ser 0 no adaptador, para não multiplicar os retries do gateway.
- **O timeout padrão é de 600 s**, com 5 s para conectar. `timeout=` aceita um número ou `httpx2.Timeout`, no cliente ou por chamada, com `with_options`. O valor explícito fica para a fase 03.
- Falha de conexão e timeout lançam `APIConnectionError` (o timeout, a subclasse `APITimeoutError`). Status 4xx e 5xx lançam subclasses de `APIStatusError`, com `status_code`: 401 `AuthenticationError`, 429 `RateLimitError`, 500 ou mais `InternalServerError`. Todas herdam de `openai.APIError`.
- A leitura de um stream não é repetida automaticamente. Relevante na fase 03.

Fontes: `README.md`, `src/openai/_constants.py`.
