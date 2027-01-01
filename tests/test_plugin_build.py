"""The RED4ext plugin builds with the host's MSVC (scripts/build_plugin.ps1) and has the shape RED4ext loads.

Skipped where the SDK clone (out/third_party/red4ext-sdk, gitignored) or Visual Studio is missing. The DLL is never run
here: its tables are read from the file. Exports: the four entry points RED4ext calls. Imports: system DLLs only, so a
player needs no Visual C++ runtime (/MT).
"""
import os
import re
import shutil
import struct
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SDK = ROOT / "out" / "third_party" / "red4ext-sdk"
VSWHERE = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "Microsoft Visual Studio/Installer/vswhere.exe"
PWSH = shutil.which("pwsh") or shutil.which("powershell")

pytestmark = pytest.mark.skipif(
    os.name != "nt" or not (SDK / "include").is_dir() or not VSWHERE.is_file() or PWSH is None,
    reason="needs Windows, Visual Studio and the RED4ext SDK clone under out/third_party",
)


def pe_tables(data):
    """(exported names, imported DLL names) of a PE32+ file."""
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[pe:pe + 4] == b"PE\0\0"
    nsec = struct.unpack_from("<H", data, pe + 6)[0]
    opt = pe + 24
    assert struct.unpack_from("<H", data, opt)[0] == 0x20B  # PE32+: a 64-bit DLL
    dirs = opt + 112
    secs = opt + struct.unpack_from("<H", data, pe + 20)[0]

    def off(rva):
        for i in range(nsec):
            s = secs + 40 * i
            vsize, va, rsize, raw = struct.unpack_from("<IIII", data, s + 8)
            if va <= rva < va + max(vsize, rsize):
                return rva - va + raw
        raise ValueError(rva)

    def cstr(rva):
        o = off(rva)
        return data[o:data.index(b"\0", o)].decode()

    exp_rva = struct.unpack_from("<I", data, dirs)[0]
    e = off(exp_rva)
    count, names_rva = struct.unpack_from("<I", data, e + 24)[0], struct.unpack_from("<I", data, e + 32)[0]
    exports = [cstr(struct.unpack_from("<I", data, off(names_rva) + 4 * i)[0]) for i in range(count)]

    imp_rva = struct.unpack_from("<I", data, dirs + 8)[0]
    imports, d = [], off(imp_rva)
    while True:
        name_rva = struct.unpack_from("<I", data, d + 12)[0]
        if name_rva == 0:
            break
        imports.append(cstr(name_rva).lower())
        d += 20
    return exports, imports


