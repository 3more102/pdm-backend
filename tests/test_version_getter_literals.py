"""Native PEP 517 regressions for literal arguments to the version getter."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class TestVersionGetterLiterals(unittest.TestCase):
    def build(
        self, expression, expected, *, invalid=False, target="wheel", getter="get"
    ):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "package.py").write_text("", encoding="utf-8")
            (root / "version.py").write_text(
                "def get(*args):\n"
                f"    assert args == {expected!r}, args\n"
                "    return '1.2.3'\n\n"
                "class Maker:\n    get = staticmethod(get)\n",
                encoding="utf-8",
            )
            (root / "pyproject.toml").write_text(
                '[project]\nname = "demo"\ndynamic = ["version"]\n'
                'requires-python = ">=3.9"\n'
                '[build-system]\nrequires = []\nbuild-backend = "pdm.backend"\n'
                '[tool.pdm.version]\nsource = "call"\n'
                f"getter = {json.dumps('version:' + getter + expression)}\n",
                encoding="utf-8",
            )
            out = root / "dist"
            out.mkdir()
            cmd = (
                f"from pdm.backend import build_{target}; "
                f"print(build_{target}('dist'))"
            )
            result = subprocess.run(
                [sys.executable, "-c", cmd],
                cwd=root,
                env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
                capture_output=True,
                text=True,
                timeout=10,
            )
            if invalid:
                self.assertNotEqual(result.returncode, 0, result.stdout)
                self.assertIn("ConfigError", result.stderr)
                self.assertFalse(list(out.glob("*.whl")))
            else:
                self.assertEqual(result.returncode, 0, result.stderr)
                if target == "sdist":
                    archives = list(out.glob("*.tar.gz"))
                    self.assertEqual(len(archives), 1)
                    self.assertEqual(archives[0].name, "demo-1.2.3.tar.gz")
                    with tarfile.open(archives[0], "r:gz") as archive:
                        with archive.extractfile("demo-1.2.3/PKG-INFO") as metadata:
                            self.assertIn(b"Version: 1.2.3\n", metadata.read())
                    return
                wheels = list(out.glob("*.whl"))
                self.assertEqual(len(wheels), 1)
                self.assertEqual(wheels[0].name, "demo-1.2.3-py3-none-any.whl")
                with zipfile.ZipFile(wheels[0]) as archive:
                    self.assertIn(
                        b"Version: 1.2.3\n",
                        archive.read("demo-1.2.3.dist-info/METADATA"),
                    )

    def test_plain_name(self):
        self.build("", ())

    def test_empty_call(self):
        self.build("()", ())

    def test_empty_call_with_whitespace(self):
        self.build("( )", ())

    def test_string(self):
        self.build("('dev')", ("dev",))

    def test_multiple_literals(self):
        self.build("(5, True, None)", (5, True, None))

    def test_trailing_comma(self):
        self.build("('dev',)", ("dev",))

    def test_tuple_argument(self):
        self.build("((1, 2),)", ((1, 2),))

    def test_nested_containers(self):
        self.build(
            "({'values': [(1, 2), 3]}, [4, 5])", ({"values": [(1, 2), 3]}, [4, 5])
        )

    def test_closing_parenthesis_in_string(self):
        self.build("('candidate)1')", ("candidate)1",))

    def test_multiline_literals(self):
        self.build("(\n1,\n2,\n)", (1, 2))

    def test_trailing_noncall_text(self):
        self.build("(1) trailing", (1,), invalid=True)

    def test_unclosed_call(self):
        self.build("(1", (), invalid=True)

    def test_keywords_not_supported(self):
        self.build("(version=1)", (), invalid=True)

    def test_sdist_nested_literals(self):
        self.build("((1, 2),)", ((1, 2),), target="sdist")

    def test_editable_trailing_comma(self):
        self.build("('dev',)", ("dev",), target="editable")

    def test_nested_getter_attribute(self):
        self.build("('dev')", ("dev",), getter="Maker.get")


if __name__ == "__main__":
    unittest.main()
