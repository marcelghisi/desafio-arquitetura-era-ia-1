# 0001. Colocar o LiteLLM entre a aplicação e os providers

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

Na `v1-coupled`, a aplicação guarda as chaves dos providers, o nome dos modelos físicos e dois formatos de API. Trocar um modelo exige mudar código e reconstruir a imagem.

O requisito 5 pede um serviço `gateway` com nomes lógicos, chaves próprias, orçamento e limite. O ambiente também precisa subir sem depender de serviço externo além das imagens públicas.

## Opções consideradas

As duas ferramentas foram testadas em 2026-12-30, em um laboratório fora do repositório, contra um protótipo da aplicação.

| | LiteLLM `v1.108.36` | Bifrost `v2.10.0` |
|---|---|---|
| Suíte de caracterização | 16 de 16 | 16 de 16 |
| Subida sem internet, com volume vazio | funciona | encerra: busca um arquivo em `getbifrost.ai` |
| Banco de dados | exige Postgres para chaves e orçamento | dispensa |
| Memória do gateway | 867 MiB | 387 MiB |

1. **LiteLLM `v1.108.36`.**
2. **Bifrost `v2.10.0`.**
3. **LiteLLM `v1.116.0`**, a mais recente, publicada um dia antes da pesquisa. Não foi testada, e nada no projeto precisa dela.

## Decisão

Usar o LiteLLM `v1.108.36`, porque foi o único dos dois testados que subiu sem internet.

**Posição:** o gateway fica entre `app` e os providers, como serviço próprio. Só o componente `gateway` da aplicação o chama. A porta 4000 é publicada só em `127.0.0.1`, para o roteiro de governança de [0009](0009-limitar-gasto-e-requisicoes-por-chave.md).

## Consequências

- **Melhora:** a aplicação deixa de conhecer provider, modelo físico, formato e credencial.
- **Piora:** há mais um ponto de falha. Com o gateway parado, F1, F2 e F4 devolvem 503, e o relatório termina em falha. A queda do banco do gateway também derruba as features, como mede [0003](0003-manter-um-banco-para-o-gateway.md).
- **Piora:** são mais dois serviços no compose, justificados em [0003](0003-manter-um-banco-para-o-gateway.md) e [0004](0004-criar-a-chave-da-aplicacao-com-um-job.md).
- **A vigiar:** o LiteLLM teve falhas críticas de segurança divulgadas em 2026-12-18. A versão fica fixada, nunca abaixo de `1.108.33`, e os [avisos oficiais](https://github.com/BerriAI/litellm/security/advisories) precisam ser acompanhados.
- **Não verificado:** Linux. Tudo foi testado no Docker Desktop para macOS (arm64).

## Evidência

Sobe o ambiente em um projeto separado, com volumes vazios e uma rede sem saída, chama a classificação e apaga o projeto. Não edite `gateway/config.yaml` durante o teste: o gateway encerra se o arquivo sumir na hora da leitura.

```bash
docker compose -p sem-internet -f compose.yaml -f - up -d --build --wait app <<'YAML'
networks: {default: {internal: true}}
services: {provider-fake: {ports: !reset []}, gateway: {ports: !reset []}}
YAML
docker compose -p sem-internet exec -T app python - <<'PY'
import json, urllib.request
body = json.dumps({"ticket_id": "TK-1", "text": "Fui cobrado duas vezes no cartao"}).encode()
request = urllib.request.Request("http://127.0.0.1:8080/tickets/classification", body, {"Content-Type": "application/json"})
print(urllib.request.urlopen(request).read().decode())
PY
docker compose -p sem-internet down -v
```

Resultado em 2026-12-31: três subidas em três terminaram com código 0, em 20 a 21 s, na fase 02. Com a configuração da fase 03, uma subida em uma. A resposta foi `{"ticket_id":"TK-1","category":"payment","priority":"high"}`.
