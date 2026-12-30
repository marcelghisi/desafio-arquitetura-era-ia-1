"""Mede o acoplamento dos componentes de um pacote Python (Main Sequence).

Uso: python3 metrics/coupling.py <caminho>/app/helpdesk --name <nome>
Grava metrics/results/<nome>.csv e <nome>.svg. Só usa a biblioteca padrão.

Régua: componente é cada módulo .py do pacote, com subpastas em nome pontuado,
exceto os __init__.py. Dependência é um import que resolve para outro componente.
"""
import argparse
import ast
import csv
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import chart

RESULTS_DIR = Path(__file__).resolve().parent / "results"
HEADER = ["component", "ca", "ce", "i", "a", "d"]
ABSTRACT_BASES = {"Protocol", "ABC"}


@dataclass(frozen=True)
class Component:
    name: str
    ca: int
    ce: int
    abstractness: float

    @property
    def instability(self) -> float:
        total = self.ca + self.ce
        return self.ce / total if total else 0.0

    @property
    def distance(self) -> float:
        return abs(self.abstractness + self.instability - 1)

    @property
    def in_pain_zone(self) -> bool:
        """Com os valores arredondados, os mesmos que o CSV publica."""
        return (round(self.abstractness, 2) < 0.5 and round(self.instability, 2) < 0.5
                and round(self.distance, 2) >= 0.5)


def find_modules(package: Path) -> dict[str, Path]:
    """Nome pontuado de cada componente, relativo ao pacote."""
    return {
        ".".join(file.relative_to(package).with_suffix("").parts): file
        for file in sorted(package.rglob("*.py"))
        if file.name != "__init__.py"
    }


def import_targets(node: ast.Import | ast.ImportFrom, package: str, folder: tuple[str, ...],
                   modules: dict[str, Path]) -> Iterator[str]:
    """Alvos do import dentro do pacote, em nome pontuado. Imports externos não geram nada.

    `folder` é a pasta do arquivo que importa, relativa ao pacote. O alvo "" é o próprio pacote.
    """
    if isinstance(node, ast.Import):
        for alias in node.names:
            root, _, target = alias.name.partition(".")
            if root == package:
                yield target
        return

    parts = tuple(node.module.split(".")) if node.module else ()
    if node.level:
        levels_up = node.level - 1
        if levels_up > len(folder):
            return
        parts = folder[:len(folder) - levels_up] + parts
    elif parts[0] == package:
        parts = parts[1:]
    else:
        return

    base = ".".join(parts)
    for alias in node.names:
        # `from .domain import types` aponta para domain.types, se existir, ou para o módulo domain.
        submodule = ".".join((*parts, alias.name))
        yield submodule if submodule in modules else base


def find_dependencies(package: Path, modules: dict[str, Path],
                      trees: dict[str, ast.Module]) -> tuple[dict[str, set[str]], list[str]]:
    dependencies: dict[str, set[str]] = {name: set() for name in modules}
    warnings = []
    for name, file in modules.items():
        folder = file.relative_to(package).parent.parts
        for node in ast.walk(trees[name]):
            if not isinstance(node, (ast.Import, ast.ImportFrom)):
                continue
            for target in dict.fromkeys(import_targets(node, package.name, folder, modules)):
                if target in modules:
                    if target != name:
                        dependencies[name].add(target)
                else:
                    place = "/".join(filter(None, [package.name, *target.split("."), "__init__.py"]))
                    warnings.append(f"{file}:{node.lineno}: import resolve para {place}, "
                                    "que não é componente; a dependência não foi contada")
    return dependencies, warnings


def is_abstract(node: ast.ClassDef) -> bool:
    """Herança direta de Protocol ou ABC. Quem implementa uma porta é concreto."""
    for base in node.bases:
        if isinstance(base, ast.Subscript):  # Protocol[T]
            base = base.value
        name = base.attr if isinstance(base, ast.Attribute) else getattr(base, "id", None)
        if name in ABSTRACT_BASES:
            return True
    return False


def abstractness(tree: ast.Module) -> float:
    classes = [node for node in ast.walk(tree) if isinstance(node, ast.ClassDef)]
    return sum(map(is_abstract, classes)) / len(classes) if classes else 0.0


def measure(package: Path) -> tuple[list[Component], list[str]]:
    """Componentes em ordem alfabética e avisos sobre imports não contados."""
    package = package.resolve()
    modules = find_modules(package)
    trees = {name: ast.parse(file.read_text(encoding="utf-8"), filename=str(file)) for name, file in modules.items()}
    dependencies, warnings = find_dependencies(package, modules, trees)
    components = [
        Component(
            name=name,
            ca=sum(name in targets for targets in dependencies.values()),
            ce=len(dependencies[name]),
            abstractness=abstractness(trees[name]),
        )
        for name in sorted(modules)
    ]
    return components, warnings


def write_csv(components: list[Component], file: Path) -> None:
    with file.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(HEADER)
        for c in components:
            writer.writerow([c.name, c.ca, c.ce, f"{c.instability:.2f}", f"{c.abstractness:.2f}", f"{c.distance:.2f}"])


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Mede o acoplamento dos componentes de um pacote Python.")
    parser.add_argument("package", type=Path, help="pasta do pacote, por exemplo app/helpdesk")
    parser.add_argument("--name", required=True, help="nome dos arquivos de resultado, por exemplo v1-coupled")
    options = parser.parse_args(arguments)

    if not re.fullmatch(r"[\w.-]+", options.name):
        parser.error("--name aceita só letras, números, ponto, hífen e sublinhado")
    if not options.package.is_dir():
        sys.exit(f"Pasta não encontrada: {options.package}")
    try:
        components, warnings = measure(options.package)
    except SyntaxError as error:
        sys.exit(f"Não foi possível ler {error.filename}:{error.lineno}: {error.msg}")
    if not components:
        sys.exit(f"Nenhum módulo .py em {options.package}")

    for warning in warnings:
        print(f"aviso: {warning}", file=sys.stderr)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    csv_file = RESULTS_DIR / f"{options.name}.csv"
    write_csv(components, csv_file)
    chart_file = RESULTS_DIR / f"{options.name}.svg"
    chart_file.write_text(chart.render(components, options.name), encoding="utf-8")
    pain = [component.name for component in components if component.in_pain_zone]
    print(f"{len(components)} componentes medidos em {csv_file} e {chart_file}")
    print(f"Na zona de dor: {', '.join(pain) or 'nenhum'}")


if __name__ == "__main__":
    main()
