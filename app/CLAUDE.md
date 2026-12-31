# app

## Dependências entre componentes

- Só `main` importa as features, `tickets` e `gateway`. Ele cria os objetos concretos e os entrega às features.
- Uma feature recebe o modelo pelo protocolo `LanguageModel`, de `ports`, e pede uma capacidade lógica. O modelo físico fica em `gateway/config.yaml`.
- Só `gateway` chama o AI Gateway, com `max_retries=0`: os retries são do gateway.
- `ports` tem os protocolos e `ModelUnavailable`, a única exceção que uma feature vê quando o modelo falha. `gateway` converte nela os erros do SDK, e `main` a transforma em 503.
- Cada feature declara o próprio prazo total. O limite por tentativa fica em `gateway/config.yaml`.

Um segundo importador de uma feature, de `tickets` ou de `gateway` põe o componente na zona de dor da métrica. Meça com `metrics/coupling.py`.

Os formatos de entrada HTTP ficam em `main`; o formato de saída, na feature que o produz. Não crie módulo compartilhado só de dados ou de configuração: sem dependências e sem abstração, ele nasce na zona de dor (revisão 1 de `docs/refactoring-plan.md`).

O serviço `app` recebe só `GATEWAY_BASE_URL` e `GATEWAY_API_KEY`. Nenhum modelo físico e nenhuma chave de provider entra aqui.

## Testes

Os comandos estão em `tests/CLAUDE.md`.
