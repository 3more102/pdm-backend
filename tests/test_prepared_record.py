"""Verify the final RECORD is generated from the finished wheel."""

import csv
import hashlib
import io
import zipfile
from base64 import urlsafe_b64encode

import pytest

from pdm import backend


@pytest.mark.parametrize("editable", [False, True])
@pytest.mark.parametrize("prepared_record", [False, True])
def test_build_with_prepared_record(tmp_path, monkeypatch, editable, prepared_record):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "record-demo"\nversion = "1.0"\n'
        '[build-system]\nrequires = ["pdm-backend"]\n'
        'build-backend = "pdm.backend"\n',
        encoding="utf-8",
    )
    (tmp_path / "record_demo.py").write_text("answer = 42\n", encoding="utf-8")
    metadata_dir = tmp_path / "metadata"
    prepare = (
        backend.prepare_metadata_for_build_editable
        if editable
        else backend.prepare_metadata_for_build_wheel
    )
    build = backend.build_editable if editable else backend.build_wheel
    dist_info = prepare(str(metadata_dir))
    prepared = metadata_dir / dist_info

    if prepared_record:
        (prepared / "RECORD").write_text("stale.py,,\n", encoding="utf-8")
    (prepared / "extra").mkdir()
    # A RECORD in a subdirectory is not the wheel's own RECORD.
    (prepared / "extra" / "RECORD").write_bytes(b"frontend metadata\n")
    output = tmp_path / "dist"
    name = build(str(output), metadata_directory=str(prepared))

    with zipfile.ZipFile(output / name) as wheel:
        record_name = f"{dist_info}/RECORD"
        names = wheel.namelist()
        assert len(names) == len(set(names))
        assert names.count(record_name) == 1
        assert wheel.read(f"{dist_info}/extra/RECORD") == b"frontend metadata\n"
        rows = list(csv.reader(io.StringIO(wheel.read(record_name).decode("utf-8"))))
        assert len(rows) == len(names)
        assert {row[0] for row in rows} == set(names)
        for path, digest, size in rows:
            if path == record_name:
                assert (digest, size) == ("", "")
            else:
                data = wheel.read(path)
                expected = urlsafe_b64encode(hashlib.sha256(data).digest())
                assert digest == "sha256=" + expected.decode().rstrip("=")
                assert size == str(len(data))

    if prepared_record:
        assert (prepared / "RECORD").read_text(encoding="utf-8") == "stale.py,,\n"
