"""Static checks of the mod.io edition (modio/, D50 (a)): script-only, vanilla game APIs only, written in the game's own
`.script` syntax, so CDPR's official script compiler (REDmod validate-mod-scripts, which compiles only `.script` files) can
take it. The compiler itself is not run here (it needs the game's tools); these checks keep out what its guides rule out,
keep out the redscript-only forms it refuses, and tie the count rules to the Nexus edition's (count.lua, vanilla_quests.lua)."""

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
    return sorted(SCRIPTS.glob("*.script"))


def edition_code():
    code = "\n".join(strip_comments(f.read_text(encoding="utf-8")) for f in edition_files())
    assert code.strip(), "no scripts under modio/: a check on nothing proves nothing"
    return code


def test_the_edition_has_scripts():
    assert len(edition_files()) >= 3


def test_only_info_json_and_script_files_ship():
    """No settings file, no sidecar, nothing persisted: the folder holds the manifest and the `.script` files only (a
    `.reds` file would be ignored by REDmod's compiler, and a compiled cache must never be committed)."""
    files = sorted(p.relative_to(MOD_DIR).as_posix() for p in MOD_DIR.rglob("*") if p.is_file())
    assert "info.json" in files
    others = [f for f in files if f != "info.json"]
    assert others and all(f.startswith("r6/scripts/CompletionTrackerLite/") and f.endswith(".script") for f in others), others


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
    targets = set(re.findall(r"^@\w+\(\s*(\w+)\s*\)", code, re.M))
    # classes whose source is in the game's scripts (questLog.script, questLogDetailsPanel.script), not native-only
    assert targets <= {"questLogGameController", "QuestListFilterButtonController", "QuestDetailsPanelController"}, targets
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
    m = re.search(r"function\s+CategoryNames\(\)\s*:\s*array<\s*String\s*>\s*\{(.*?)\n\t\}", code, re.S)
    assert m, "no CategoryNames() in the edition"
    assert re.findall(r'PushBack\(\s*"(\w+)"\s*\)', m.group(1)) == cats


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
    """The paths of every function that returns one chunk of the vanilla list: a string of paths between "|" bars (the
    game's script syntax has no array literals)."""
    code = edition_code()
    out = []
    for m in re.finditer(r"function\s+VanillaPaths\w*\(\)\s*:\s*String\s*\{\s*return\s*\"\|([^\"]*)\|\";", code):
        out += m.group(1).split("|")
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
    assert re.search(r"CountVehicleOffers\(\)\s*:\s*Bool\s*\{\s*return false;", code)
    assert re.search(r"CountModQuests\(\)\s*:\s*Bool\s*\{\s*return false;", code)


# ---- the game's own syntax: what REDmod's compiler (REDscript Compiler v1.2.2) refused or does not know ----

# redscript-only forms, each with the reason the official compiler gives or the form it replaces. A regex on code with
# comments removed. `let` is allowed only as the field declaration right after an @addField annotation.
REDSCRIPT_ONLY_FORMS = {
    r"\bfunc\b": "`func` is `function`",
    r"->\s*[A-Za-z]": "a return type is `: Type`, not `-> Type`",
    r"\bcb\s+func\b": "a callback is `event OnName(...)`",
    r"\bref<": "a strong handle is the plain class name",
    r"\bwrappedMethod\b": "the wrapped method is called by its own name",
    r"\bIsDefined\s*\(": "a handle is tested as a Bool: `if( x )`",
    r"\bEquals\s*\(": "`==`",
    r"\bArray(Push|Pop|Size|Clear|Contains|FindFirst|Erase|Resize)\s*\(": "the array's own methods (`.PushBack`, `.Size()`)",
    r"\bn\"": "a CName is `'name'`",
    r"\br\"": "a resource path is `R\"...\"`",
    r"\bas\s+[A-Z]": "a cast is `( ( Type )( x ) )`",
    r"\bnew\s+\w+\s*\(": "`new Type;` takes no argument list",
    r"\bCast<": "a cast is `( ( Type )( x ) )`",
    r"^\s*(public|private|protected)?\s*(static\s+)?(abstract\s+)?(final\s+)?class\s+\w+[ \t]*\{": "the brace opens on its own line",
    r"\bmodule\s+[A-Za-z]": "no module line",
}


