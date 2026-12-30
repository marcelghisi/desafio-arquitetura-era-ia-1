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

## Regras

- `tests/characterization/` é idêntica nas tags `v1-coupled` e `v2-decoupled`. Depois da `v1-coupled`, não altere nada nela até a `v2-decoupled` existir. Se um teste falhar na refatoração, o erro está na aplicação.
- Confira com `git diff v1-coupled -- tests/characterization`, que deve ficar vazio.
- O valor esperado é o que a v1 respondeu, não o que parece certo.
- Sucessos e erros escritos pela aplicação são comparados por inteiro. Nos 422 do pydantic, só status, `type` e `loc`.
- A suíte pressupõe o provider em modo normal. Se um teste falhar sem motivo aparente, chame `POST http://localhost:8090/admin/reset` e repita.
