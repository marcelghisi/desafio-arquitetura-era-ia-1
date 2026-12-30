import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import PackageTestCase

import coupling


class AbstractnessTest(PackageTestCase):
    def abstractness(self, code):
        components, _ = coupling.measure(self.package({"module.py": code}))
        return components[0].abstractness

    def test_direct_inheritance_is_abstract(self):
        for base in ("Protocol", "typing.Protocol", "Protocol[T]", "typing.Protocol[T]", "ABC", "abc.ABC"):
            with self.subTest(base=base):
                self.assertEqual(self.abstractness(f"class Port({base}): ..."), 1.0)

    def test_implementation_of_a_port_is_concrete(self):
        self.assertEqual(self.abstractness("class Port(Protocol): ...\nclass Gateway(Port): ..."), 0.5)

    def test_plain_class_is_concrete(self):
        self.assertEqual(self.abstractness("class A: ...\nclass B(BaseModel): ..."), 0.0)

    def test_module_without_classes(self):
        self.assertEqual(self.abstractness("X = 1"), 0.0)


class ComponentTest(unittest.TestCase):
    def test_isolated_component(self):
        component = coupling.Component("alone", ca=0, ce=0, abstractness=0.0)
        self.assertEqual((component.instability, component.distance), (0.0, 1.0))

    def test_instability_and_distance(self):
        component = coupling.Component("llm", ca=4, ce=1, abstractness=0.0)
        self.assertAlmostEqual(component.instability, 0.2)
        self.assertAlmostEqual(component.distance, 0.8)

    def test_stable_and_abstract_is_on_the_main_sequence(self):
        self.assertEqual(coupling.Component("ports", ca=3, ce=0, abstractness=1.0).distance, 0.0)


class CommandTest(PackageTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.results = Path(folder.name) / "results"
        patch = mock.patch.object(coupling, "RESULTS_DIR", self.results)
        patch.start()
        self.addCleanup(patch.stop)

    def run_command(self, *arguments):
        self.stderr = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(self.stderr):
            coupling.main([str(argument) for argument in arguments])

    def test_writes_csv_in_alphabetical_order(self):
        package = self.package({
            "main.py": "from . import a, b\nfrom .adapters import gateway",
            "a.py": "from .ports import Port",
            "b.py": "from .ports import Port",
            "ports.py": "class Port(Protocol): ...\nclass Text: ...\nclass Number: ...",
            "adapters/__init__.py": "",
            "adapters/gateway.py": "from ..ports import Port",
        })
        self.run_command(package, "--name", "sample")
        self.assertEqual((self.results / "sample.csv").read_text(encoding="utf-8"), (
            "component,ca,ce,i,a,d\n"
            "a,1,1,0.50,0.00,0.50\n"
            "adapters.gateway,1,1,0.50,0.00,0.50\n"
            "b,1,1,0.50,0.00,0.50\n"
            "main,0,3,1.00,0.00,0.00\n"
            "ports,3,0,0.00,0.33,0.67\n"
        ))
        self.assertEqual(self.stderr.getvalue(), "")

    def test_writes_identical_files_on_every_run(self):
        package = self.package({"main.py": "from . import config", "config.py": ""})
        runs = []
        for _ in range(2):
            self.run_command(package, "--name", "sample")
            runs.append({file.name: file.read_bytes() for file in self.results.iterdir()})
        self.assertEqual(set(runs[0]), {"sample.csv", "sample.svg"})
        self.assertEqual(runs[0], runs[1])

    def test_distance_is_rounded_only_when_written(self):
        # I = 2/3 e A = 1/6: D = 0,1667 vira 0,17. Com os valores já arredondados (0,67 + 0,17) seria 0,16.
        package = self.package({
            "x.py": "from . import p, q\nclass P(Protocol): ...\n" + "".join(f"class C{n}: ...\n" for n in range(5)),
            "p.py": "", "q.py": "", "user.py": "from . import x",
        })
        self.run_command(package, "--name", "sample")
        self.assertIn("x,1,2,0.67,0.17,0.17\n", (self.results / "sample.csv").read_text(encoding="utf-8"))

    def test_warning_goes_to_stderr(self):
        self.run_command(self.package({"main.py": "from . import VERSION"}), "--name", "sample")
        self.assertRegex(self.stderr.getvalue(), r"^aviso: .*main\.py:1: ")

    def test_invalid_input_writes_nothing(self):
        empty = self.package({})
        broken = self.package({"main.py": "def ("})
        for arguments in ((empty / "missing", "--name", "x"), (empty, "--name", "x"), (broken, "--name", "x"),
                          (empty, "--name", "../x")):
            with self.subTest(arguments=arguments), self.assertRaises(SystemExit) as stop:
                self.run_command(*arguments)
            self.assertNotIn(stop.exception.code, (0, None))
        self.assertFalse(self.results.exists())


if __name__ == "__main__":
    unittest.main()