def redscript_only_hits(code):
    hits = []
    for pattern, why in REDSCRIPT_ONLY_FORMS.items():
        if re.search(pattern, code, re.M):
            hits.append((pattern, why))
    # `let` outside an @addField declaration
    for m in re.finditer(r"^(.*)\blet\b", code, re.M):
        prev = code[:m.start()].rstrip().splitlines()
        if not (prev and prev[-1].startswith("@addField") and m.group(1).strip() == ""):
            hits.append((r"\blet\b", "a local is `var x : T;` at the top of the function"))
            break
    return hits


@pytest.mark.parametrize("snippet", [
    "public static func Create() -> ref<CTLFigures> {",
    "private func Paint() {",
    "protected cb func OnInitialize() -> Bool {",
    "let x = 1;",
    "if IsDefined(root) { return; }",
    "if Equals(a, b) { return; }",
    "ArrayPush(list, item);",
    "inkText.SetName(n\"title\");",
    "w.SetStyle(r\"base\\\\gameplay\\\\gui\\\\common\\\\main_colors.inkstyle\");",
    "let q = entry as JournalQuest;",
    "let v = Cast<Float>(i);",
    "let m = new inkMargin(1.0, 2.0, 3.0, 4.0);",
    "let r = wrappedMethod();",
    "public abstract class CTLCount {",
    "module CompletionTrackerLite",
])
def test_the_syntax_check_names_every_redscript_only_form(snippet):
    """The check on the edition must have teeth: each form the official compiler refused is flagged when it appears."""
    assert redscript_only_hits(strip_comments(snippet)), snippet


def test_the_edition_uses_the_games_own_syntax():
    assert not redscript_only_hits(edition_code())


def test_the_fields_are_declared_with_let_under_addfield():
    """Published mod.io mods declare an added field as `let name : Type;` under @addField (a `private` there is refused)."""
    code = edition_code()
    fields = re.findall(r"^@addField\(\s*\w+\s*\)\n(.*)$", code, re.M)
    assert fields and all(re.fullmatch(r"let\s+\w+\s*:\s*[^;]+;", f.strip()) for f in fields), fields


def test_wrapped_methods_carry_no_modifier_and_call_the_original_by_name():
    """After @wrapMethod the official compiler takes `function` or `event` with no `private` or `protected`, and has no
    `wrappedMethod`, so the wrapper calls the method by its own name. That it compiles is measured; that the game then runs
    the original there, and does not re-enter the wrapper, is NOT: the load test must show it (docs/research/modio-spike.md)."""
    code = edition_code()
    wraps = re.findall(r"^@wrapMethod\(\s*\w+\s*\)\n(\w+)\s+(\w+)\(([^)]*)\)\s*\n\{\n(.*?)\n\}", code, re.M | re.S)
    assert len(wraps) >= 5, wraps
    for kind, name, params, body in wraps:
        assert kind in ("function", "event"), (kind, name)
        assert re.search(r"^\t" + name + r"\(", body, re.M), "%s does not call the original" % name


def test_names_the_compiler_reserves_are_not_used_as_identifiers():
    """`quest` and `name` are keywords or types in the game's syntax (a variable or parameter of that name is a syntax error)."""
    code = edition_code()
    assert not re.search(r"\b(var|,|\()\s*(quest|name)\s*:", code), "reserved identifier used"
    assert not re.search(r"\bvar\s+(quest|name)\b", code)


def test_every_new_widget_is_given_a_parent_where_it_is_made():
    """The game's syntax refuses a strong handle to a widget in a field, so a field holds it weak: a widget made with `new`
    and only held by a local is freed when its function returns. Each is reparented in the function that makes it."""
    code = edition_code()
    made = list(re.finditer(r"(\w+)\s*=\s*new\s+ink(Canvas|Rectangle|Text)\s*;", code))
    assert len(made) >= 4, "no widgets made: a check on nothing proves nothing"
    for m in made:
        rest = code[m.end():]
        body = rest.split("\n\t}\n", 1)[0]
        assert re.search(r"\b" + m.group(1) + r"\.Reparent\(", body), "%s is never reparented where it is made" % m.group(1)


