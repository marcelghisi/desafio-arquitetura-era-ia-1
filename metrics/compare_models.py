"""Compara os modelos large e mini nas quatro tarefas do provider simulado.

Uso, com o compose no ar: python3 metrics/compare_models.py
Grava docs/evidence/large-vs-mini.md. Só usa a biblioteca padrão.
"""
import http.client
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TICKETS_FILE = ROOT / "data" / "tickets.jsonl"
REPORT_FILE = ROOT / "docs" / "evidence" / "large-vs-mini.md"

HOST, PORT = "localhost", 8090
TIMEOUT_SECONDS = 60
CONCURRENCY = 240  # abaixo do limite padrão de 256 arquivos abertos no macOS
TICKETS_PER_BATCH = 150  # o mesmo lote de app/helpdesk/config.py na v1
SUGGEST_SAMPLE = 50
EXCERPT_PARAGRAPHS = 3

# Cada tarefa é comparada no provider que a feature usa na v1.
FAMILY = {"classify": "gpt-fake", "extract": "gpt-fake", "topics": "claude-fake", "suggest": "claude-fake"}

_local = threading.local()


def api_key(name: str) -> str:
    if name in os.environ:
        return os.environ[name]
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() == name:
            return value.strip()
    raise SystemExit(f"{name} não está no ambiente nem no .env")


def request(method: str, path: str, body: dict | None = None, headers: dict | None = None) -> dict:
    """Reaproveita uma conexão por thread e reabre uma vez se ela tiver sido encerrada."""
    payload = json.dumps(body) if body is not None else None
    for attempt in (1, 2):
        connection = getattr(_local, "connection", None)
        if connection is None:
            connection = _local.connection = http.client.HTTPConnection(HOST, PORT, timeout=TIMEOUT_SECONDS)
        try:
            connection.request(method, path, payload, {"Content-Type": "application/json", **(headers or {})})
            response = connection.getresponse()
            content = response.read()
            break
        except (ConnectionError, http.client.HTTPException):
            connection.close()
            _local.connection = None
            if attempt == 2:
                raise
    if response.status != 200:
        raise RuntimeError(f"{method} {path} devolveu {response.status}: {content[:200]!r}")
    return json.loads(content)


def ask(model: str, task: str, content: str, keys: dict[str, str]) -> str:
    message = {"model": model, "messages": [{"role": "user", "content": f"TASK: {task}\n{content}"}]}
    if model.startswith("gpt"):
        answer = request("POST", "/openai/v1/chat/completions", message, {"Authorization": f"Bearer {keys['openai']}"})
        return answer["choices"][0]["message"]["content"]
    answer = request("POST", "/anthropic/v1/messages", {**message, "max_tokens": 2000}, {"x-api-key": keys["anthropic"]})
    return answer["content"][0]["text"]


def collect(inputs: dict[str, list[str]], keys: dict[str, str]) -> dict[str, list[tuple[str, str]]]:
    """Devolve, por tarefa, os pares (saída do large, saída do mini) na ordem das entradas."""
    pool = ThreadPoolExecutor(CONCURRENCY)
    try:
        futures = {
            (task, size): [pool.submit(ask, f"{FAMILY[task]}-{size}", task, text, keys) for text in texts]
            # As tarefas mais lentas entram primeiro na fila.
            for task, texts in sorted(inputs.items(), key=lambda item: len(item[1]))
            for size in ("large", "mini")
        }
        return {
            task: list(zip(*([f.result() for f in futures[task, size]] for size in ("large", "mini"))))
            for task in inputs
        }
    finally:
        pool.shutdown(cancel_futures=True)


def number(value: int) -> str:
    return f"{value:,}".replace(",", ".")


def percent(part: int, total: int) -> str:
    return f"{100 * part / total:.1f}%".replace(".", ",")


def excerpt(text: str) -> list[str]:
    paragraphs = [line for line in text.splitlines() if line.strip()][:EXCERPT_PARAGRAPHS]
    return "\n>\n".join(f"> {paragraph}" for paragraph in paragraphs).splitlines()


def field_differences(tickets: list[dict], pairs: list[tuple[dict, dict]], field: str) -> dict[str, list]:
    kinds: dict[str, list] = {"perdido": [], "inventado": [], "trocado": []}
    for ticket, (large, mini) in zip(tickets, pairs):
        expected, got = large[field], mini[field]
        if expected != got:
            kind = "perdido" if got is None else "inventado" if expected is None else "trocado"
            kinds[kind].append((ticket, expected, got))
    return kinds


