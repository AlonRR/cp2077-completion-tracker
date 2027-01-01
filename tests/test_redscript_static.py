"""Static checks on the redscript side: no compiler runs here (docs/redscript.md says what a compile and a load test confirm)."""
import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REDS_DIR = ROOT / "mod" / "r6" / "scripts" / "CompletionTracker"
FILES = ["CompletionSystem.reds", "Format.reds", "SidecarStore.reds", "JournalTab.reds", "LoadScreen.reds",
         "Plugin.reds", "DetailsPanel.reds", "CategoryList.reds"]
STORAGE_NAME = "CompletionTracker"


def reds(name):
    return (REDS_DIR / name).read_text(encoding="utf-8")


def all_reds():
    return "\n".join(reds(f) for f in FILES)


def strip_comments(text):
    return re.sub(r"//[^\n]*", "", text)


def bridge_methods():
    """{method: (params as 'name: Type' list, return type)} from the table in docs/bridge.md."""
    out = {}
    text = (ROOT / "docs" / "bridge.md").read_text(encoding="utf-8")
    for m in re.finditer(r"^\| `(\w+)` \| (.+?) \|$", text, re.M):
        name, args = m.group(1), m.group(2)
        ret = "Bool" if "returns `Bool`" in args else "Void"
        args = args.split(";")[0].strip()
        params = [] if args.startswith("none") else [p.strip().strip("`") for p in re.findall(r"`([^`]+)`", args)[0].split(",")]
        out[name] = (params, ret)
    return out


def reds_methods(text):
    out = {}
    for m in re.finditer(r"public func (\w+)\(([^)]*)\)\s*(?:->\s*(\w+))?", text):
        params = [p.strip() for p in m.group(2).split(",") if p.strip()]
        out[m.group(1)] = (params, m.group(3) or "Void")
    return out


def test_bridge_table_is_parsed():
    assert set(bridge_methods()) == {"SetSettings", "SetCurrent", "SetCategory", "Commit", "WriteSaveSidecar", "TakeRefreshRequest"}


def test_every_bridge_method_exists_with_the_documented_types():
    have = reds_methods(strip_comments(reds("CompletionSystem.reds")))
    for name, (params, ret) in bridge_methods().items():
        assert name in have, f"{name} missing from CompletionSystem.reds"
        assert have[name] == (params, ret), f"{name}: {have[name]} != {(params, ret)}"


def test_system_name_matches_bridge_lua():
    lua = (ROOT / "mod" / "completion_tracker" / "bridge.lua").read_text(encoding="utf-8")
    full = re.search(r'SYSTEM_NAME = "([\w.]+)"', lua).group(1)
    module, cls = full.split(".")
    text = reds("CompletionSystem.reds")
    assert re.search(rf"^module {module}\s*$", text, re.M)
    assert re.search(rf"class {cls} extends ScriptableSystem", text)


def test_every_file_is_in_the_module():
    for f in FILES:
        assert re.search(r"^module CompletionTracker\s*$", reds(f), re.M), f


def test_refresh_flag_is_read_and_cleared_and_set_by_request_refresh():
    text = strip_comments(reds("CompletionSystem.reds"))
    take = re.search(r"func TakeRefreshRequest\(\)[^{]*\{(.*?)\n  \}", text, re.S).group(1)
    assert "this.m_refreshRequested = false" in take and "return" in take
    assert "this.m_refreshRequested = true" in re.search(r"func RequestRefresh\(\)[^{]*\{(.*?)\n  \}", text, re.S).group(1)


def test_commit_publishes_pending_figures():
    text = strip_comments(reds("CompletionSystem.reds"))
    commit = re.search(r"func Commit\(\)[^{]*\{(.*?)\n  \}", text, re.S).group(1)
    assert "m_pending" in commit and "m_committed" in commit


def _scanner_keys():
    tree = ast.parse((ROOT / "tracker" / "scan.py").read_text(encoding="utf-8"))
    keys, key_fields = set(), []
    for node in ast.walk(tree):
        if isinstance(node, ast.Dict):
            keys |= {k.value for k in node.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)}
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "KEY_FIELDS":
            key_fields = [e.value for e in node.value.elts]
    return keys, key_fields


def test_sidecar_field_names_match_the_scanner_writer():
    keys, key_fields = _scanner_keys()
    assert key_fields and {"done", "total", "failed", "pct", "ok"} <= keys
    text = reds("SidecarStore.reds")
    literals = set(re.findall(r'"(\w+)"', text)) | set(re.findall(r'\\"(\w+)\\"', text))
    needed = set(key_fields) | {"done", "total", "failed", "pct", "ok", "key", "overall", "categories", "dlc_ep1", "folder",
                                "scanner_version", "catalogue_hash", "warnings"}
    assert needed - set(key_fields) - {"key"} <= keys, needed - keys  # "key" is assigned as base["key"], not a dict literal
    assert needed <= literals, needed - literals
    cats = ["main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods"]
    assert all(f'"{c}"' in reds("Format.reds") for c in cats)  # the one list both writer and reader use


def test_no_path_outside_the_redfilesystem_storage():
    text = all_reds()
    for lit in re.findall(r'"((?:[^"\\]|\\.)*)"', strip_comments(text)):
        if lit.startswith("base\\\\") and lit.endswith((".inkfontfamily", ".inkstyle")):
            continue  # a game resource path (font, theme), not a file this mod opens
        lit = lit.replace('\\"', "")  # escaped quotes belong to JSON text, not to a path
        assert not re.search(r"\w/\w|\|\.\.|^/\w", lit), lit
        assert not re.search(r"^[A-Za-z]:|saves|sav\.dat|AppData|cyber_engine_tweaks|bin", lit, re.I), lit
    assert len(re.findall(r"\bFileSystem\.", text)) == text.count("FileSystem.GetStorage") == 1  # not RedFileSystem.*
    assert f'FileSystem.GetStorage("{STORAGE_NAME}")' in text
    assert "FileSystem.GetSharedStorage" not in text
    for call in re.findall(r"\.(GetFile|GetFiles|WriteText|ReadAsJson|ReadAsText|DeleteFile)\(", text):
        assert call in {"GetFile", "GetFiles", "WriteText", "ReadAsJson", "ReadAsText"}, call  # never deletes


