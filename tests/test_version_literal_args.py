import sys
import zipfile

import pytest

from pdm.backend.exceptions import ConfigError
from pdm.backend.utils import evaluate_module_attribute
from pdm.backend.wheel import WheelBuilder


@pytest.mark.parametrize(
    ("args", "expected"),
    [
        ("", ()),
        ("()", ()),
        ("(  )", ()),
        ("('a)',)", ("a)",)),
        ("((1, 2),)", ((1, 2),)),
        ("({'k': (1, 2)}, [3, 4],)", ({"k": (1, 2)}, [3, 4])),
        ("(1, True, None)", (1, True, None)),
        ("(\n 1,\n 2,\n)", (1, 2)),
    ],
)
def test_literal_arguments(args, expected):
    function, arguments = evaluate_module_attribute("builtins:tuple" + args)
    assert function is tuple
    assert arguments == expected


@pytest.mark.parametrize("suffix", ["(1", "() trailing", "(1) (2)", "(x=1)"])
def test_reject_invalid_literal_call(suffix):
    with pytest.raises(ConfigError):
        evaluate_module_attribute("builtins:tuple" + suffix)


def test_wheel_getter_nested_and_trailing_comma(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    (project / "module.py").write_text("x = 1\n")
    (project / "sample_literal_getter.py").write_text(
        "def get_version(parts, label):\n"
        "    assert label == ')', label\n"
        "    return '.'.join(str(p) for p in parts)\n"
    )
    (project / "pyproject.toml").write_text(
        '[project]\nname = "sample-literal"\ndynamic = ["version"]\nrequires-python = ">=3.9"\n'
        '[tool.pdm.version]\nsource = "call"\n'
        """getter = "sample_literal_getter:get_version((1, 2, 3), ')',)"\n"""
    )
    # Avoid retaining a temporary module when tests share a process.
    monkeypatch.delitem(sys.modules, "sample_literal_getter", raising=False)
    dist = tmp_path / "dist"
    dist.mkdir()
    try:
        with WheelBuilder(project) as builder:
            wheel = builder.build(dist)
    finally:
        sys.modules.pop("sample_literal_getter", None)
    assert wheel.name == "sample_literal-1.2.3-py3-none-any.whl"
    with zipfile.ZipFile(wheel) as archive:
        metadata = archive.read("sample_literal-1.2.3.dist-info/METADATA").decode()
        assert "\nVersion: 1.2.3\n" in metadata
