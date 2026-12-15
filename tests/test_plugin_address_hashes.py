"""Every RED4ext.SDK address hash the plugin reaches is in the target game's address list.

RED4ext resolves each hash through the game's `bin/x64/cyberpunk2077_addresses.json`. A hash the list lacks ends the game at
startup (load test 24: the plugin built on SDK a34f0ad, game 2.51). `tests/plugin_address_hashes.txt` names the hashes the
plugin needs. Three checks:

1. Always runs: the committed list is well formed and has no duplicate.
2. Needs the SDK clone at out/third_party/red4ext-sdk (the pinned commit): each listed name is a constant in the SDK's
   AddressHashes.hpp, so the list cannot drift from the header.
3. Needs the game's list, which this repo must not read or commit: set CT_ADDRESSES_JSON to the path of the 2.51 game's
   cyberpunk2077_addresses.json and each listed name's hash must be a key in it. Skipped when the variable is unset.

To run the third check (PowerShell), with the SDK clone in place:

    $env:CT_ADDRESSES_JSON = '<game folder>\\bin\\x64\\cyberpunk2077_addresses.json'; uv run pytest tests/test_plugin_address_hashes.py -q

(Git Bash: `CT_ADDRESSES_JSON='<path>' uv run pytest tests/test_plugin_address_hashes.py -q`.) The file is only read.
"""
import json
import os
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT / "tests" / "plugin_address_hashes.txt"
HEADER = ROOT / "out" / "third_party" / "red4ext-sdk" / "include" / "RED4ext" / "Detail" / "AddressHashes.hpp"


def listed_names():
    names = []
    for line in LIST.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.append(line)
    return names


def listed_values(sdk):
    """The listed entries as hash values: a name is looked up in the SDK header, a 0x... entry is the value itself."""
    return {n: (int(n, 16) if n.startswith("0x") else sdk[n]) for n in listed_names()}


def sdk_hashes():
    """{name: value} of the constants in AddressHashes.hpp."""
    text = HEADER.read_text(encoding="utf-8")
    found = re.findall(r"constexpr std::uint32_t (\w+) = (0x[0-9A-Fa-f]+|\d+)U?L?;", text)
    return {name: int(value, 0) for name, value in found}


def game_keys(path):
    """The hashes in the game's address file: "Addresses" is a list of entries whose "hash" is a decimal string (2.51)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    entries = data.get("Addresses") if isinstance(data, dict) else None
    assert isinstance(entries, list), "the address file has no \"Addresses\" list"
    keys = {int(e["hash"], 10) for e in entries if isinstance(e, dict) and "hash" in e}
    assert keys, "no hash keys read from the address list"
    return keys


def test_the_list_is_well_formed():
    names = listed_names()
    assert len(names) >= 10
    assert len(names) == len(set(names)), "a name is listed twice"
    assert all(re.fullmatch(r"[A-Za-z0-9_]+", n) for n in names), names  # a name, or 0x... for the allocator hashes


@pytest.mark.skipif(not HEADER.is_file(), reason="needs the SDK clone under out/third_party/red4ext-sdk")
def test_every_listed_name_is_a_constant_of_the_sdk_header():
    sdk = sdk_hashes()
    assert len(sdk) > 100, "AddressHashes.hpp was not parsed"
    assert [n for n in listed_names() if not n.startswith("0x") and n not in sdk] == []
    assert [n for n in listed_names() if n.startswith("0x") and int(n, 16) not in sdk.values()] == []


@pytest.mark.skipif(not os.environ.get("CT_ADDRESSES_JSON"),
                    reason="set CT_ADDRESSES_JSON to the game's bin/x64/cyberpunk2077_addresses.json to check the "
                           "hashes against the real 2.51 list (this repo never reads the game folder itself)")
@pytest.mark.skipif(not HEADER.is_file(), reason="needs the SDK clone under out/third_party/red4ext-sdk")
def test_every_listed_hash_is_in_the_games_address_list():
    sdk = sdk_hashes()
    keys = game_keys(os.environ["CT_ADDRESSES_JSON"])
    missing = {n: hex(v) for n, v in listed_values(sdk).items() if v not in keys}
    assert missing == {}, f"hashes the game's address list lacks: {missing}"


def test_game_keys_reads_the_list_form_of_the_address_file(tmp_path):
    # Load test 27, step 0 (15 Dec 2026): 2.51's file holds "Addresses" as a list of entries whose "hash" is a decimal
    # string; reading it as an object found no keys. Shape of the real file, made-up symbols and offsets.
    f = tmp_path / "addresses.json"
    f.write_text(json.dumps({
        "Linker map timestamp": "0",
        "Addresses": [
            {"hash": str(0xC81F0AAB), "secondary hash": "0", "symbol": "a", "offset": "0001:00000010"},
            {"hash": "240386859", "secondary hash": "0", "symbol": "b", "offset": "0001:00000020"},
        ],
    }), encoding="utf-8")
    keys = game_keys(f)
    assert keys == {0xC81F0AAB, 240386859}
    assert 0xFA6B24D0 not in keys  # a hash 2.51 lacks (load test 24) reads as missing