def test_the_hooks_wrap_what_the_research_names():
    jh, ls = strip_comments(reds("JournalTab.reds")), strip_comments(reds("LoadScreen.reds"))
    assert re.search(r"@wrapMethod\(questLogGameController\)\s+protected cb func OnInitialize", jh)
    # signatures as in the 2.5 script sources (questLog.script, loadGameMenu.script, animatedListItem.script)
    assert re.search(r"@wrapMethod\(questLogGameController\)\s+protected cb func OnJournalReady\(entryHash: Uint32, className: CName, "
                     r"notifyOption: JournalNotifyOption, changeType: JournalChangeType\) -> Bool", jh)
    assert "wrappedMethod(entryHash, className, notifyOption, changeType)" in jh
    assert re.search(r"@wrapMethod\(LoadListItem\)\s+protected cb func OnHoverOver\(evt: ref<inkPointerEvent>\) -> Bool", ls)
    assert re.search(r"@wrapMethod\(AnimatedListItemController\)\s+protected cb func OnButtonStateChanged\(controller: "
                     r"wref<inkButtonController>, oldState: inkEButtonState, newState: inkEButtonState\) -> Bool", ls)
    assert "OnSelected" not in ls  # not a LoadListItem method on 2.5 (UNRESOLVED_METHOD, load test 2)
    assert re.search(r"@wrapMethod\(LoadListItem\)\s+public func SetMetadata\(metadata: ref<SaveMetadataInfo>, isVisible: Bool, opt isEp1Enabled: Bool\)", ls)
    assert re.search(r"@wrapMethod\(LoadGameMenuGameController\)\s+protected cb func OnInitialize", ls)
    assert jh.count("wrappedMethod(") >= 2 and ls.count("wrappedMethod(") >= 3


def test_hooks_call_wrapped_method_first_and_honour_the_settings():
    jh, ls = reds("JournalTab.reds"), reds("LoadScreen.reds")
    assert "RequestRefresh()" in jh and "ShowInJournal()" in jh
    assert "ShowOnLoadScreen()" in ls


def test_formatting_is_in_pure_static_functions():
    text = strip_comments(reds("Format.reds"))
    for fn in ["PercentText", "RowValueText", "CountText", "OfText", "BarFraction", "CategoryLabel"]:
        assert re.search(rf"public static func {fn}\(", text), fn
    assert "GameInstance" not in text and "FileSystem" not in text  # pure: no game access
    assert "NN" not in text


def test_no_trailers_or_machine_details():
    text = all_reds()
    # drive letters and profile folders; real names stay out of this file too (the push gate scans tests)
    assert not re.search(r"[A-Za-z]:\\\\|[A-Za-z]:/|/Users/|\\Users\\", text, re.I)


def test_field_initialisers_are_plain_literals():
    # the compiler accepts only a literal there; -1 is an expression (INVALID_CONSTANT, port load test, 5 Dec 2026)
    for f in FILES:
        for m in re.finditer(r"^\s*(?:public |private |protected )?(?:persistent )?let \w+: [^=;]+=\s*([^;]+);", strip_comments(reds(f)), re.M):
            assert re.fullmatch(r"true|false|\d+|\d+\.\d+|\"[^\"]*\"|n\"[^\"]*\"", m.group(1).strip()), (f, m.group(0))


def test_buckets_start_with_nothing_to_show():
    # a bucket is made only by CTBucket.Empty(), which sets pct10 to -1 ("nothing to show")
    text = strip_comments(all_reds())
    assert text.count("new CTBucket()") == 1
    empty = re.search(r"public static func Empty\(\) -> ref<CTBucket> \{(.*?)\n  \}", text, re.S).group(1)
    assert "new CTBucket()" in empty and "pct10 = -1" in empty


def test_dependency_modules_are_imported():
    # RedFileSystem and RedData declare modules; without the imports every type is unresolved (load test 2, 5 Dec 2026)
    text = reds("SidecarStore.reds")
    assert re.search(r"^import RedFileSystem\.\*$", text, re.M) and re.search(r"^import RedData\.Json\.\*$", text, re.M)


def test_json_getters_only_on_json_objects():
    # RedData's key getters are JsonObject methods; JsonVariant has none of them
    text = strip_comments(reds("SidecarStore.reds"))
    for var, typ in re.findall(r"(\w+): ref<(JsonVariant|JsonObject)>", text):
        if typ == "JsonVariant":
            assert not re.search(rf"\b{var}\.(GetKey|HasKey|IsObject)", text), var


def test_no_int64_against_plain_int_literals_or_missing_functions():
    text = strip_comments(all_reds())
    assert "Int64ToString" not in text
    for name in re.findall(r"let (\w+): Int64;", text) + ["played"]:
        assert not re.search(rf"\b{name}\s*(?:[<>]=?|==)\s*-?\d+\b(?!l)", text), name


def test_requests_handler_comes_from_the_save_event():
    # 2.5: GetSystemRequestsHandler is an inkIGameController method, not a GameInstance getter; LatestSaveMetadataInfo
    # has no gameVersion (systemRequestsHandler.script)
    text = strip_comments(all_reds())
    assert "GameInstance.GetSystemRequestsHandler" not in text and "meta.gameVersion" not in text
    assert re.search(r"@wrapMethod\(gameuiInGameMenuGameController\)\s+protected cb func OnSavingComplete\(success: Bool, "
                     r"locks: array<gameSaveLock>\) -> Bool", text)
    assert "SetRequestsHandler(this.GetSystemRequestsHandler())" in text


def wrap_bodies(text):
    """[(header, body)] for each @wrapMethod in text; body is the brace-matched function body."""
    out = []
    for m in re.finditer(r"@wrapMethod\([^)]*\)[^{]*\{", text):
        depth, i = 1, m.end()
        while depth and i < len(text):
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append((m.group(0), text[m.end():i - 1]))
    return out


def unforwarded(text):
    return [h for h, b in wrap_bodies(strip_comments(text)) if "wrappedMethod(" not in b]


def test_unforwarded_detector_bites():
    bad = "@wrapMethod(X)\nprotected cb func A() -> Bool {\n  if true { return true; }\n  return false;\n}\n"
    good = "@wrapMethod(X)\nprotected cb func A() -> Bool {\n  if true { Log(\"a\"); }\n  return wrappedMethod();\n}\n"
    assert len(unforwarded(bad)) == 1 and unforwarded(good) == []


def test_every_wrapper_forwards():
    # redscript 0.5.32 (the game's compiler) has no unforwarded_wrap_method lint, so this test is the check.
    text = all_reds()
    assert len(wrap_bodies(text)) >= 6
    assert unforwarded(text) == []


def func_body(text, name):
    m = re.search(r"func " + name + r"\([^)]*\)[^{]*\{", text)
    assert m, name
    depth, i = 1, m.end()
    while depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1]






# --- D13, D15: the Mods category ---------------------------------------------------------------------------------------

def lua_categories():
    lua = (ROOT / "mod" / "completion_tracker" / "count.lua").read_text(encoding="utf-8")
    body = re.search(r"M\.CATEGORIES = \{([^}]*)\}", lua).group(1)
    return re.findall(r'"(\w+)"', body)