@pytest.fixture(scope="module")
def dll(tmp_path_factory):
    out = tmp_path_factory.mktemp("plugin")
    r = subprocess.run([PWSH, "-NoProfile", "-File", str(ROOT / "scripts" / "build_plugin.ps1"), "-Out", str(out)],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    path = out / "CompletionTracker.dll"
    assert path.is_file()
    return path


def test_entry_points_exported(dll):
    exports, _ = pe_tables(dll.read_bytes())
    assert {"Supports", "Query", "Main"} <= set(exports)


def test_no_runtime_dll_needed(dll):
    _, imports = pe_tables(dll.read_bytes())
    assert imports, "the import table was not read"
    assert not [i for i in imports if i.startswith(("vcruntime", "msvcp", "ucrtbase", "api-ms-win-crt"))], imports
    assert set(imports) <= {"kernel32.dll", "user32.dll", "shell32.dll", "ole32.dll"}, imports


def test_build_warning_free(dll):
    log = (dll.parent / "build.log").read_text(errors="replace")
    assert "warning" not in log.lower(), log


def test_no_build_output_left_in_the_repo_root(dll):
    assert not [p.name for p in ROOT.iterdir() if p.suffix.lower() in (".exp", ".lib", ".obj")]


# The game build the plugin targets: patch 2.51, file version 3.0.88.65183 (load test 24, 15 Dec 2026).
GAME_FILEVER = (3, 0, 88, 65183)


def test_the_sdk_headers_know_the_game_build_and_the_plugin_targets_it():
    # Headers older than the game describe old layouts: built on tag 1.0.0 (2.31 layouts) the plugin crashed 2.50 at start
    # (load test 7). So the SDK must define the game's build, and the plugin must pin itself to it, not "independent".
    import re
    runtime = (SDK / "include" / "RED4ext" / "Api" / "v1" / "Runtime.hpp").read_text(encoding="utf-8")
    m = re.search(r"#define RED4EXT_V1_RUNTIME_VERSION_2_51 RED4EXT_V1_FILEVER\((\d+), (\d+), (\d+), (\d+)\)", runtime)
    assert m, "the SDK at out/third_party/red4ext-sdk has no 2.51 runtime: wrong commit"
    assert tuple(int(x) for x in m.groups()) == GAME_FILEVER
    main = (ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8")
    assert re.search(r"aInfo->runtime = (RED4EXT_V1_RUNTIME_VERSION_2_51|RED4EXT_V1_FILEVER\(3, 0, 88, 65183\));", main)


def test_every_sdk_address_hash_in_the_dll_is_in_the_committed_list(dll):
    # Each hash constant of AddressHashes.hpp that occurs in the DLL (as a 32-bit immediate) is looked up in the game's
    # address list at run time; a missing one ends the game (load test 24). tests/plugin_address_hashes.txt names them.
    import re
    header = (SDK / "include" / "RED4ext" / "Detail" / "AddressHashes.hpp").read_text(encoding="utf-8")
    sdk = {n: int(v, 0) for n, v in re.findall(r"constexpr std::uint32_t (\w+) = (0x[0-9A-Fa-f]+|\d+)U?L?;", header)}
    assert len(sdk) > 100
    data = dll.read_bytes()
    in_dll = sorted(n for n, v in sdk.items() if struct.pack("<I", v) in data)
    entries = {l.split("#", 1)[0].strip() for l in (ROOT / "tests" / "plugin_address_hashes.txt").read_text(
        encoding="utf-8").splitlines()} - {""}
    listed = {sdk[e] if e in sdk else int(e, 16) for e in entries}  # an entry is a name or a 0x... value
    assert in_dll, "no hash found in the DLL: the scan did not examine it"
    assert [n for n in in_dll if sdk[n] not in listed] == []


# ---- the load-test diagnostics (docs/research/loadgame-slow-list.md): absent from every build but one made with -Diag ----

def test_the_plugin_diagnostics_are_off_by_default_in_the_sources():
    main = (ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8")
    assert "#define CT_PLUGIN_DIAG" not in main
    assert main.index("#ifdef CT_PLUGIN_DIAG") < main.index("constexpr bool kDiag = true;") < main.index("#else") < main.index("constexpr bool kDiag = false;")
    script = (ROOT / "scripts" / "build_plugin.ps1").read_text(encoding="utf-8")
    assert script.count("CT_PLUGIN_DIAG") == 2 and 'if ($Diag) { "/DCT_PLUGIN_DIAG " }' in script  # the comment and the one conditional define


def test_the_release_dll_carries_no_diagnostics(dll):
    data = dll.read_bytes()
    assert b"ct_plugin_diag" not in data and "ct_plugin_diag".encode("utf-16-le") not in data and b"[CTP]" not in data


def test_a_diag_dll_builds_clean_and_carries_the_log(tmp_path):
    r = subprocess.run([PWSH, "-NoProfile", "-File", str(ROOT / "scripts" / "build_plugin.ps1"), "-Out", str(tmp_path), "-Diag"],
                       capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stdout + r.stderr
    data = (tmp_path / "CompletionTracker.dll").read_bytes()
    assert "ct_plugin_diag.log".encode("utf-16-le") in data and b"[CTP]" in data
    assert "warning" not in (tmp_path / "build.log").read_text(errors="replace").lower()
    _, imports = pe_tables(data)
    assert set(imports) <= {"kernel32.dll", "user32.dll", "shell32.dll", "ole32.dll"}, imports


# ---- no path of the build machine in the file players download (1.2.2 carried one from an SDK header) ----

def absolute_paths(data):
    """Windows paths with a drive letter, as plain and as UTF-16 text; a web address is none."""
    plain = re.findall(rb"[A-Za-z]:[\\/](?![\\/])[ -~]{3,}", data)
    wide = re.findall(rb"[A-Za-z]\0:\0[\\/]\0(?![\\/])(?:[ -~]\0){3,}", data)
    return plain + wide


def test_the_path_search_finds_both_kinds_of_text():
    path = "D:\\work\\sdk\\file.hpp"
    assert absolute_paths(b"\1\2" + path.encode() + b"\0") == [path.encode()]
    assert absolute_paths(b"\1\2" + path.encode("utf-16-le") + b"\0\0") == [path.encode("utf-16-le")]
    web = "https://example.org/page"
    assert absolute_paths(web.encode() + b"\0\0" + web.encode("utf-16-le")) == []


def test_the_release_dll_names_no_folder_of_the_build_machine(dll):
    data = dll.read_bytes()
    assert "DynArray.hpp".encode("utf-16-le") in data, "the SDK header's name is gone: is this search still looking at the right text?"
    assert not absolute_paths(data)
