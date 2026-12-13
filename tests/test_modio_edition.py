"""Static checks of the mod.io edition (modio/, D50 (a)): script-only, vanilla game APIs only, so CDPR's official script
compiler (REDmod validate-mod-scripts) can take it. The compiler itself is not run here; these checks keep out what its
guides rule out and tie the count rules to the Nexus edition's (count.lua, vanilla_quests.lua)."""

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MOD_DIR = ROOT / "modio" / "CompletionTracker"
SCRIPTS = MOD_DIR / "r6" / "scripts" / "CompletionTrackerLite"
MAIN_REDS = ROOT / "mod" / "r6" / "scripts" / "CompletionTracker"
COUNT_LUA = ROOT / "mod" / "completion_tracker" / "count.lua"
VANILLA_LUA = ROOT / "mod" / "completion_tracker" / "vanilla_quests.lua"


def strip_comments(text):
    return re.sub(r"//[^\n]*", "", text)


def edition_files():
    return sorted(SCRIPTS.glob("*.reds"))


def edition_code():
    code = "\n".join(strip_comments(f.read_text(encoding="utf-8")) for f in edition_files())
    assert code.strip(), "no scripts under modio/: a check on nothing proves nothing"
    return code


def test_the_edition_has_scripts():
    assert len(edition_files()) >= 3


def test_only_info_json_and_reds_files_ship():
    """No settings file, no sidecar, nothing persisted: the folder holds the manifest and the scripts only."""
    files = sorted(p.relative_to(MOD_DIR).as_posix() for p in MOD_DIR.rglob("*") if p.is_file())
    assert "info.json" in files
    others = [f for f in files if f != "info.json"]
    assert others and all(f.startswith("r6/scripts/CompletionTrackerLite/") and f.endswith(".reds") for f in others), others


