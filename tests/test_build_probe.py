import importlib.util
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("build_probe", os.path.join(ROOT, "scripts", "build_probe.py"))
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)

PREFIX = "bin/x64/plugins/cyber_engine_tweaks/mods/journal_dump/"


def test_zip_layout(tmp_path):
    out = bp.build(tmp_path / "out")
    assert out.name == "journal_dump_probe.zip"
    with zipfile.ZipFile(out) as z:
        names = z.namelist()
        assert PREFIX + "init.lua" in names
        assert PREFIX + "README.md" in names
        assert all(n.startswith(PREFIX) for n in names)
        assert z.read(PREFIX + "init.lua") == open(os.path.join(ROOT, "probe", "journal_dump", "init.lua"), "rb").read()


def test_zip_has_no_backslashes_or_output_files(tmp_path):
    out = bp.build(tmp_path / "out")
    with zipfile.ZipFile(out) as z:
        for n in z.namelist():
            assert "\\" not in n
            assert not n.endswith((".tsv", ".done", "summary.txt", ".pyc"))


def test_out_is_gitignored():
    assert "out/" in open(os.path.join(ROOT, ".gitignore")).read().split()