def test_reds_category_names_are_count_luas_categories_in_order():
    body = func_body(strip_comments(reds("Format.reds")), "CategoryNames")
    assert re.findall(r'"(\w+)"', body) == lua_categories()
    assert lua_categories()[-1] == "mods"  # Commit() reads ep1 by position: new categories only go last


def test_no_loop_over_the_categories_has_a_literal_bound():
    # the category count grew from 7 to 8; every loop takes it from the names list, so the next change needs no hunt
    text = strip_comments(all_reds())
    assert not re.search(r"while i < \d+", text)
    assert text.count("ArraySize(names)") >= 5  # Create, the panel's ShowFigures, the category list's Show, Parse, ToJson


def test_mods_has_a_label():
    body = func_body(strip_comments(reds("Format.reds")), "CategoryLabel")
    assert '"mods"' in body and '"Mods"' in body






def test_an_old_sidecar_without_mods_still_reads():
    body = func_body(strip_comments(reds("SidecarStore.reds")), "Parse")
    assert "cats.HasKey(names[i])" in body


def test_the_sidecar_writer_covers_every_category():
    body = func_body(strip_comments(reds("SidecarStore.reds")), "ToJson")
    assert "ArraySize(names)" in body






# ---- the RED4ext plugin (D9 (b)): optional, reached through Codeware's Reflection ------------------------------------

def plugin_natives():
    """{name: [param types]} as native/plugin/Main.cpp registers them."""
    cpp = (ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r'Register\(rtti, "(\w+)", &\w+,\s*"(\w+)", \{(.*?)\}\);', cpp, re.S):
        out[m.group(1)] = (re.findall(r'\{"(\w+)", "\w+"\}', m.group(3)), m.group(2))
    return out


def test_plugin_registers_three_natives():
    assert set(plugin_natives()) == {"CompletionTracker_PluginVersion", "CompletionTracker_RequestScan",
                                     "CompletionTracker_TakeResult", "CompletionTracker_DiagNote",
                                     "CompletionTracker_CountSwitches"}
    assert plugin_natives()["CompletionTracker_RequestScan"] == (["String", "String", "Int64", "Bool"], "Int32")
    assert plugin_natives()["CompletionTracker_TakeResult"] == (["Int32"], "String")


def test_the_mod_never_declares_a_native_so_it_loads_without_the_dll():
    assert not re.search(r"\bnative func\b", strip_comments(all_reds()))


def test_every_plugin_native_is_called_by_its_exact_name_through_reflection():
    text = strip_comments(reds("Plugin.reds"))
    for name in plugin_natives():
        assert f'Reflection.GetGlobalFunction(n"{name}")' in text, name
    assert "IsDefined(" in text  # a missing function (no DLL) is checked before use


def test_request_scan_arguments_match_the_native_types():
    body = func_body(strip_comments(reds("Plugin.reds")), "Request")
    pushed = re.findall(r"ArrayPush\(args, ToVariant\(([^;]*)\)\);", body)
    assert len(pushed) == 4
    assert "internalName" in pushed[0] and "playthroughID" in pushed[1]
    assert pushed[2].startswith("Cast<Int64>(") and "playTime" in pushed[2]
    assert pushed[3] == "IsEP1()"  # the running game's DLC, as the live journal counts it (load test 7, 6 Dec 2026)


