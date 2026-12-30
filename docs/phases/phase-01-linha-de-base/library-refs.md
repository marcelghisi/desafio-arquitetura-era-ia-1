---
libs:
  "pytest":
    version: "9.2.0"
    context7_id: "/pytest-dev/pytest"
    fetched_at: "2026-12-30T02:51:07+0100"
  "httpx":
    version: "0.29.0"
    context7_id: "/encode/httpx"
    fetched_at: "2026-12-30T02:51:07+0100"
sources_mtime:
  docs/decisions/technical-decisions-linha-de-base.md: "2026-12-30T02:50:10+0100"
---

# Library references

As versões são as testadas na TD-01. Os trechos do context7 vêm do branch principal de cada projeto, não de uma versão específica.

### pytest

Uso na fase: casos parametrizados da suíte de caracterização (TD-01 a TD-04).

IDs legíveis por caso, com `pytest.param(..., id=...)`:

```python
@pytest.mark.parametrize(
    "test_input,expected",
    [
        pytest.param("2+4", 6, id="basic_2+4"),
    ],
)
def test_eval(test_input, expected): ...
```

- O `id` de `pytest.param` tem prioridade sobre a lista `ids=[...]`; sem nenhum dos dois, o pytest gera o id a partir dos valores.
- O teardown de fixture com `scope="session"` roda uma vez, no fim da sessão. Serve para um cliente HTTP único.
- `testpaths`, na seção `[pytest]` do arquivo ini, define onde procurar testes quando a linha de comando não informa caminho.
- `-p no:cacheprovider` desliga o plugin de cache, que grava `.pytest_cache`.
- Códigos de saída: 0 tudo passou; 1 houve falha; 2 interrompido; 3 erro interno; 4 erro de uso ou `conftest.py` que não importa; 5 nenhum teste coletado.

Fontes: `doc/en/example/parametrize.rst`, `doc/en/reference/reference.rst`, `doc/en/reference/exit-codes.rst`, `src/_pytest/runner.py`.

### httpx

Uso na fase: cliente da suíte, que chama a API pela borda (TD-01, TD-04).

```python
client = httpx.Client()              # 5 s em todas as operações
client = httpx.Client(timeout=10.0)  # 10 s em todas
httpx.Timeout(5.0, connect=10.0)     # connect com 10 s, as demais com 5 s
```

- **O timeout padrão é de 5 s** e vale para connect, read, write e pool. A F2 leva cerca de 16 s e a F3 até 13 s, então a suíte precisa de um valor explícito acima de 30 s (TD-04): um corte da borda deve aparecer como 504, não como timeout do teste.
- `httpx.Timeout` exige um valor padrão ou os quatro parâmetros; caso contrário lança `ValueError`.
- `post(url, json=...)` envia JSON; `params=...` monta a query string; `r.json()` lê o corpo.
- O cliente usa `HTTP_PROXY`, `HTTPS_PROXY` e `NO_PROXY` do ambiente. `httpx.Client(trust_env=False)` ignora essas variáveis.
- Por padrão, não segue redirecionamentos (`follow_redirects=False`).

Fontes: `docs/advanced/timeouts.md`, `docs/environment_variables.md`, `docs/api.md`, `docs/quickstart.md`, `httpx/_config.py`.
