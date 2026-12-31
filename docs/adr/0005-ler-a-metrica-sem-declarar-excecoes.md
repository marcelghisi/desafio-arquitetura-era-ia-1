# 0005. Ler a métrica de acoplamento sem declarar exceções

- Status: aceita; a medição da `main` entra ao fim da fase 03
- Data: 2026-12-31
- Nível: software

## Contexto

Um componente está na zona de dor quando tem A < 0,5, I < 0,5 e D ≥ 0,5: é concreto, e outros dependem dele. Na `v1-coupled`, três estavam nela:

| Componente | Ca | Ce | I | D | Por que doía |
|---|---|---|---|---|---|
| `config` | 6 | 0 | 0,00 | 1,00 | Juntava chaves, modelos e parâmetros de features diferentes |
| `schemas` | 5 | 0 | 0,00 | 1,00 | Juntava os formatos de todas as features |
| `llm` | 4 | 1 | 0,20 | 0,80 | Expunha dois providers, e cada feature escolhia o seu |

A regra permite declarar exceções para componentes concretos que quase nunca mudam.

## Opções consideradas

1. **Dissolver os três.** Cada parte vai para quem a usa, e as features passam a depender de uma abstração.
2. **Manter `schemas` como exceção.** Move menos código, mas os formatos de duas features ainda devem mudar com os modos de execução.
3. **Um protocolo dentro de cada feature, sem módulo comum.** O componente que chama o gateway ficaria com I = 0,00 e D = 1,00, e ele não pode ser exceção.

## Decisão

Dissolver os três e **não declarar nenhuma exceção**.

- `llm` deu lugar a `gateway`, o único componente que chama o AI Gateway, atrás do protocolo `LanguageModel`, de `ports`.
- `config` deixou de existir. Modelos e endereços dos providers foram para a configuração do gateway; o tamanho do lote, para `report`; o caminho dos tickets, para `main`.
- `schemas` deixou de existir. Cada feature tem o próprio formato de saída, e `main`, os de entrada.

O piloto mostrou por que reduzir os dependentes não bastava: com Ce = 0, I é 0 para qualquer Ca de 1 em diante. Com um único dependente, `config` e `schemas` continuaram com D = 1,00.

**A estrutura ficou melhor por um motivo que não é o número:** uma mudança de modelo ou de provider não toca mais em `app/`, e o formato de uma feature muda sem mexer em um arquivo de que as outras dependem.

## Consequências

- **Melhora:** nenhum componente na zona de dor, e as features podem ser testadas com um modelo falso.
- **O D das features subiu**, de 0,20 e 0,25 para 0,50. Elas trocaram várias dependências concretas por uma abstrata; com menos dependências de saída, I cai e D sobe. Não é piora: o que mudou é de quem elas dependem.
- **A vigiar:** as quatro features, `tickets` e `gateway` estão no limite, com I = 0,50. Um segundo importador leva I a 0,33 e põe o componente na zona. Por isso só `main` pode importá-los, regra escrita em `app/CLAUDE.md`.
- **A métrica não vê tudo:** ela conta imports, não o que passa por eles. Um nome de modelo físico escrito dentro de uma feature não mudaria nenhum número.

## Evidência

Mede sem gravar em `metrics/results/`:

```bash
M="$(mktemp -d)"
cp -R app metrics "$M"
python3 "$M/metrics/coupling.py" "$M/app/helpdesk" --name conferencia
cat "$M/metrics/results/conferencia.csv"
```

Resultado em 2026-12-31: `Na zona de dor: nenhum`, com estes valores:

| Componente | Ca | Ce | I | A | D |
|---|---|---|---|---|---|
| `ports` | 6 | 0 | 0,00 | 1,00 | 0,00 |
| `main` | 0 | 6 | 1,00 | 0,00 | 0,00 |
| `classification`, `extraction`, `suggestion`, `report`, `tickets`, `gateway` | 1 | 1 | 0,50 | 0,00 | 0,50 |

A medição da v1 está em [v1-coupled.csv](../../metrics/results/v1-coupled.csv).