def test_info_json_is_valid():
    info = json.loads((MOD_DIR / "info.json").read_text(encoding="utf-8"))
    assert isinstance(info.get("name"), str) and info["name"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", info.get("version", "")), info
    assert isinstance(info.get("description"), str) and info["description"]


def test_no_string_interpolation():
    """mod.io's compiler has no s"..." strings: concatenate with + and IntToString."""
    assert not re.search(r'(?<![A-Za-z0-9_])s"', edition_code())


def framework_identifiers():
    """What the Nexus edition's scripts take from Codeware, RedData and RedFileSystem, read from them: the `import`ed
    modules, and the identifiers of the three files that use them."""
    imports = set()
    for f in MAIN_REDS.glob("*.reds"):
        for m in re.finditer(r"^import\s+([A-Za-z0-9_.]+?)(?:\.\*)?\s*$", f.read_text(encoding="utf-8"), re.M):
            imports.add(m.group(1))
    used = set()
    for name in ("Plugin.reds", "SidecarStore.reds"):
        code = strip_comments((MAIN_REDS / name).read_text(encoding="utf-8"))
        for ident in ("Reflection", "ToVariant", "FromVariant", "Variant", "JsonObject", "JsonVariant", "ParseJson",
                      "FileSystem", "FileSystemStorage", "GetStorage"):
            if re.search(r"\b" + ident + r"\b", code):
                used.add(ident)
    return imports, used


def test_the_framework_list_is_what_the_main_mod_uses():
    imports, used = framework_identifiers()
    assert {"RedFileSystem", "RedData.Json"} <= imports
    assert {"Reflection", "ToVariant", "FromVariant", "JsonObject", "FileSystem", "GetStorage"} <= used


def test_no_codeware_reddata_redfilesystem_red4ext_or_cet():
    imports, used = framework_identifiers()
    code = edition_code()
    banned = set(used) | {"Codeware", "RedData", "RedFileSystem", "RED4ext", "RED4EXT", "CET", "TweakXL", "ArchiveXL",
                          "ModSettings", "CompletionTracker_PluginVersion"}
    for imp in imports:
        banned.add(imp.split(".")[0])
    hits = sorted(b for b in banned if re.search(r"\b" + re.escape(b) + r"\b", code))
    assert not hits, hits
    assert not re.search(r"^\s*import\b", code, re.M)
    assert not re.search(r"\bnative\s+(func|class)\b", code)


def test_no_missing_math_functions():
    """IsInRange and RoundMath are missing from the official compiler."""
    code = edition_code()
    for name in ("IsInRange", "RoundMath"):
        assert not re.search(r"\b" + name + r"\b", code), name


def test_no_file_or_settings_access():
    code = edition_code()
    for word in ("storages", ".json", "WriteFile", "ReadFile", "r6\\\\storages", "GetPersistent"):
        assert word not in code, word


def test_annotations_are_the_four_supported_ones_on_script_classes():
    code = edition_code()
    allowed_kinds = {"wrapMethod", "addMethod", "replaceMethod", "addField"}
    kinds = set(re.findall(r"^@(\w+)\(", code, re.M))
    assert kinds and kinds <= allowed_kinds, kinds
    targets = set(re.findall(r"^@\w+\((\w+)\)", code, re.M))
    # classes whose source is in the game's scripts (questLog.script), not native-only
    assert targets <= {"questLogGameController", "QuestListFilterButtonController"}, targets
    assert "questLogGameController" in targets


# ---- the count rules, tied to the Nexus edition ----

def lua_categories():
    m = re.search(r"M\.CATEGORIES\s*=\s*\{([^}]*)\}", COUNT_LUA.read_text(encoding="utf-8"))
    return re.findall(r'"(\w+)"', m.group(1))


def lua_rule_patterns():
    text = COUNT_LUA.read_text(encoding="utf-8")
    body = text[text.index("M.RULES = {"):text.index("-- \"mods\" is last")]
    return re.findall(r'pattern = "([^"]+)"', body)


def test_category_names_match_count_lua():
    cats = lua_categories()
    assert cats[0] == "main" and cats[-1] == "mods" and len(cats) == 8
    code = edition_code()
    m = re.search(r"CategoryNames\(\)\s*->\s*array<String>\s*\{\s*return\s*\[([^\]]*)\]", code)
    assert m, "no CategoryNames() in the edition"
    assert re.findall(r'"(\w+)"', m.group(1)) == cats


def test_every_literal_of_every_rule_is_in_the_scripts():
    """Each rule's pattern is cut at its wildcards; every literal piece must appear as a string in the scripts."""
    code = edition_code()
    patterns = lua_rule_patterns()
    assert len(patterns) == 20
    missing = []
    for p in patterns:
        for piece in re.split(r"\.[*+]", p):
            piece = piece.strip("^$")
            if piece and piece not in code:
                missing.append(piece)
    assert not missing, missing


def reds_vanilla_all():
    """All string literals of every function that returns the vanilla list in chunks."""
    code = edition_code()
    out = []
    for m in re.finditer(r"func\s+VanillaPaths\w*\(\)\s*->\s*array<String>\s*\{(.*?)\n\s*\}", code, re.S):
        out += re.findall(r'"([^"]+)"', m.group(1))
    return out


def lua_vanilla():
    return re.findall(r'\["([^"]+)"\]\s*=\s*true', VANILLA_LUA.read_text(encoding="utf-8"))


def test_the_vanilla_total_list_is_the_nexus_editions():
    lua = lua_vanilla()
    assert len(lua) == 418 and len(set(lua)) == 418
    ours = reds_vanilla_all()
    assert len(ours) == 418, len(ours)
    assert set(ours) == set(lua)


def test_defaults_are_the_nexus_defaults():
    """Fixed settings: vehicle offers and mod quests out of the total, as count.lua's defaults."""
    code = edition_code()
    assert re.search(r"CountVehicleOffers\(\)\s*->\s*Bool\s*\{\s*return false;", code)
    assert re.search(r"CountModQuests\(\)\s*->\s*Bool\s*\{\s*return false;", code)