def test_plugin_scan_takes_phantom_liberty_from_the_request():
    text = re.sub(r"//[^\n]*", "", (ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8"))
    assert re.search(r"\.gameHasPhantomLiberty\s*=\s*\w+\.gameHasPhantomLiberty\s*;", text)
    assert re.search(r"GetParameter\(aFrame,\s*&gameHasPhantomLiberty\)", text)


def test_every_reflection_call_checks_its_status():
    text = strip_comments(reds("Plugin.reds"))
    calls = re.findall(r"\.Call\(([^)]*)\)", text)
    assert calls and all("," in c for c in calls), calls  # the status out-param is always passed
    assert text.count("if !ok") >= len(calls)


def test_sidecar_first_plugin_only_on_a_miss():
    body = func_body(strip_comments(reds("SidecarStore.reds")), "ShowFor")
    assert body.index("this.Lookup(") < body.index("this.m_wantKey = key")  # a hit never queues a read
    assert "ShowOnLoadScreen" in body or "m_showOnLoadScreen" in body


def test_one_request_per_row_and_stale_results_dropped():
    store = strip_comments(reds("SidecarStore.reds"))
    show = func_body(store, "ShowFor")
    assert "m_pendingKey" in show and "m_tried" in show
    poll, finish = func_body(store, "Poll"), func_body(store, "FinishScan")
    assert "FinishScan(" in poll
    assert "Equals(this.m_shownKey, key)" in finish  # a result is shown only while its row is still the selected one


def test_reload_forgets_scans_and_tries():
    body = func_body(strip_comments(reds("SidecarStore.reds")), "Reload")
    assert "ArrayClear(this.m_tried)" in body and "this.m_ticket = 0" in body


def test_polling_rides_an_animation_and_has_a_cap():
    ls = strip_comments(reds("LoadScreen.reds"))
    assert "inkanimEventType.OnFinish" in ls
    assert re.search(r"@addMethod\(LoadGameMenuGameController\)\s+protected cb func OnCTPoll\(proxy: ref<inkAnimProxy>\) -> Bool", ls)
    poll = func_body(strip_comments(reds("SidecarStore.reds")), "Poll")
    assert re.search(r"m_polls\s*>\s*\d+", poll)


def test_one_poll_chain_at_a_time():
    # each new miss while a scan runs must not start another fade chain: chains would share m_polls and hit the cap early
    store = strip_comments(reds("SidecarStore.reds"))
    show = func_body(store, "ShowFor")
    assert re.search(r"if !this\.m_polling \{\s*this\.m_polling = IsDefined\(this\.m_menu\) && this\.m_menu\.CTStartPoll\(\);", show)
    assert show.count("CTStartPoll(") == 1
    tick = func_body(store, "PollTick")
    assert "this.m_polling = false" in tick
    assert "this.m_polling = false" in func_body(store, "Reload")
    ls = strip_comments(reds("LoadScreen.reds"))
    assert re.search(r"public func CTStartPoll\(\) -> Bool", ls)
    assert "store.PollTick()" in ls and "store.Poll()" not in ls


def test_a_failed_scan_says_why():
    store = strip_comments(reds("SidecarStore.reds"))
    assert re.search(r"public let error: String;", store)
    assert 's.error = obj.GetKeyString("error");' in func_body(store, "Parse")
    assert "error" in func_body(store, "FinishScan")


def test_shown_key_is_set_after_lookup_which_may_reload():
    show = func_body(strip_comments(reds("SidecarStore.reds")), "ShowFor")
    assert show.index("this.Lookup(") < show.index("this.m_shownKey = key")


# ---- D35, D36 (12 Dec 2026): the load screen looks native ------------------------------------------------------------------

UI_FILES = ["LoadScreen.reds", "DetailsPanel.reds", "CategoryList.reds", "JournalTab.reds"]
THEME_COLOURS = {"Red", "Blue", "MildBlue", "FaintBlue", "Fullscreen_PrimaryBackgroundDarkest"}  # names in the game's own scripts (loadGameMenu.script, Codeware)


def ui_text():
    return strip_comments("\n".join(reds(f) for f in UI_FILES))


def test_ui_colours_are_the_games_theme_not_a_fixed_colour():
    text = ui_text()
    assert "HDRColor(" not in text and "SetTintColor(new" not in text
    assert 'SetStyle(r"base\\\\gameplay\\\\gui\\\\common\\\\main_colors.inkstyle")' in text
    used = set(re.findall(r'n"MainColors\.(\w+)"', text))
    assert used and used <= THEME_COLOURS, used
    assert 'BindProperty(n"tintColor", colour)' in text


def test_a_save_without_figures_shows_nothing_not_a_dash():
    fmt = strip_comments(reds("Format.reds"))
    assert "—" not in strip_comments(reds("LoadScreen.reds")) and "—" not in fmt
    assert "ChipText" not in all_reds() and "m_ctChip" not in all_reds()
    body = func_body(fmt, "RowValueText")
    assert 'return ""' in body


def test_load_row_text_is_written_into_the_place_name_widget_itself():
    # Load test 2: a widget added beside the place name drew over it (its parent is no flow). The place text is the game's own
    # widget (loadGameMenu.script 1018 sets it from metadata.locationName, a display string), so ours is appended to it.
    ls = strip_comments(reds("LoadScreen.reds"))
    assert "CTBuildRow" not in ls and "m_ctRow" not in ls and "Reparent(" in ls  # the panel still reparents
    upd = func_body(ls, "CTUpdateRow")
    assert "inkWidgetRef.Get(this.m_type)" in upd and "place.SetText(line)" in upd
    # load test 4: locationName is a localization key ("LocKey#10959"), shown localized by the text widget; a key with
    # text appended is shown raw. The place text is read back from the widget (already localized) and our suffix added to it.
    assert "locationName" not in upd and "place.GetText()" in upd and "m_ctBase" in upd
    assert not re.search(r"SetText\([^)]*locationName", strip_comments(reds("LoadScreen.reds")))
    assert "RowValueText(" in upd and "PlaceWithCompletion(" in upd and "IsVisible(this.m_type)" in upd
    assert "this.CTUpdateRow()" in func_body(ls, "SetMetadata")
    fmt = strip_comments(reds("Format.reds"))
    body = func_body(fmt, "PlaceWithCompletion")
    assert 'Completion ' in body and "return place" in body  # no figures: the place name alone


def test_a_row_follows_figures_that_arrive_after_it_was_filled():
    # Load test 1: rows whose figures only the plugin's scan (or a later hover) produced never showed their text, because
    # SetMetadata ran once, before. The store hands each row back to be updated.
    ls = strip_comments(reds("LoadScreen.reds"))
    store = strip_comments(reds("SidecarStore.reds"))
    assert "store.ShowFor(this.m_metadata, this)" in ls and "store.ShowFor(item.CTMetadata(), item)" in ls
    assert "row.CTUpdateRow()" in func_body(store, "ShowFor")
    fin = func_body(store, "FinishScan")
    assert "m_pendingRow" in fin and "row.CTUpdateRow()" in fin
    assert "this.m_wantRow = row" in func_body(store, "ShowFor")
    assert "this.m_pendingRow = row" in func_body(store, "Poll")


def test_details_panel_is_a_framed_native_panel_clear_of_the_scroll_rule():
    dp = strip_comments(reds("DetailsPanel.reds"))
    ls = strip_comments(reds("LoadScreen.reds"))
    width = float(re.search(r"CTDetailsView\.Create\(([\d.]+),", ls).group(1))
    margin = float(re.search(r"SetMargin\(new inkMargin\(0\.0, 0\.0, ([\d.]+), 0\.0\)\)", func_body(ls, "OnInitialize")).group(1))
    # the screen is 3840 ink units wide; the list's red rule sits at about 1645 of 1920 px = 3290 units
    assert 3840 - margin - width > 3290 + 30, (width, margin)
    assert 'n"MainColors.Blue"' in dp and 'n"MainColors.FaintBlue"' in dp and 'n"MainColors.Red"' in dp
    assert '"COMPLETION"' in dp and "UpperCase" in dp
    for fn in ["ShowFigures", "ShowCategory", "ShowMessage"]:
        assert re.search(rf"public func {fn}\(", dp), fn


def test_panel_keeps_old_text_information():
    fmt = strip_comments(reds("Format.reds"))
    assert '" failed)"' in func_body(fmt, "OfText") and '" of "' in func_body(fmt, "OfText")
    dp = strip_comments(reds("DetailsPanel.reds"))
    assert "CountText(" in dp and "PercentText(" in dp and "BarFraction(" in dp and "failed" in dp
    body = func_body(dp, "ShowFigures")
    assert "ArraySize(names)" in body and "b.total > 0" in body  # every category with quests, Mods included


def test_reading_cue_fades_the_new_panel_root():
    ls = strip_comments(reds("LoadScreen.reds"))
    assert "this.m_ctPanel.Root()" in func_body(ls, "CTStartPoll")
    assert "m_ctPanel: ref<CTDetailsView>" in ls
    store = strip_comments(reds("SidecarStore.reds"))
    assert "ShowMessage(" in func_body(store, "ShowFor") and "ShowFigures(" in func_body(store, "ShowFor")
    assert "SetText(" not in func_body(store, "ShowFor")


# ---- D34, D37 (12 Dec 2026): the journal's completion tab ---------------------------------------------------------------

def jt():
    return strip_comments(reds("JournalTab.reds"))


def test_journal_has_no_top_line_any_more():
    text = all_reds()
    assert "ctHeader" not in text and "m_ctHeader" not in text and "JournalLine" not in text
    assert "AttachHeader" not in text and "UpdateHeader" not in text
    assert "SetAnchor(inkEAnchor.TopLeft);\n    header" not in text


def test_the_tab_is_the_games_own_filter_button_in_the_filter_row():
    # the game's own item, spawned into m_filtersList like the four filters, after them (spawn order is layout order)
    body = func_body(jt(), "OnInitialize")
    assert "AsyncSpawnFromLocal(inkWidgetRef.Get(this.m_filtersList), n\"filterButton\", this, n\"OnCTTabSpawned\")" in body
    spawned = func_body(jt(), "OnCTTabSpawned")
    assert "ArrayPush(this.m_filters, ctrl)" in spawned  # D34 (amended): the A/D cycle reaches it
    assert 'RegisterToCallback(n"OnRelease", this, n"OnFilterReleased")' in spawned  # click selects it like the others
    assert "SetHAlign(inkEHorizontalAlign.Left)" in spawned and "SetVAlign(inkEVerticalAlign.Top)" in spawned
    assert "SetInteractive(false)" not in spawned  # it is a tab now, not inert


def test_the_tab_shows_whether_or_not_the_lua_side_has_counted_yet():
    # Load test 2: the filter row had no completion tab at all (A/D cycled the game's four, which skips an invisible filter).
    # The tab was hidden until the Lua side committed figures; a tab that depends on a count arriving in time is no tab the
    # user can rely on. It shows whenever the setting is on; the figures (or the "no figures yet" pane) fill in later.
    body = func_body(jt(), "CTRefresh")
    vis = re.search(r"let show = ([^;]*);", body)
    assert vis and "ShowInJournal()" in vis.group(1) and "HasCommitted" not in vis.group(1)
    assert body.index("SetVisible(show)") < body.index("HasCommitted")  # visibility is settled before the figures matter


def test_the_tab_counter_text_goes_through_the_controllers_own_counter_widget():
    text = jt()
    assert re.search(r"@addMethod\(QuestListFilterButtonController\)\s+public func CTSetText\(text: String\)", text)
    assert "inkTextRef.SetText(this.m_counter, text)" in text
    spawned = func_body(text, "OnCTTabSpawned")
    assert spawned.index("SetCounter(1)") < spawned.index("m_filterType")  # SetCounter reads the type for its colour state


def test_what_the_list_shows_under_our_tab_is_decided_in_one_place():
    text = jt()
    assert text.count("CTTabListFilter()") == 2  # its definition and its one use
    assert "return QuestListItemType.All;" in func_body(text, "CTTabListFilter")
    assert "this.m_filterType = " not in text and "ctrl.m_filterType = this.CTTabListFilter()" in text


def test_tab_selection_is_noticed_after_the_games_own_filter_code():
    text = jt()
    for header in [r"protected cb func OnFilterReleased\(evt: ref<inkPointerEvent>\) -> Bool",
                   r"private func NavigateCustomFilters\(option: ECustomFilterDPadNavigationOption\)"]:
        assert re.search(rf"@wrapMethod\(questLogGameController\)\s+{header}", text), header
    assert "this.CTSync()" in func_body(text, "OnFilterReleased") and "this.CTSync()" in func_body(text, "NavigateCustomFilters")
    assert "this.m_activeFilter == this.m_ctTabCtrl" in func_body(text, "CTSync")
    # a quest being selected must not bring the game's own pane back over ours
    for ev in ["OnQuestListItemSelected", "OnQuestlListItemDelayedHover"]:
        assert "this.CTKeepPane()" in func_body(text, ev), ev


def test_our_category_rows_replace_the_quest_list_and_pane_only_while_the_tab_is_on():
    body = func_body(jt(), "CTShow")
    # Load test 1, fault 5: hiding the virtual list with SetVisible(false) left it empty for good (its items are not
    # spawned again), so the list is only made transparent and put back; the pane's SetVisible round trip worked.
    assert "SetVisible(this.m_virtualList" not in jt()
    assert "SetOpacity(0.0)" in body and "SetOpacity(1.0)" in body
    assert "inkWidgetRef.SetVisible(this.m_detailsPanel, false)" in body
    assert "inkWidgetRef.SetVisible(this.m_detailsPanel, this.m_ctPaneWas)" in body
    assert "else if this.m_ctShown" in body and "SetVisible(on)" in body


def test_leaving_the_tab_puts_back_the_hint_and_the_focus():
    # Load test 1 (C): the "Untrack" hint stayed while the tab was on, and the focus frame stayed drawn on our tab
    body = func_body(jt(), "CTShow")
    assert "this.m_buttonHintsController.RemoveButtonHint(n\"track\")" in body
    assert "this.UpdateTrackingInputHint()" in body
    assert "this.SetCursorOverWidget(" in body


def test_our_widgets_hang_on_the_screen_root_at_fixed_places():
    # Load test 1 (B): rows parented beside the game's list never showed, and a pane that copied the game's placement sat
    # small at the top right. Both now sit on the controller's root, at the places measured on a 1280x720 shot (x 3).
    body = func_body(jt(), "CTBuild")
    assert body.count("Reparent(root)") == 2 and "this.GetRootCompoundWidget()" in body
    assert "CopyPlacement" not in all_reds() and "GetDesiredSize" not in jt()  # (the load dump reads it into a local)
    assert "CTDetailsView.Create(1605.0, 42, 96)" in body
    assert "new inkMargin(351.0, 420.0, 0.0, 0.0)" in body and "new inkMargin(1965.0, 300.0, 0.0, 0.0)" in body


def test_up_down_move_a_highlight_over_our_rows():
    # D39: the game's own lists take 'navigate_up' / 'navigate_down' (names in its script bundle); 'up_button' and
    # 'down_button' are the other names it has
    body = func_body(jt(), "OnReleaseInput")
    for name in ["navigate_up", "navigate_down", "up_button", "down_button"]:
        assert f'e.IsAction(n"{name}")' in body, name
    assert "this.m_ctList.Move(" in body and "e.Consume()" in body
    assert body.index("this.m_ctOn") < body.index("wrappedMethod(e)")
    lst = strip_comments(reds("CategoryList.reds"))
    assert re.search(r"public func Move\(delta: Int32\)", lst) and "UsedRows()" in func_body(lst, "Move")


def test_panel_columns_follow_the_row_text_size_and_labels_shrink_to_fit():
    # Load test 1 (D): "Cyberpsychos" and "Phantom Liberty" ran into the count column
    dp = strip_comments(reds("DetailsPanel.reds"))
    assert re.search(r"public static func Create\(width: Float, rowSize: Int32, bigSize: Int32\)", dp)
    row = func_body(dp, "SetRow")
    assert "labelW = inner - pctW - countW" in row and "this.m_row * 3.6" in row and "this.m_row * 3.0" in row
    init = func_body(dp, "Init")
    assert "label.SetOverflowPolicy(textOverflowPolicy.AdjustToSize)" in init
    ls = strip_comments(reds("LoadScreen.reds"))
    assert "CTDetailsView.Create(490.0, 34, 64)" in ls  # the widest the rule allows; the place name is 42 (D16)
    assert re.search(r"CTStyle\.Label\(root, n\"label\", rowSize", dp)


def test_the_track_key_does_nothing_under_the_tab():
    # questLog.script 358-366: 'track' toggles the tracking of the selected quest unless the event is handled; under our
    # tab that quest is not on screen
    text = jt()
    body = func_body(text, "OnReleaseInput")
    assert re.search(r"@wrapMethod\(questLogGameController\)\s+protected cb func OnReleaseInput\(e: ref<inkPointerEvent>\) -> Bool", text)
    assert body.index("e.Handle()") < body.index("wrappedMethod(e)")
    assert "this.m_ctOn" in body and 'e.IsAction(n"track")' in body


def test_the_mod_never_changes_which_quest_is_tracked():
    # Load test 2 saw a different quest tracked with no track key sent. questLog.script changes tracking only through
    # RequestChangeTrackedObjective / TrackEntry; the mod may only touch the key hint and swallow the key under its tab.
    # A112 (29 Dec 2026): the handler that refuses such a request under our tab may name it, once; nothing else may.
    text = strip_comments(all_reds())
    text = text.replace("func OnRequestChangeTrackedObjective(e: ref<RequestChangeTrackedObjective>)", "", 1)
    for name in ("RequestChangeTrackedObjective", "TrackEntry", "TrackQuest", "UntrackEntry", "SetTrackedEntry", "m_trackedQuest"):
        assert name not in text, name
    names = {n for n in re.findall(r"n\"(\w*[Tt]rack\w*)\"", text) if not n.startswith("CompletionTracker_")}  # the plugin's own functions
    assert names == {"track"}, names


def test_category_rows_respond_to_mouse_and_say_what_keyboard_does_not_reach():
    text = jt()
    build = func_body(text, "CTBuild")
    for ev in ["OnHoverOver", "OnHoverOut"]:
        assert f'RegisterToCallback(n"{ev}"' in build, ev
    assert "ArrayFindFirst(" in func_body(strip_comments(reds("CategoryList.reds")), "RowOf")
    # clicks: tests/test_journal_row_click.py (a callback on the row itself never got them, 25 Dec 2026)


def test_journal_figures_come_from_the_committed_figures_and_settings():
    body = func_body(jt(), "CTRefresh")
    assert "ShowInJournal()" in body and "HasCommitted()" in body and "Committed()" in body and "PercentText(" in body
    sysx = strip_comments(reds("CompletionSystem.reds"))
    assert "this.m_journal.CTRefresh()" in func_body(sysx, "UpdateJournal")
    assert "CTRefresh" not in strip_comments(reds("Format.reds"))


def test_category_rows_list_every_category_with_quests_in_the_panels_order():
    body = func_body(strip_comments(reds("CategoryList.reds")), "Show")
    assert "ArraySize(names)" in body and "b.total > 0" in body and "CountText(" in body and "CategoryLabel(" in body


def test_no_field_read_on_a_call_result():
    # scc refuses a field read on a temporary ("this use of a temporary value is not allowed"), e.g.
    # `w.GetDesiredSize().X`; the sandbox compile found it in JournalTab.reds (12 Dec 2026). Extract a variable.
    pattern = re.compile(r"\)\.[A-Za-z_]\w*\b(?!\s*\()")
    found = []
    for path in sorted(REDS_DIR.glob("*.reds")):
        for n, line in enumerate(strip_comments(path.read_text(encoding="utf-8")).splitlines(), 1):
            if pattern.search(line):
                found.append(f"{path.name}:{n}: {line.strip()}")
    assert not found, "\n".join(found)


# ---- D43 / D44 diagnostics: one ring on the SidecarStore service, switched on and drained by diag.lua ----

def test_the_diagnostic_ring_lives_on_the_store_and_is_bounded():
    store = strip_comments(reds("SidecarStore.reds"))
    assert re.search(r"public func SetDiagEnabled\(on: Bool\)", store)
    assert re.search(r"public func TakeDiag\(\) -> String", store)
    body = func_body(store, "Diag")
    assert "ArrayPush(this.m_diag" in body and "ArrayErase(this.m_diag, 0)" in body  # bounded: it may never be drained
    assert "FTLog" not in all_reds()  # load test 4: the mirror reached no log; ct_diag.log is the one place
    take = func_body(store, "TakeDiag")
    assert "ArrayClear(this.m_diag)" in take


def test_the_redscript_side_logs_its_end_of_the_count():
    cs = strip_comments(reds("CompletionSystem.reds"))
    for fn in ("RequestRefresh", "TakeRefreshRequest", "SetCurrent", "Commit", "AttachJournal"):
        assert "this.Say(" in func_body(cs, fn), fn
    assert "SidecarStore.Get()" in func_body(cs, "Say")
    jt_text = jt()
    assert "CTSay(" in func_body(jt_text, "OnInitialize") and "CTSay(" in func_body(jt_text, "CTRefresh")
    assert "CTSay(" in func_body(jt_text, "OnCTTabSpawned")


def test_the_load_row_logs_what_it_wrote_and_what_the_game_left_there():
    ls = strip_comments(reds("LoadScreen.reds"))
    body = func_body(ls, "CTUpdateRow")
    assert "store.Diag(" in body
    assert "m_ctWrote" in body and "m_ctBase" in body  # what we wrote last, and the game's text it was built on: compared with what m_type reads now
    assert ".GetText()" in body                    # the readback
    assert "CTDumpOnce(this)" in body              # the ink layout around m_type, once
    dump = func_body(ls, "CTDumpStructure")
    assert "GetParentWidget()" in dump and "GetNumChildren()" in dump and "GetWidgetByIndex(" in dump


def test_tab_button_layout_is_dumped_once_when_the_tab_is_shown():
    # D62 (a), 15 Dec 2026: the tick icon covers the tab's percentage; the fix needs the button's measured layout first.
    text = strip_comments(reds("JournalTab.reds"))
    assert re.search(r"@addMethod\(QuestListFilterButtonController\)\s*public func CTCounterWidget\(\)", text)
    show = text[text.index("private func CTShow("):]
    show = show[:show.index("\n}\n")]
    assert 'DumpTree("tabdump", this.m_ctTabCtrl.CTCounterWidget())' in show
    assert re.search(r"public func DumpTree\(tag: String, widget: ref<inkWidget>\)", strip_comments(reds("SidecarStore.reds")))
    assert re.search(r"m_ctTabDumped", text), "dumped once per journal, not on every show"


def test_the_tab_percentage_starts_right_of_the_icon_in_a_wider_button():
    # D62 (a), load test 22a (15 Dec 2026): the button is a 177-wide canvas; the icon is centred at 40 (64 wide, so it ends
    # at 72); the game centres its counter at 112, so "23.9%" (110 wide) began at 57, over the icon. Ours starts the text at
    # 84 and is 50 wider, so "100.0%" (about 132) ends near 216, inside 227.
    text = strip_comments(reds("JournalTab.reds"))
    spawned = text[text.index("protected cb func OnCTTabSpawned("):]
    spawned = spawned[:spawned.index("\n}\n")]
    assert "widget.SetWidth(227.0);" in spawned
    assert "ctrl.CTPlaceCounter();" in spawned
    place = text[text.index("public func CTPlaceCounter()"):]
    place = place[:place.index("\n}\n")]
    assert "SetAnchor(inkEAnchor.CenterLeft)" in place
    assert "SetAnchorPoint(new Vector2(0.0, 0.5))" in place
    assert "SetMargin(new inkMargin(84.0, 0.0, 0.0, 0.0))" in place


def test_the_panel_message_wraps_inside_the_panel():
    # Load test 25 (15 Dec 2026): at 2560x1440 "No completion figures for this save" ran past the Load Game panel's right
    # edge; the message wraps at the panel's inner width over the two lines its box has room for.
    dp = strip_comments(reds("DetailsPanel.reds"))
    show = func_body(dp, "ShowMessage")
    assert "this.m_message.SetWrapping(true, this.m_width - 2.0 * pad)" in show
    assert show.index("SetWrapping") < show.index("this.m_message.SetText(text)")
    assert "m_message.SetOverflowPolicy" not in func_body(dp, "Init")


# --- the load-screen debounce (loadgame-debounce): no read at list open, none until the highlight rests ----------------------

def test_show_for_never_requests_a_read_itself():
    store = strip_comments(reds("SidecarStore.reds"))
    assert "CTPlugin.Request(" not in func_body(store, "ShowFor")
    assert "CTPlugin.Request(" in func_body(store, "Poll")  # only the settled highlight reaches the plugin
    assert len(re.findall(r"CTPlugin\.Request\(", store)) == 1


def test_a_read_waits_until_the_highlight_has_rested_about_300_ms():
    store = strip_comments(reds("SidecarStore.reds"))
    ls = strip_comments(reds("LoadScreen.reds"))
    ticks = int(re.search(r"m_settle\s*<\s*(\d+)", func_body(store, "Poll")).group(1))
    tick = float(re.search(r"SetDuration\(([\d.]+)\)", func_body(ls, "CTStartPoll")).group(1))
    # a move lands between two ticks: the read starts after (ticks - 1) to ticks tick lengths
    assert (ticks - 1) * tick >= 0.3 - 1e-9 and ticks * tick <= 0.45, (ticks, tick)


def test_moving_on_forgets_the_in_flight_read_and_restarts_the_wait():
    show = func_body(strip_comments(reds("SidecarStore.reds")), "ShowFor")
    assert re.search(r"if this\.m_ticket != 0 \{[^}]*this\.m_ticket = 0;", show)
    assert "m_settle = 0" in show and "m_wantKey" in show
    # the second event of one move (hover and button state) must not restart the wait
    assert re.search(r"Equals\(this\.m_wantKey, key\)", show)


def test_reload_forgets_the_wanted_read():
    body = func_body(strip_comments(reds("SidecarStore.reds")), "Reload")
    assert 'this.m_wantKey = ""' in body and "this.m_wantMeta = null" in body


def test_the_row_fill_and_menu_open_never_start_a_read():
    ls = strip_comments(reds("LoadScreen.reds"))
    assert "CTPlugin" not in ls and "Request(" not in ls
    assert "ShowFor(" in func_body(strip_comments(reds("SidecarStore.reds")), "SetPanel")  # with null: nothing to read


def test_the_plugin_worker_runs_at_background_priority():
    # the disk and CPU of a save read must yield to the game's own menu loading (load test 1.2.1: a 73 s spinner)
    main = strip_comments((ROOT / "native" / "plugin" / "Main.cpp").read_text(encoding="utf-8"))
    start = main.index("void WorkerLoop()")
    assert "THREAD_MODE_BACKGROUND_BEGIN" in main[start:start + 400]


# ---- a poll chain of a closed menu must end, not run beside the new menu's chain (docs/research/loadgame-slow-list.md) ----

def test_a_stale_menus_poll_chain_ends_and_leaves_the_store_alone():
    # Reload (every menu open) clears m_polling, so a new chain may start while an old menu's chain still has a fade in
    # flight; the old chain then ticked the shared store too, and its end cleared m_polling under the live chain. The chain
    # carries its menu: only the store's current menu may tick or restart it.
    ls = strip_comments(reds("LoadScreen.reds"))
    store = strip_comments(reds("SidecarStore.reds"))
    poll = func_body(ls, "OnCTPoll")
    assert "IsCurrentMenu(this)" in poll
    assert poll.index("IsCurrentMenu(this)") < poll.index("PollTick(")
    assert re.search(r"public func IsCurrentMenu\(menu: ref<LoadGameMenuGameController>\) -> Bool", store)


# ---- load-test diagnostics for the slow Load Game open: off unless diag.lua switches the store's m_diagOn on ----

def test_the_load_screen_diagnostics_build_nothing_unless_switched_on():
    store = strip_comments(reds("SidecarStore.reds"))
    tick = func_body(store, "DiagTick")
    assert tick.lstrip().startswith("if !this.m_diagOn")
    assert tick.index("m_diagOn") < tick.index("this.Diag(") < tick.index('DiagNote("tick"')
    screen = func_body(store, "DiagScreen")
    assert screen.index("if this.m_diagOn") < screen.index("CTPlugin.DiagNote(")
    assert "m_diagOn: Bool = true" not in store and "m_diagOn: Bool = true" not in all_reds()
    # only the counters run unconditionally: integer adds
    assert "Diag(" not in func_body(store, "DiagChain") and "Diag(" not in func_body(store, "DiagRow")


def test_the_screen_open_close_and_chain_counts_are_wired():
    ls = strip_comments(reds("LoadScreen.reds"))
    assert "DiagScreen(true)" in func_body(ls, "OnInitialize")
    assert "DiagScreen(false)" in func_body(ls, "OnUninitialize")
    assert "DiagChain(1)" in func_body(ls, "CTStartPoll")
    poll = func_body(ls, "OnCTPoll")
    assert poll.index("DiagChain(-1)") < poll.index("IsCurrentMenu(")  # a stale chain's end is counted too
    assert "DiagRow()" in func_body(ls, "CTUpdateRow")


# --- load test 30 of 1.2.1 rc3: the panel on rows that are not saves ----------------------------------------------------

def test_a_highlighted_row_that_is_not_a_save_clears_the_panel():
    # a lifepath group header (LoadListGroup) is an AnimatedListItemController but not a LoadListItem: its highlight must
    # empty the panel, as at open (ShowFor(null, null)), not leave the previous save's figures
    ls = strip_comments(reds("LoadScreen.reds"))
    body = func_body(ls, "OnButtonStateChanged")
    assert "this as LoadListItem" in body
    assert re.search(r"Equals\(newState, inkEButtonState\.Hover\)[^}]*\}\s*else\s*\{[^}]*ShowFor\(null, null\)", body, re.S) or \
        re.search(r"!IsDefined\(item\)[^}]*ShowFor\(null, null\)", body, re.S), body


def test_the_cross_progression_button_clears_the_panel_when_hovered():
    ls = strip_comments(reds("LoadScreen.reds"))
    init = func_body(ls, "OnInitialize")
    assert "m_gogButtonWidgetRef" in init and 'n"OnHoverOver"' in init
    assert "ShowFor(null, null)" in func_body(ls, "OnCTGogHover")


# --- load test 30 of 1.2.1 rc3: plugin reads survive a reopen of the Load Game list --------------------------------------

def test_reload_keeps_the_plugin_reads_and_only_the_sidecars_are_read_again():
    store = strip_comments(reds("SidecarStore.reds"))
    body = func_body(store, "Reload")
    assert "ArrayClear(this.m_entries)" not in body  # the plugin's results are not thrown away at each open
    assert "this.KeepOnlyScans(true)" in body
    keep = func_body(store, "KeepOnlyScans")
    assert "scanKey" in keep and "this.m_entries = kept" in keep  # only the sidecar entries are dropped
    assert "ArrayClear(this.m_tried)" in body


def test_a_plugin_read_is_matched_on_its_row_key_and_write_time_so_a_changed_save_reads_again():
    store = strip_comments(reds("SidecarStore.reds"))
    poll = func_body(store, "Poll")
    assert "entry.scanKey = this.m_pendingKey" in poll and "entry.scanStamp = Cast<Int64>(this.m_pendingMeta.timestamp)" in poll
    look = func_body(store, "Lookup")
    assert "ScanMatches(e, metadata)" in look
    assert "e.scanStamp == Cast<Int64>(metadata.timestamp)" in func_body(store, "ScanMatches")


def test_the_kept_reads_are_dropped_when_a_count_switch_changed():
    store = strip_comments(reds("SidecarStore.reds"))
    body = func_body(store, "SetScanSwitches")
    assert "m_scanSwitches" in body and "this.KeepOnlyScans(false)" in body
    sys_ = func_body(strip_comments(reds("CompletionSystem.reds")), "SetSettings")
    assert "SetScanSwitches(" in sys_ and "countVehicleOffers" in sys_


# ---- D131 (a), 1 Jan 2027: figures stored under older counting rules are counted again ------------------------------------

def test_stored_figures_carry_the_counting_rules():
    store = strip_comments(reds("SidecarStore.reds"))
    assert int(re.search(r"return (\d+);", func_body(store, "CountRules")).group(1)) >= 2
    assert r'\"count_rules\":" + IntToString(SidecarStore.CountRules())' in func_body(store, "ToJson")
    parse = func_body(store, "Parse")
    assert 'obj.HasKey("count_rules")' in parse  # a file from before 1.3.0 has no such key: its rules stay 0
    assert 's.rules = Cast<Int32>(obj.GetKeyInt64("count_rules"));' in parse


def test_old_figures_are_set_aside_only_when_the_plugin_can_recount():
    # load test of 1.3.0 rc1: a later save showed 68.5 % (old rules) beside an earlier one's 70.6 % (new rules)
    store = strip_comments(reds("SidecarStore.reds"))
    reload = func_body(store, "Reload")
    assert "let recount = CTPlugin.Available();" in reload
    assert "if IsDefined(entry) && (!recount || this.IsCurrent(entry)) {" in reload
    current = func_body(store, "IsCurrent")
    assert "entry.rules >= SidecarStore.CountRules()" in current and "Equals(entry.switches, this.m_countedUnder)" in current


def test_every_save_the_plugin_counted_is_stored():
    # D132 (a), 1 Jan 2027: a save that never had a file was empty again after each restart (load test of rc2)
    store = strip_comments(reds("SidecarStore.reds"))
    poll = func_body(store, "Poll")
    assert poll.index("this.AddScan(entry)") < poll.index("this.StoreScan(entry)") < poll.index('this.FinishScan(entry, "")')
    body = func_body(store, "StoreScan")
    assert "SidecarStore.ToJson(entry.figures, entry.playTime, entry.playthroughID)" in body and "m_stale" not in store
    assert 'SidecarStore.ToJson(figures, played, "")' in func_body(store, "WriteForLatestSave")


def test_stored_figures_follow_the_count_settings():
    # stored under other settings = not current: the plugin reports the settings it counts with, also in the main menu
    store = strip_comments(reds("SidecarStore.reds"))
    reload = func_body(store, "Reload")
    assert "let switches = CTPlugin.Switches();" in reload
    assert re.search(r"if NotEquals\(switches, this\.m_countedUnder\) \{\s*this\.m_countedUnder = switches;\s*"
                     r"this\.KeepOnlyScans\(false\);", reload)
    assert r'\"switches\":\"" + CTPlugin.Switches() + "\"' in func_body(store, "ToJson")
    assert 's.switches = obj.GetKeyString("switches");' in func_body(store, "Parse")
    assert 'n"CompletionTracker_CountSwitches"' in reds("Plugin.reds")


# ---- D133 (a), 1 Jan 2027: the panel says what to do, and shows the game's loading icon only while a save is read ---------

def test_without_a_selected_save_the_panel_asks_for_one():
    show = func_body(strip_comments(reds("SidecarStore.reds")), "ShowFor")
    assert re.search(r'if !IsDefined\(metadata\) \{\s*this\.ClearWant\(\);\s*'
                     r'this\.m_panel\.ShowMessage\("Select a save to see its completion"\);\s*return;', show)


def test_the_loading_icon_shows_only_while_a_save_is_read():
    store, dp = (strip_comments(reds(f)) for f in ("SidecarStore.reds", "DetailsPanel.reds"))
    assert func_body(store, "ShowFor").count("this.m_panel.ShowReading()") == 2 and "Reading this save" not in store
    reading = func_body(dp, "ShowReading")
    assert reading.index('this.ShowMessage("Reading...")') < reading.index("this.SetSpinning(true)")
    for fn in ("ShowMessage", "SetHeader"):  # every other content of the panel goes through one of these
        assert "this.SetSpinning(false)" in func_body(dp, fn), fn
    assert "this.SetHeader(" in func_body(dp, "ShowFigures") and "this.SetHeader(" in func_body(dp, "ShowCategory")


def test_the_loading_icon_is_the_games_own_and_stops_when_hidden():
    dp = strip_comments(reds("DetailsPanel.reds"))
    build, spin = func_body(dp, "BuildIcon"), func_body(dp, "SetSpinning")
    for part in ("notification_game_saved.inkatlas", 'n"spinner"', "default_loading.inkatlas", 'n"Frame"', 'n"Circle"'):
        assert part in build, part  # load_game_menu.inkwidget, LoadingLogoSpinner
    assert "loopInfinite = true" in spin and "this.m_spin.Stop()" in spin