def test_the_version_is_a_release_and_the_readme_names_the_edition():
    """The first public upload is 1.0.0, and its page links the repository: a reader must find the source from the README."""
    info = json.loads((MOD_DIR / "info.json").read_text(encoding="utf-8"))
    assert int(info["version"].split(".")[0]) >= 1, info["version"]
    assert "modio/CompletionTracker/" in (ROOT / "README.md").read_text(encoding="utf-8")


# ---- callbacks: only events the game's own class has (load test modio-ctl-2, 25 Dec 2026) ----

# questLogGameController's own events, from the game's questLog.script, with the parameters the engine calls them with.
GAME_EVENTS = {"OnInitialize", "OnFilterButtonSpawned", "OnFilterReleased", "OnQuestListPanelEnter", "OnQuestListLeave",
               "OnReleaseInput", "OnQuestListItemSelected", "OnQuestlListItemDelayedHover", "OnBack", "OnAxisInput",
               "OnRequestChangeTrackedObjective"}


def test_no_event_is_added_to_a_game_class():
    """The tab's button was spawned but the event we had added for it never ran: the button kept the layout's "??"."""
    added = re.findall(r"@addMethod\([^)]*\)\s*(?:(?:public|protected|private)\s+)?event\s+(\w+)", edition_code())
    assert added == []


def test_every_callback_name_is_a_wrapped_event_of_the_game():
    code = edition_code()
    wrapped = set(re.findall(r"@wrapMethod\(\s*questLogGameController\s*\)\s*event\s+(\w+)", code))
    assert wrapped and wrapped <= GAME_EVENTS, wrapped - GAME_EVENTS
    names = set(re.findall(r"RegisterToCallback\(\s*'\w+',\s*this,\s*'(\w+)'", code))
    names |= set(re.findall(r"AsyncSpawnFromLocal\([^;]*?this,\s*'(\w+)'", code))
    assert names == {"OnFilterButtonSpawned", "OnQuestListPanelEnter", "OnQuestListLeave"}, names
    assert names <= wrapped, names - wrapped


def test_rows_report_hover_only_and_clicks_come_from_the_global_release():
    """A click registered on a row never arrived (load test modio-ctl-5, 25 Dec 2026). OnReleaseInput, the journal's global
    release handler, does deliver our keys, and the game's own menus read clicks there (timeSkipPopup.script)."""
    code = edition_code()
    targets = re.findall(r"hits\[ i \]\.RegisterToCallback\(\s*'(\w+)',\s*this,\s*'(\w+)'", code)
    assert dict(targets) == {"OnHoverOver": "OnQuestListPanelEnter", "OnHoverOut": "OnQuestListLeave"}
    body = code[code.index("event OnReleaseInput("):]
    body = body[:body.index("\n}\n")]
    assert re.search(r"IsAction\( 'click' \) \|\| e\.IsAction\( 'tap' \)", body)


def test_the_tab_button_has_the_nexus_editions_room_for_its_text():
    """The percentage ran over the tick icon, as it did in the Nexus edition before D62 (a)."""
    nexus = (ROOT / "mod" / "r6" / "scripts" / "CompletionTracker" / "JournalTab.reds").read_text(encoding="utf-8")
    width = re.search(r"widget\.SetWidth\(([\d.]+)\)", nexus).group(1)
    left = re.search(r"counter\.SetMargin\(new inkMargin\(([\d.]+),", nexus).group(1)
    code = edition_code()
    assert re.search(r"SetWidth\( " + re.escape(width) + r" \);", code)
    assert re.search(r"counter\.SetMargin\( inkMargin\( " + re.escape(left) + ",", code)


def test_an_unused_row_shows_no_background():
    assert re.search(r"m_backs\[ i \]\.SetVisible\( used \);", edition_code())
