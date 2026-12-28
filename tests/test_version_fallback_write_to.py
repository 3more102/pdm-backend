"""Exercise generated version files through the public PEP 517 build API."""

from __future__ import annotations

import os
import sys
import tarfile
import tempfile
import unittest
import warnings
import zipfile
from pathlib import Path
from unittest.mock import patch

from pdm.backend import build_editable, build_sdist, build_wheel
from pdm.backend._vendor.packaging.version import InvalidVersion
from pdm.backend.exceptions import ConfigError, PDMWarning


class TestFallbackVersionFiles(unittest.TestCase):
    def build(
        self,
        source: str,
        result: str | None,
        extension: str,
        fallback: str | None = "2.1-RC1",
        layout: str = "",
        with_write_to: bool = True,
    ) -> tuple[str, dict[str, str], list[str]]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            package = root / layout / "demo_pkg"
            package.mkdir(parents=True)
            (package / "__init__.py").write_text(
                "# synthetic package\n", encoding="utf-8"
            )
            getter = "_version_getter_" + root.name.replace("-", "_")
            (root / f"{getter}.py").write_text(
                f"def get_version(): return {result!r}\n", encoding="utf-8"
            )
            config = (
                '[project]\nname = "demo-pkg"\ndynamic = ["version"]\n'
                '\n[tool.pdm.version]\n'
                f'source = "{source}"\n'
            )
            if source == "call":
                config += f'getter = "{getter}:get_version"\n'
            if fallback is not None:
                config += f'fallback_version = "{fallback}"\n'
            if with_write_to:
                config += (
                    'write_to = "demo_pkg/_version.py"\n'
                    "write_template = \"__version__ = {!r}\\n\"\n"
                )
            (root / "pyproject.toml").write_text(config, encoding="utf-8")
            build_dir = root / "dist"
            build_dir.mkdir()
            cwd = Path.cwd()
            try:
                os.chdir(root)
                with patch.dict(os.environ):
                    os.environ.pop("PDM_BUILD_SCM_VERSION", None)
                    if source == "scm" and result is not None:
                        os.environ["PDM_BUILD_SCM_VERSION"] = result
                    with warnings.catch_warnings(record=True) as caught:
                        warnings.simplefilter("always")
                        builder = {
                            "wheel": build_wheel,
                            "sdist": build_sdist,
                            "editable": build_editable,
                        }[extension]
                        name = builder(str(build_dir))
            finally:
                os.chdir(cwd)
                sys.modules.pop(getter, None)
            # The editable backend intentionally writes into the source package.
            generated_path = package / "_version.py"
            if extension != "editable":
                self.assertFalse(generated_path.exists())
            artifact = build_dir / name
            if extension in ("editable", "wheel"):
                with zipfile.ZipFile(artifact) as archive:
                    self.assertIsNone(archive.testzip())
                    files = {
                        entry: archive.read(entry).decode()
                        for entry in archive.namelist()
                        if entry.endswith(("_version.py", "METADATA"))
                    }
                if extension == "editable" and generated_path.exists():
                    relative = generated_path.relative_to(root).as_posix()
                    files[relative] = generated_path.read_text(encoding="utf-8")
            else:
                with tarfile.open(artifact) as archive:
                    files = {}
                    for entry in archive.getmembers():
                        if entry.isfile() and entry.name.endswith(
                            ("_version.py", "PKG-INFO")
                        ):
                            content = archive.extractfile(entry)
                            assert content is not None
                            with content:
                                relative = entry.name.split("/", 1)[-1]
                                files[relative] = content.read().decode()
            notices = [
                str(item.message)
                for item in caught
                if issubclass(item.category, PDMWarning)
            ]
            return name, files, notices

    def check_generated(
        self,
        source: str,
        result: str | None,
        extension: str,
        layout: str = "",
    ) -> None:
        name, files, notices = self.build(source, result, extension, layout=layout)
        chosen = "2.1-RC1" if result is None or result == "not-a-version" else result
        parsed = chosen.lower().replace("-", "")
        self.assertIn(parsed, name)
        generated = {
            path: value for path, value in files.items() if path.endswith("_version.py")
        }
        metadata = [
            value
            for path, value in files.items()
            if path.endswith(("METADATA", "PKG-INFO"))
        ]
        self.assertEqual(len(metadata), 1)
        self.assertIn(f"Version: {parsed}\n", metadata[0])
        prefix = f"{layout}/" if layout and extension != "wheel" else ""
        self.assertEqual(
            generated, {f"{prefix}demo_pkg/_version.py": f"__version__ = {chosen!r}\n"}
        )
        if chosen == "2.1-RC1":
            self.assertTrue(any("use fallback_version" in notice for notice in notices))
        else:
            self.assertFalse(
                any("use fallback_version" in notice for notice in notices)
            )

    def test_invalid_scm_override_wheel(self) -> None:
        self.check_generated("scm", "not-a-version", "wheel")

    def test_invalid_scm_override_sdist(self) -> None:
        self.check_generated("scm", "not-a-version", "sdist", "src")

    def test_none_getter_wheel(self) -> None:
        self.check_generated("call", None, "wheel", "src")

    def test_none_getter_sdist(self) -> None:
        self.check_generated("call", None, "sdist")

    def test_invalid_scm_override_editable(self) -> None:
        self.check_generated("scm", "not-a-version", "editable", "src")

    def test_none_getter_editable(self) -> None:
        self.check_generated("call", None, "editable")

    def test_valid_call_editable_control(self) -> None:
        self.check_generated("call", "3.0-RC1", "editable", "src")

    def test_no_scm_wheel_control(self) -> None:
        self.check_generated("scm", None, "wheel")

    def test_no_scm_sdist_control(self) -> None:
        self.check_generated("scm", None, "sdist", "src")

    def test_valid_scm_control(self) -> None:
        self.check_generated("scm", "3.0-RC1", "wheel")

    def test_valid_call_control(self) -> None:
        self.check_generated("call", "3.0-RC1", "sdist", "src")

    def test_without_write_to_control(self) -> None:
        for source, result in (("scm", "not-a-version"), ("call", None)):
            with self.subTest(source=source):
                name, files, notices = self.build(
                    source, result, "wheel", with_write_to=False
                )
                self.assertIn("2.1rc1", name)
                self.assertFalse(any(path.endswith("_version.py") for path in files))
                self.assertTrue(
                    any("use fallback_version" in notice for notice in notices)
                )

    def test_invalid_without_fallback_still_errors(self) -> None:
        for source, result in (("scm", "not-a-version"), ("call", None)):
            with self.subTest(source=source):
                with self.assertRaises(ConfigError):
                    self.build(source, result, "wheel", fallback=None)

    def test_invalid_fallback_still_errors(self) -> None:
        for source, result in (("scm", "not-a-version"), ("call", None)):
            with self.subTest(source=source):
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", PDMWarning)
                    with self.assertRaises(InvalidVersion):
                        self.build(source, result, "wheel", fallback="invalid")


if __name__ == "__main__":
    unittest.main()
