import ast
import unittest

from support import PackageTestCase

import coupling


class ImportsTest(PackageTestCase):
    def measure(self, files):
        package = self.package(files).resolve()
        modules = coupling.find_modules(package)
        trees = {name: ast.parse(file.read_text(encoding="utf-8")) for name, file in modules.items()}
        return coupling.find_dependencies(package, modules, trees)

    def assert_dependencies(self, files, component, expected):
        dependencies, warnings = self.measure(files)
        self.assertEqual(dependencies[component], expected)
        self.assertEqual(warnings, [])

    def test_components_use_dotted_names_and_skip_init(self):
        package = self.package({"main.py": "", "adapters/__init__.py": "", "adapters/gateway.py": ""})
        self.assertEqual(list(coupling.find_modules(package)), ["adapters.gateway", "main"])

    def test_relative_to_package(self):
        self.assert_dependencies(
            {"main.py": "from . import config, llm", "config.py": "", "llm.py": ""}, "main", {"config", "llm"})

    def test_relative_to_module(self):
        self.assert_dependencies({"main.py": "from .schemas import X", "schemas.py": "X = 1"}, "main", {"schemas"})

    def test_relative_one_level_up(self):
        self.assert_dependencies(
            {"adapters/__init__.py": "", "adapters/gateway.py": "from ..ports import Gateway", "ports.py": ""},
            "adapters.gateway", {"ports"})

    def test_relative_sibling_in_subfolder(self):
        # config existe na raiz e na subpasta: um ponto só aponta para a da subpasta.
        self.assert_dependencies(
            {"adapters/__init__.py": "", "adapters/gateway.py": "from . import config", "adapters/config.py": "",
             "config.py": ""},
            "adapters.gateway", {"adapters.config"})

    def test_absolute(self):
        self.assert_dependencies(
            {"main.py": "from helpdesk import config\nimport helpdesk.llm\nfrom helpdesk.schemas import X",
             "config.py": "", "llm.py": "", "schemas.py": ""},
            "main", {"config", "llm", "schemas"})

    def test_submodule_of_subfolder(self):
        self.assert_dependencies(
            {"main.py": "from .domain import types\nimport helpdesk.domain.rules", "domain/__init__.py": "",
             "domain/types.py": "", "domain/rules.py": ""},
            "main", {"domain.types", "domain.rules"})

    def test_name_inside_module_with_the_same_shape_as_submodule(self):
        self.assert_dependencies({"main.py": "from .domain import types", "domain.py": "types = 1"}, "main", {"domain"})

    def test_star_import(self):
        self.assert_dependencies({"main.py": "from .config import *", "config.py": ""}, "main", {"config"})

    def test_import_inside_function(self):
        self.assert_dependencies(
            {"main.py": "def run():\n    from . import config", "config.py": ""}, "main", {"config"})

    def test_repeated_import_counts_once(self):
        files = {"main.py": "from . import config\nfrom .config import A, B\nimport helpdesk.config", "config.py": ""}
        self.assert_dependencies(files, "main", {"config"})
        components, _ = coupling.measure(self.package(files))
        self.assertEqual([(c.name, c.ca, c.ce) for c in components], [("config", 1, 0), ("main", 0, 1)])

    def test_self_import_does_not_count(self):
        self.assert_dependencies({"main.py": "from helpdesk import main"}, "main", set())

    def test_external_and_standard_library_do_not_count(self):
        # json é também o nome de um componente; o import absoluto é o da biblioteca padrão.
        self.assert_dependencies(
            {"main.py": "import json\nfrom openai import OpenAI\nimport helpdesk_tools.config", "json.py": "",
             "config.py": ""}, "main", set())

    def test_import_through_init_is_not_counted_and_warns(self):
        dependencies, warnings = self.measure({
            "main.py": "import os\nfrom .adapters import Gateway",
            "adapters/__init__.py": "from .gateway import Gateway",
            "adapters/gateway.py": "class Gateway: ...",
        })
        self.assertEqual(dependencies, {"main": set(), "adapters.gateway": set()})
        self.assertEqual(len(warnings), 1)
        self.assertRegex(warnings[0], r"main\.py:2: .*helpdesk/adapters/__init__\.py")

    def test_import_of_the_package_itself_warns(self):
        dependencies, warnings = self.measure({"main.py": "from . import VERSION\nimport helpdesk"})
        self.assertEqual(dependencies["main"], set())
        self.assertEqual(len(warnings), 2)


if __name__ == "__main__":
    unittest.main()
