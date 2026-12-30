# metrics

Scripts só com a biblioteca padrão do Python 3.12 ou mais novo. Rode tudo da raiz do repositório.

```bash
# testes
python3 -m unittest discover -s metrics/tests

# métrica de acoplamento: grava metrics/results/<nome>.csv e .svg
python3 metrics/coupling.py app/helpdesk --name main

# comparação large/mini, com o compose no ar: grava docs/evidence/large-vs-mini.md
python3 metrics/compare_models.py
```

## Regras

- A régua é a do requisito 3 do enunciado e é igual para todas as medições. Não a ajuste para melhorar um número.
- Para medir uma tag, rode o script da branch atual sobre um checkout dela (`git worktree add ../v1 v1-coupled`).
- Os arquivos em `metrics/results/` são gerados. Não os edite à mão.
- Um aviso no `stderr` significa dependência não contada. Mantenha vazios os `__init__.py` de `app/helpdesk/` e importe do módulo de origem.
