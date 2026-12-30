# app

## Dependências entre componentes

- Só `main` importa as features, `tickets` e `gateway`. Ele cria os objetos concretos e os entrega às features.
- Uma feature recebe o modelo pelo protocolo `LanguageModel`, de `ports`, e pede uma capacidade lógica. O modelo físico fica em `gateway/config.yaml`.
- Só `gateway` chama o AI Gateway, com `max_retries=0`: os retries são do gateway.
- `ports` tem só protocolos.

Um segundo importador de uma feature, de `tickets` ou de `gateway` põe o componente na zona de dor da métrica. Meça com `metrics/coupling.py`.

Durante a fase 02, as features ainda não migradas continuam em `llm`, `config` e `schemas`, que deixam de existir no fim da migração. A ordem está em `docs/refactoring-plan.md`.

## Testes

Os comandos estão em `tests/CLAUDE.md`.