def render(tickets: list[dict], results: dict[str, list[tuple[str, str]]]) -> str:
    total = len(tickets)
    different = {task: sum(large != mini for large, mini in pairs) for task, pairs in results.items()}
    extracted = [(json.loads(large), json.loads(mini)) for large, mini in results["extract"]]
    fields = {field: field_differences(tickets, extracted, field) for field in ("order_number", "product")}
    either = sum(large != mini for large, mini in extracted)
    both = sum(large["order_number"] != mini["order_number"] and large["product"] != mini["product"]
               for large, mini in extracted)
    swapped = fields["order_number"]["trocado"]
    invoices = sum(f"nota fiscal {got.removeprefix('#')}" in ticket["text"] for ticket, _, got in swapped)
    suggestions = results["suggest"]
    average = [round(sum(len(pair[i]) for pair in suggestions) / len(suggestions)) for i in (0, 1)]
    topics = [(json.loads(large)["topics"], json.loads(mini)["topics"]) for large, mini in results["topics"]]
    counts = sum([(t["topic"], t["count"]) for t in a] != [(t["topic"], t["count"]) for t in b] for a, b in topics)
    examples = sum([t["examples"] for t in a] != [t["examples"] for t in b] for a, b in topics)

    lines = [
        "# Large e mini nas quatro tarefas",
        "",
        "Arquivo gerado por `metrics/compare_models.py`; não edite à mão. Para refazer, com o compose no ar:",
        "",
        "```bash",
        "python3 metrics/compare_models.py",
        "```",
        "",
        "A execução enche o `/admin/calls`, que guarda só as últimas 5.000 chamadas, e chama `/admin/reset` no início "
        "e no fim. Não rode junto com outro cenário que dependa desse registro.",
        "",
        "Cada entrada foi enviada aos dois tamanhos, no provider que a feature usa na v1. O provider é determinístico, "
        "então os números se repetem a cada execução.",
        "",
        "## Resumo",
        "",
        "| Feature | Tarefa | Modelos | Entradas | Saídas diferentes |",
        "|---|---|---|---|---|",
    ]
    for feature, task, unit in (("F1 Classificar", "classify", "tickets"), ("F2 Sugerir", "suggest", "tickets"),
                                ("F3 Relatório", "topics", "lotes"), ("F4 Extrair", "extract", "tickets")):
        size = len(results[task])
        lines.append(f"| {feature} | `{task}` | `{FAMILY[task]}-large` e `{FAMILY[task]}-mini` | {number(size)} {unit} "
                     f"| {number(different[task])} ({percent(different[task], size)}) |")
    lines += [
        "",
        "## F3: temas",
        "",
        f"Os {len(topics)} lotes de até {TICKETS_PER_BATCH} tickets são os mesmos que a v1 monta para o mês inteiro. "
        f"Lotes com temas ou contagens diferentes: {counts}. Lotes com exemplos diferentes: {examples}.",
        "",
        "## F4: onde o mini erra na extração",
        "",
        "Perdido: o large achou e o mini devolveu `null`. Inventado: o large devolveu `null` e o mini, um valor. "
        "Trocado: os dois devolveram valores diferentes.",
        "",
        "| Campo | Perdido | Inventado | Trocado | Total |",
        "|---|---|---|---|---|",
    ]
    for field, kinds in fields.items():
        sizes = [len(items) for items in kinds.values()]
        lines.append(f"| `{field}` | " + " | ".join(number(n) for n in (*sizes, sum(sizes))) + " |")
    lines += [
        "",
        f"Tickets com ao menos um campo diferente: {number(either)} de {number(total)} ({percent(either, total)}), "
        f"{number(both)} deles nos dois campos.",
        "",
        f"Dos {number(len(swapped))} pedidos trocados, em {number(invoices)} o mini devolveu o número da nota fiscal "
        "citada no ticket no lugar do número do pedido.",
        "",
        "Exemplos:",
        "",
    ]
    for field, kinds in fields.items():
        for kind, items in kinds.items():
            if items:
                ticket, expected, got = items[0]
                lines.append(f"- `{field}` {kind}, {ticket['id']}: \"{ticket['text']}\" — large "
                             f"`{json.dumps(expected, ensure_ascii=False)}`, mini `{json.dumps(got, ensure_ascii=False)}`")
    large, mini = suggestions[0]
    lines += [
        "",
        "## F2: tamanho e texto da sugestão",
        "",
        f"Tamanho médio em {len(suggestions)} tickets: {number(average[0])} caracteres no large e "
        f"{number(average[1])} no mini.",
        "",
        f"Exemplo, {tickets[0]['id']}: \"{tickets[0]['text']}\"",
        "",
        f"Início da sugestão do large ({number(len(large))} caracteres):",
        "",
        *excerpt(large),
        "",
        f"Início da sugestão do mini ({number(len(mini))} caracteres):",
        "",
        *excerpt(mini),
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    keys = {"openai": api_key("FAKE_OPENAI_KEY"), "anthropic": api_key("FAKE_ANTHROPIC_KEY")}
    tickets = [json.loads(line) for line in TICKETS_FILE.read_text(encoding="utf-8").splitlines()]
    texts = [ticket["text"] for ticket in tickets]
    batches = ["\n".join(f"[{t['id']}] {t['text']}" for t in tickets[first:first + TICKETS_PER_BATCH])
               for first in range(0, len(tickets), TICKETS_PER_BATCH)]
    inputs = {"classify": texts, "extract": texts, "topics": batches, "suggest": texts[:SUGGEST_SAMPLE]}

    try:
        request("POST", "/admin/reset")
        results = collect(inputs, keys)
        request("POST", "/admin/reset")
    except (OSError, http.client.HTTPException, RuntimeError) as error:
        sys.exit(f"A comparação não terminou e nada foi gravado: {error}")

    REPORT_FILE.parent.mkdir(parents=True, exist_ok=True)
    REPORT_FILE.write_text(render(tickets, results), encoding="utf-8")
    print(f"Gravado em {REPORT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
