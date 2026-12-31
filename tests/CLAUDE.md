# tests

## Suíte de caracterização

Fixa o comportamento observado das quatro features pela borda (`http://localhost:8000`). Rode da raiz do repositório, com o compose principal no ar (`docker compose up -d --build --wait`):

```bash
docker compose -f tests/characterization/compose.yaml run --rm characterization
```

Um arquivo só:

```bash
docker compose -f tests/characterization/compose.yaml run --rm characterization \
  sh -c "pip install -q --root-user-action=ignore --disable-pip-version-check -r requirements.txt && pytest -p no:cacheprovider test_classification.py"
```

## Testes unitários

Cobrem o que a suíte não alcança pela borda, com um modelo falso no lugar do gateway. Usam o `unittest` dentro da imagem de `app`, sem dependência nova. Rode da raiz do repositório, com o `.env` criado:

```bash
docker compose build app
docker compose run --rm --no-deps -v "$PWD/tests/unit:/unit:ro" app python -m unittest discover -s /unit
```

## Suíte de resiliência

Derruba providers em `/admin/failures` e confere em `/admin/calls` quem respondeu e quantas vezes cada destino foi chamado. Leva cerca de 3 minutos e meio, porque os cenários de falha rodam um de cada vez. Rode da raiz do repositório, com o compose principal no ar:

```bash
docker compose -f compose.yaml -f tests/resilience/compose.yaml run --rm resilience
```

Um arquivo só:

```bash
docker compose -f compose.yaml -f tests/resilience/compose.yaml run --rm resilience \
  sh -c "pip install -q --root-user-action=ignore --disable-pip-version-check -r requirements.txt && pytest -p no:cacheprovider test_fallback.py"
```

Ela muda o modo do provider simulado: não rode a de caracterização, nem use a aplicação, ao mesmo tempo.

## Regras

- Na `main`, a caracterização descreve o contrato novo da sugestão (streaming) e do relatório (assíncrono). O contrato antigo vive nas tags `v1-coupled` e `v2-decoupled`, em que a pasta é idêntica: `git diff v1-coupled v2-decoupled -- tests/characterization` fica vazio.
- Os arquivos de `tests/characterization/expected/` não mudam: o conteúdo entregue é o mesmo da v1, só o modo de entrega mudou.
- O valor esperado é o que a v1 respondeu, não o que parece certo.
- Sucessos e erros escritos pela aplicação são comparados por inteiro. Nos 422 do pydantic, só status, `type` e `loc`.
- A suíte pressupõe o provider em modo normal. Se um teste falhar sem motivo aparente, chame `POST http://localhost:8090/admin/reset` e repita.
