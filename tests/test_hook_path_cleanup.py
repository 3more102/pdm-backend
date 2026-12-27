"""The configured local-hook import context is temporary even if loading fails."""

import os
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

from pdm.backend import build_sdist, build_wheel, get_requires_for_build_wheel
from pdm.backend.utils import import_module_at_path


class TestHookPathCleanup(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.before = sys.path[:]
        self.addCleanup(self.restore_sys_path)

    def restore_sys_path(self) -> None:
        sys.path[:] = self.before

    def hook(self, source: str) -> Path:
        path = self.root / "hook.py"
        path.write_text(source, encoding="utf-8")
        return path

    def test_successful_hook_restores_path(self) -> None:
        module = import_module_at_path(self.hook("VALUE = 42"), context=self.root)
        self.assertEqual(module.VALUE, 42)
        self.assertEqual(sys.path, self.before)

    def test_failed_hook_restores_path(self) -> None:
        path = self.hook("raise RuntimeError('synthetic hook failure')")
        with self.assertRaisesRegex(RuntimeError, "synthetic hook failure"):
            import_module_at_path(path, context=self.root)
        self.assertEqual(sys.path, self.before)

    def test_missing_hook_file_restores_path(self) -> None:
        with self.assertRaises(FileNotFoundError):
            import_module_at_path(self.root / "missing.py", context=self.root)
        self.assertEqual(sys.path, self.before)

    def test_syntax_error_restores_path(self) -> None:
        path = self.hook("VALUE = (")
        with self.assertRaises(SyntaxError):
            import_module_at_path(path, context=self.root)
        self.assertEqual(sys.path, self.before)

    def test_existing_context_entry_preserved(self) -> None:
        sys.path.append(str(self.root))
        expected = sys.path[:]
        path = self.hook("raise ValueError('synthetic')")
        with self.assertRaises(ValueError):
            import_module_at_path(path, context=self.root)
        self.assertEqual(sys.path, expected)

    def test_successful_hook_imports_sibling(self) -> None:
        # Use a unique synthetic module name and clean it from sys.modules.
        name = "_pdm_hook_cleanup_synthetic_sibling"
        sibling = self.root / (name + ".py")
        sibling.write_text("VALUE = 17", encoding="utf-8")
        self.addCleanup(sys.modules.pop, name, None)
        module = import_module_at_path(
            self.hook(f"from {name} import VALUE"), context=self.root
        )
        self.assertEqual(module.VALUE, 17)
        self.assertEqual(sys.path, self.before)

    def test_context_free_failure_does_not_touch_path(self) -> None:
        with self.assertRaises(RuntimeError):
            import_module_at_path(self.hook("raise RuntimeError('synthetic')"))
        self.assertEqual(sys.path, self.before)

    def test_hook_added_path_not_removed_instead_of_context(self) -> None:
        additional = str(self.root / "separate")
        path = self.hook(f"import sys\nsys.path.insert(0, {additional!r})\n")
        import_module_at_path(path, context=self.root)
        self.assertEqual(sys.path, [additional] + self.before)

    def test_failing_hook_added_path_is_not_removed(self) -> None:
        additional = str(self.root / "separate")
        path = self.hook(
            f"import sys\nsys.path.insert(0, {additional!r})\n"
            "raise RuntimeError('synthetic failure')"
        )
        with self.assertRaisesRegex(RuntimeError, "synthetic failure"):
            import_module_at_path(path, context=self.root)
        self.assertEqual(sys.path, [additional] + self.before)

    def test_hook_that_removes_own_context_leaves_other_entries(self) -> None:
        path = self.hook("import sys\nsys.path.pop(0)")
        import_module_at_path(path, context=self.root)
        self.assertEqual(sys.path, self.before)

    def test_pep517_entrypoint_failed_custom_hook(self) -> None:
        (self.root / "pyproject.toml").write_text(
            '[project]\nname = "synthetic-hook-test"\nversion = "1.0"\n'
            '[tool.pdm.build]\ncustom-hook = "hook.py"\n',
            encoding="utf-8",
        )
        self.hook("raise RuntimeError('synthetic public hook failure')")
        cwd = Path.cwd()
        try:
            os.chdir(self.root)
            with self.assertRaisesRegex(RuntimeError, "synthetic public hook failure"):
                get_requires_for_build_wheel()
        finally:
            os.chdir(cwd)
        self.assertEqual(sys.path, self.before)

    def test_public_artifact_builds_with_local_hook(self) -> None:
        package = self.root / "synthetic_package"
        package.mkdir()
        (package / "__init__.py").write_text("VALUE = 1", encoding="utf-8")
        (self.root / "pyproject.toml").write_text(
            '[project]\nname = "synthetic-hook-test"\nversion = "1.0"\n'
            '[tool.pdm.build]\ncustom-hook = "hook.py"\n',
            encoding="utf-8",
        )
        name = "_pdm_hook_cleanup_build_sibling"
        (self.root / (name + ".py")).write_text("VALUE = 17", encoding="utf-8")
        self.addCleanup(sys.modules.pop, name, None)
        self.hook(f"from {name} import VALUE\nassert VALUE == 17")
        destination = self.root / "dist"
        cwd = Path.cwd()
        try:
            os.chdir(self.root)
            wheel = build_wheel(str(destination))
            sdist = build_sdist(str(destination))
        finally:
            os.chdir(cwd)
        with zipfile.ZipFile(destination / wheel) as zf:
            self.assertEqual(zf.read("synthetic_package/__init__.py"), b"VALUE = 1")
            self.assertTrue(any(n.endswith(".dist-info/RECORD") for n in zf.namelist()))
            self.assertIsNone(zf.testzip())
        with tarfile.open(destination / sdist) as tf:
            names = tf.getnames()
            self.assertTrue(
                any(n.endswith("/synthetic_package/__init__.py") for n in names)
            )
            self.assertTrue(any(n.endswith("/PKG-INFO") for n in names))
        self.assertEqual(sys.path, self.before)

    def test_pep517_entrypoint_successful_custom_hook(self) -> None:
        (self.root / "pyproject.toml").write_text(
            '[project]\nname = "synthetic-hook-test"\nversion = "1.0"\n'
            '[tool.pdm.build]\ncustom-hook = "hook.py"\n',
            encoding="utf-8",
        )
        self.hook("VALUE = 42")
        cwd = Path.cwd()
        try:
            os.chdir(self.root)
            self.assertEqual(get_requires_for_build_wheel(), [])
        finally:
            os.chdir(cwd)
        self.assertEqual(sys.path, self.before)


if __name__ == "__main__":
    unittest.main()
