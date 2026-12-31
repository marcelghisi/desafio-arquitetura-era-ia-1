# 0004. Criar a chave da aplicação com um job no compose

- Status: aceita
- Data: 2026-12-31
- Nível: solução

## Contexto

O requisito 5 pede que a aplicação use uma chave do próprio gateway, e o ambiente precisa subir com um comando. No LiteLLM, essa chave nasce por uma chamada à API de administração, depois que o proxy está no ar. Alguém precisa fazer essa chamada sem passo manual.

## Opções consideradas

1. **Um serviço `gateway-keys`**, que roda uma vez a cada subida e termina.
2. **A aplicação usar a master key.** Dispensa o serviço, mas entrega à aplicação a chave de administração do gateway.
3. **Um script de entrada no próprio `gateway`.** Dispensa o serviço, mas o script passa a cuidar de dois processos, e uma falha ao criar a chave fica mais difícil de enxergar. Não foi testado.

## Decisão

Criar o serviço `gateway-keys`. Ele espera o gateway ficar saudável, roda [`gateway/create_key.py`](../../gateway/create_key.py) e cria a chave ou, se ela já existe, a atualiza. Desde a fase 03, faz o mesmo com as duas chaves de demonstração de [0009](0009-limitar-gasto-e-requisicoes-por-chave.md). `app` só sobe depois que ele termina com sucesso.

A chave dá acesso às quatro capacidades de [0002](0002-pedir-uma-capacidade-logica-por-feature.md) e aos destinos de fallback delas, que o gateway só usa se a chave os listar ([0008](0008-trocar-de-provider-e-decidir-o-modelo-fraco-por-feature.md)).

## Consequências

- **Melhora:** a aplicação não recebe a master key nem as chaves dos providers.
- **Melhora:** uma falha ao criar a chave interrompe a subida, com o motivo no log do job.
- **Piora:** a partir da segunda subida, o job espera 16 s antes de zerar o gasto de demonstração, pelo motivo descrito em [0009](0009-limitar-gasto-e-requisicoes-por-chave.md).
- **Piora:** é mais um serviço no compose, que aparece como `Exited (0)` depois de cumprir o papel.
- **A vigiar:** mudar `GATEWAY_API_KEY` no `.env` cria uma chave nova, mas não revoga a antiga. Em produção, a troca precisaria apagar a anterior.
- **A vigiar:** uma capacidade nova precisa entrar em `gateway/config.yaml` e em `create_key.py`. Fora da lista da chave, ela é recusada com 403.

## Evidência

```bash
docker compose ps -a gateway-keys
docker compose logs --no-log-prefix --tail 3 gateway-keys
docker compose exec -T app python - <<'PY'
import json, os, urllib.error, urllib.request
for path, body in (("chat/completions", {"model": "gpt-fake-large", "messages": []}), ("key/generate", {})):
    headers = {"Content-Type": "application/json", "Authorization": "Bearer " + os.environ["GATEWAY_API_KEY"]}
    request = urllib.request.Request("http://gateway:4000/" + path, json.dumps(body).encode(), headers)
    try:
        print(path, urllib.request.urlopen(request).status)
    except urllib.error.HTTPError as error:
        print(path, error.code)
PY
```

Resultado em 2026-12-31: `Exited (0)`, `Chave da aplicação atualizada.` e o mesmo para as duas de demonstração; na primeira subida, com o volume vazio, a mensagem é `Chave da aplicação criada.`. Com a chave da aplicação, pedir um modelo físico devolve 403, e tentar criar outra chave, 401.
