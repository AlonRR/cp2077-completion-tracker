"""The journal dump probe (probe/journal_dump/init.lua) run under LuaJIT against a simulated game: a fake JournalManager
holding a small made-up journal tree. No game is started. Needs `lupa` (uv run pytest)."""

import os

import pytest

lupa = pytest.importorskip("lupa.luajit21", reason="needs lupa")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.path.join(ROOT, "probe", "journal_dump", "init.lua")

PRELUDE = r"""
SIM = { now = 0, gameT = 0, handlers = {}, pre = true, hasPlayer = false, calls = {}, sc = {}, frame = 0, perFrame = {},
        childOf = {}, byString = {} }
os.clock = function() return SIM.now end
os.time = function() return 1793300000 + math.floor(SIM.now) end
function print() end
function registerForEvent(name, fn) SIM.handlers[name] = fn end
local function rec(name) SIM.calls[#SIM.calls + 1] = name end

-- a made-up journal: folders, quests, phases and objectives. "hidden" quests are in the tree but GetQuests never
-- returns them (as on a real save: quests not yet met).
local function node(id, parent, class, qtype, state, hidden)
    return { id = id, parent = parent, class = class, qtype = qtype, state = state, hidden = hidden }
end
local F, Q, P, O = "gameJournalFolderEntry", "gameJournalQuest", "gameJournalQuestPhase", "gameJournalQuestObjective"
local root = node("quests", nil, F)
local mq = node("main_quest", root, F)
local sq = node("side_quest", root, F)
local ma = node("street_stories", root, F)
local mact = node("minor_activities", root, F)
local ep1 = node("ep1", nil, F)
local ep1q = node("quests", ep1, F)
local ep1m = node("main_quest", ep1q, F)
local q001 = node("q001_main", mq, Q, "MainQuest", "Active")
local sts = node("sts_wat_02", ma, Q, "Contract", "Active")
local district = node("watson", mact, Q, "Contract", "Active")
local tree = {
    root, mq, sq, ma, mact, ep1, ep1q, ep1m,
    q001, node("q001_ph1", q001, P, nil, "Active"),
    node("sq010_side", sq, Q, "SideQuest", "Succeeded"),
    node("mq002_minor", sq, Q, "MinorQuest", "Inactive"),
    node("sq099_unmet", sq, Q, "SideQuest", "Inactive", true),     -- in the tree, not in GetQuests
    node("ma_wbr_01", ma, Q, "StreetStory", "Failed"),
    sts, node("sts_ph1", sts, P, nil, "Active"),
    node("cp_bad_title", ma, Q, "CyberPsycho", "Succeeded"),
    node("ma_tab\tbed", ma, Q, "StreetStory", "Active"),   -- an id with a tab must not break the TSV
    district,
    node("q307_tomorrow", ep1m, Q, "MainQuest", "Inactive"),
}
local function add(n) tree[#tree + 1] = n return n end
local PHONE, PIN, LINK, POI = "gameJournalPhoneMessage", "gameJournalQuestMapPin", "gameJournalQuestCodexLink",
    "gameJournalQuestPointOfInterestMapPin"
add(node("q001_o1", tree[10], O, nil, "Active")); add(node("q001_o2", tree[10], O, nil, "Succeeded"))
add(node("sts_o1", tree[16], O, nil, "Active")); add(node("sts_o2", tree[16], O, nil, "Inactive"))
add(node("ncpd_o1", district, O, nil, "Succeeded")); add(node("ncpd_o2", district, O, nil, "Succeeded"))
add(node("ncpd_o3", district, O, nil, "Active"))
-- a Phantom Liberty quest with a phase and objectives
local q307 = tree[20]
assert(q307.id == "q307_tomorrow" and tree[10].id == "q001_ph1" and tree[16].id == "sts_ph1")
local q307ph = add(node("q307_ph1", q307, P, nil, "Active"))
add(node("q307_o1", q307ph, O, nil, "Active")); add(node("q307_o2", q307ph, O, nil, "Succeeded"))
-- map pins and codex links hang under quests and objectives: counted, never emitted
add(node("pin_q001", tree[10], PIN, nil, "Active"))
add(node("link_q001", tree[10], LINK, nil, "Active"))
add(node("poi_sts", tree[16], POI, nil, "Active")); add(node("pin_sts", tree[16], PIN, nil, "Active"))
add(node("pin_q307", q307ph, PIN, nil, "Active"))
-- branches that are not quests: never walked
local contacts = node("contacts", nil, F)
local judy = node("judy", contacts, F)
local codex = node("codex", nil, F)
add(contacts); add(judy); add(codex)
add(node("msg1", judy, PHONE, nil, "Active")); add(node("msg2", judy, PHONE, nil, "Active"))
add(node("codex_entry", codex, F))
local all = {}
for i, n in ipairs(tree) do
    n.hash = 7000 + i
    n.key = 1000 + i
    if n.class == Q and not n.hidden then all[#all + 1] = n end
end
SIM.expected = #all
SIM.treeTotal = #tree

local function path(e)
    local parts, p = {}, e
    while p do table.insert(parts, 1, p.id) p = p.parent end
    return table.concat(parts, "/")
end

-- GetLocalizedText("LocKey#n") works; Game.GetLocalizedTextByKey wants a CName and rejects numbers (the real one did)
local texts = {}
for _, n in ipairs(tree) do texts["LocKey#" .. n.key] = "Title of " .. n.id end
function GetLocalizedText(k)
    rec("GetLocalizedText")
    if SIM.sc.noGlobalLoc then error("GetLocalizedText: not available") end
    if type(k) ~= "string" then error("GetLocalizedText: parameter 1 must be string") end
    return texts[k] or ""
end
CName = { new = function(s) return { __cname = s } end }
local function entryObj(n)
    local e = {}
    function e:GetId() rec("entry:GetId") return n.id end
    function e:GetType() rec("entry:GetType") return { value = n.qtype } end
    function e:GetClassName() rec("entry:GetClassName") return { value = n.class } end
    function e:GetTitle(jm)
        rec("entry:GetTitle")
        if n.id == "cp_bad_title" then error("title lookup failed") end
        if n.class ~= Q then return "" end
        return "LocKey#" .. n.key
    end
    e.__n = n
    return e
end
local wrappers = {}
local function wrap(n) if n == nil then return nil end wrappers[n] = wrappers[n] or entryObj(n) return wrappers[n] end

gameJournalRequestStateFilter = { new = function(t) return t end }
gameJournalRequestContext = { new = function(t) return t end }

local jm = {}
function jm:GetQuests(ctx)
    rec("jm:GetQuests")
    local f, out = ctx.stateFilter, {}
    for _, n in ipairs(all) do
        local s = n.state
        if (s == "Inactive" and f.inactive) or (s == "Active" and f.active) or (s == "Succeeded" and f.succeeded)
           or (s == "Failed" and f.failed) then out[#out + 1] = wrap(n) end
    end
    SIM.lastFilter = f
    return out
end
function jm:GetEntryState(e) rec("jm:GetEntryState") if e.__n.state == nil then return nil end return { value = e.__n.state } end
function jm:GetParentEntry(e) rec("jm:GetParentEntry") return wrap(e.__n.parent) end
function jm:GetEntryHash(e) rec("jm:GetEntryHash") if SIM.sc.noHash then error("GetEntryHash: bad argument") end return e.__n.hash end
-- extra synthetic entries: a chain 10 deep under the ep1 root; 20100 objectives under street_stories
local synth = {}
local function synthNode(id, parent, class, state, hash)
    local n = node(id, parent, class, nil, state)
    n.hash, n.key = hash, hash
    return n
end
function jm:GetChildren(e, filter)
    rec("jm:GetChildren")
    SIM.childOf[#SIM.childOf + 1] = e.__n.id
    SIM.perFrame[SIM.frame] = (SIM.perFrame[SIM.frame] or 0) + 1
    local f = filter
    SIM.childFilter = f
    if SIM.sc.noChildrenOn == e.__n.id then error("GetChildren: bad argument") end
    local out = {}
    local function pass(n)
        local s = n.state
        return s == nil or (s == "Inactive" and f.inactive) or (s == "Active" and f.active)
            or (s == "Succeeded" and f.succeeded) or (s == "Failed" and f.failed)
    end
    for _, n in ipairs(tree) do
        if n.parent == e.__n and pass(n) then out[#out + 1] = wrap(n) end
    end
    if SIM.sc.deepChain and e.__n == root then out[#out + 1] = wrap(synthNode("deep1", root, F, nil, 900001)) end
    if SIM.sc.deepChain and e.__n.id:match("^deep(%d+)$") then
        local k = tonumber(e.__n.id:match("^deep(%d+)$"))
        out[#out + 1] = wrap(synthNode("deep" .. (k + 1), e.__n, F, nil, 900001 + k))
    end
    if SIM.sc.manyChildren and e.__n == ma then
        for i = 1, SIM.sc.manyChildren do out[#out + 1] = wrap(synthNode("bulk" .. i, ma, O, "Active", 100000 + i)) end
    end
    if SIM.sc.pairReturn then return true, out end
    return out
end
-- GetEntryByString(path, className): the entry only when the class name matches its class exactly; the real class of
-- the quest folder is not known, so the fake accepts the plain folder class only
function jm:GetEntryByString(p, cls)
    rec("jm:GetEntryByString")
    SIM.byString[#SIM.byString + 1] = p .. "|" .. cls
    if SIM.sc.noByString then error("GetEntryByString: unavailable") end
    for _, n in ipairs(tree) do
        if path(n) == p and n.class == cls then return wrap(n) end
    end
    return nil
end
-- state-changing methods exist so a wrong call is recorded, not crashing
for _, m in ipairs({ "ChangeEntryState", "SetEntryVisited", "TrackEntry", "UntrackEntry", "SetEntryTracked" }) do
    jm[m] = function() rec("MUTATE:" .. m) end
end
-- every entry gets a mutator too
for _, n in ipairs(tree) do
    local e = wrap(n)
    e.Track = function() rec("MUTATE:entry:Track") end
    e.SetState = function() rec("MUTATE:entry:SetState") end
end
function jm:IsEp1Entry(e)
    rec("jm:IsEp1Entry")
    if SIM.sc.ep1Errors then error("IsEp1Entry: bad argument") end
    return path(e.__n):sub(1, 3) == "ep1"
end

local handler = {}
function handler:IsPreGame() return SIM.pre end
Game = {}
function Game.GetPlayer() if SIM.hasPlayer then return {} end return nil end
function Game.GetTimeSystem() return { GetGameTimeStamp = function() return SIM.gameT end } end
function Game.GetSystemRequestsHandler() return handler end
function Game.GetLocalizedTextByKey(k)
    rec("Game.GetLocalizedTextByKey")
    if SIM.sc.noCNameLoc then error("GetLocalizedTextByKey: unavailable (CName)") end
    if type(k) ~= "table" or not k.__cname then error("parameter 1 must be CName") end
    return texts[k.__cname] or ""
end
function Game.GetJournalManager()
    if SIM.sc.noJournal then error("no journal manager") end
    return jm
end

-- frame loop: seconds of real time at 20 fps; the game clock runs 8x once out of pre-game
function SIM.step()
    local dt = 0.05
    SIM.frame = SIM.frame + 1
    SIM.now = SIM.now + dt
    if not SIM.pre then SIM.gameT = SIM.gameT + dt * 8 end
    if SIM.handlers.onUpdate then SIM.handlers.onUpdate(dt) end
end
function SIM.run(seconds)
    for _ = 1, math.floor(seconds / 0.05) do SIM.step() end
end
"""


# CET 1.37 on 2.5 has no coroutine library (measured: probe v3 on a save, 5 Dec 2026, "attempt to index global
# 'coroutine' (a nil value)"), so the simulated game has none either.
CET_LIBS = "coroutine = nil"


def test_no_coroutine_in_the_probe():
    text = open(PROBE, encoding="utf-8").read()
    assert "coroutine." not in text


class Sim:
    def __init__(self, S, folder):
        self.S = S
        self.folder = folder

    def set(self, **kw):
        for k, v in kw.items():
            if k in ("pre", "hasPlayer"):
                self.S[k] = v
            else:
                self.S["sc"][k] = v

    def run(self, seconds):
        self.S["run"](seconds)

    def step(self):
        self.S["step"]()

    def children_asked(self):
        return [self.S["childOf"][i] for i in range(1, len(self.S["childOf"]) + 1)]

    def by_string(self):
        return [self.S["byString"][i] for i in range(1, len(self.S["byString"]) + 1)]

    def max_children_per_frame(self):
        return max(self.S["perFrame"][k] for k in self.S["perFrame"])

    def ready(self):
        self.set(pre=False, hasPlayer=True)

    def calls(self):
        return [self.S["calls"][i] for i in range(1, len(self.S["calls"]) + 1)]

    def child_filter(self):
        f = self.S["childFilter"]
        return {k: f[k] for k in ("inactive", "active", "succeeded", "failed")}

    def expected(self):
        return self.S["expected"]


@pytest.fixture
def sim(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(PRELUDE)
    lua.execute(CET_LIBS)
    with open(PROBE, encoding="utf-8") as f:
        lua.execute(f.read())
    lua.eval("SIM.handlers.onInit and SIM.handlers.onInit()")
    return Sim(lua.eval("SIM"), tmp_path)


def read_tsv(folder):
    lines = (folder / "journal_dump.tsv").read_text(encoding="utf-8").split("\n")
    lines = [ln for ln in lines if ln != ""]
    header = lines[0].split("\t")
    return header, [dict(zip(header, ln.split("\t"))) for ln in lines[1:]]


def read_summary(folder):
    out = {}
    for ln in (folder / "journal_summary.txt").read_text(encoding="utf-8").splitlines():
        if ":" in ln:
            k, v = ln.rsplit(":", 1)
            out[k.strip()] = v.strip()
    return out


def test_nothing_written_before_save_is_in_play(sim):
    sim.run(5)  # pre-game, no player
    sim.set(pre=False)  # out of pre-game but still no player
    sim.run(5)
    assert not list(sim.folder.iterdir())
    assert "jm:GetQuests" not in sim.calls()


def test_waits_for_game_clock_to_move(sim):
    sim.set(pre=False, hasPlayer=True)
    sim.run(0.5)  # 4 game seconds: a loading screen, not play
    assert not (sim.folder / "journal_dump.done").exists()
    sim.run(10)
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


def test_tsv_header_and_rows(sim):
    sim.ready()
    sim.run(10)
    header, rows = read_tsv(sim.folder)
    assert header == ["id", "hash", "path", "type", "state", "ep1", "title", "err"]
    assert len(rows) == sim.expected()
    by_id = {r["id"]: r for r in rows}
    r = by_id["q001_main"]
    assert (r["path"], r["type"], r["state"], r["ep1"], r["title"], r["err"]) == (
        "quests/main_quest/q001_main", "MainQuest", "Active", "false", "Title of q001_main", "")
    assert r["hash"] == "7009"
    assert by_id["mq002_minor"]["state"] == "Inactive" and by_id["mq002_minor"]["type"] == "MinorQuest"
    assert by_id["ma_wbr_01"]["state"] == "Failed" and by_id["ma_wbr_01"]["type"] == "StreetStory"
    assert by_id["sts_wat_02"]["type"] == "Contract"


def test_ep1_row(sim):
    sim.ready()
    sim.run(10)
    _, rows = read_tsv(sim.folder)
    ep1 = {r["id"]: r for r in rows}["q307_tomorrow"]
    assert ep1["ep1"] == "true"
    assert ep1["path"] == "ep1/quests/main_quest/q307_tomorrow"


def test_title_error_does_not_stop_dump(sim):
    sim.ready()
    sim.run(10)
    _, rows = read_tsv(sim.folder)
    bad = {r["id"]: r for r in rows}["cp_bad_title"]
    assert bad["title"] == ""
    assert "title lookup failed" in bad["err"]
    assert bad["type"] == "CyberPsycho" and bad["state"] == "Succeeded"
    assert len(rows) == sim.expected()
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


def test_ep1_call_error_gives_question_mark(sim):
    sim.set(ep1Errors=True)
    sim.ready()
    sim.run(10)
    _, rows = read_tsv(sim.folder)
    assert len(rows) == sim.expected()
    assert all(r["ep1"] == "?" for r in rows)
    assert all("IsEp1Entry" in r["err"] for r in rows)
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


def test_tab_in_id_does_not_break_columns(sim):
    sim.ready()
    sim.run(10)
    header, rows = read_tsv(sim.folder)
    assert len(rows) == sim.expected()
    assert all(len(r) == len(header) for r in rows)
    assert "ma_tab bed" in {r["id"] for r in rows}


def test_summary_counts(sim):
    sim.ready()
    sim.run(10)
    s = read_summary(sim.folder)
    assert s["total_rows"] == "9"
    assert s["filter inactive"] == "2"
    assert s["filter active"] == "4"
    assert s["filter succeeded"] == "2"
    assert s["filter failed"] == "1"
    assert s["type_state MainQuest Active"] == "1"
    assert s["type_state MainQuest Inactive"] == "1"
    assert s["type_state StreetStory Failed"] == "1"
    assert s["type_state StreetStory Active"] == "1"
    assert s["type_state Contract Active"] == "2"
    assert "elapsed_seconds" in s and "game_version" in s


def test_five_queries_made(sim):
    sim.ready()
    sim.run(10)
    assert sim.calls().count("jm:GetQuests") == 5


def test_runs_once(sim):
    sim.ready()
    sim.run(10)
    n = len(sim.calls())
    sim.run(10)
    assert len(sim.calls()) == n


def test_done_marker_written_last(sim):
    sim.ready()
    sim.run(10)
    mt = {p.name: p.stat().st_mtime_ns for p in sim.folder.iterdir()}
    assert set(mt) == {"journal_dump.tsv", "journal_tree.tsv", "journal_summary.txt", "journal_dump.done"}
    assert mt["journal_dump.done"] >= max(mt["journal_dump.tsv"], mt["journal_tree.tsv"], mt["journal_summary.txt"])


def test_error_in_journal_manager_goes_in_marker(sim):
    sim.set(noJournal=True)
    sim.ready()
    sim.run(10)
    text = (sim.folder / "journal_dump.done").read_text()
    assert text != "ok" and "no journal manager" in text


def test_no_state_changing_call(sim):
    sim.ready()
    sim.run(10)
    calls = sim.calls()
    assert calls, "the fake recorded nothing, so the check proves nothing"
    assert [c for c in calls if c.startswith("MUTATE")] == []
    readonly = {"jm:GetQuests", "jm:GetEntryState", "jm:GetParentEntry", "jm:IsEp1Entry", "jm:GetEntryHash",
                "jm:GetChildren", "jm:GetEntryByString", "entry:GetId", "entry:GetType", "entry:GetTitle", "entry:GetClassName",
                "GetLocalizedText", "Game.GetLocalizedTextByKey"}
    assert set(calls) <= readonly


def test_writes_only_in_its_own_folder(sim):
    src = open(PROBE, encoding="utf-8").read()
    assert "io.open(" in src
    for bad in ("../", "..\\", ":\\", "io.popen", "os.execute", "os.remove", "os.rename"):
        assert bad not in src


def read_tree(folder):
    lines = [ln for ln in (folder / "journal_tree.tsv").read_text(encoding="utf-8").split("\n") if ln != ""]
    header = lines[0].split("\t")
    return header, [dict(zip(header, ln.split("\t"))) for ln in lines[1:]]


def test_titles_use_global_localiser_first(sim):
    sim.ready()
    sim.run(10)
    _, rows = read_tsv(sim.folder)
    assert {r["id"]: r["title"] for r in rows}["sts_wat_02"] == "Title of sts_wat_02"
    assert "Game.GetLocalizedTextByKey" not in sim.calls()
    assert all(r["err"] == "" for r in rows if r["id"] != "cp_bad_title")


def test_title_falls_back_to_cname_call(sim):
    sim.set(noGlobalLoc=True)
    sim.ready()
    sim.run(10)
    _, rows = read_tsv(sim.folder)
    by_id = {r["id"]: r for r in rows}
    assert by_id["q001_main"]["title"] == "Title of q001_main"
    assert "Game.GetLocalizedTextByKey" in sim.calls()


def test_title_error_text_kept_when_both_fail(sim):
    sim.set(noGlobalLoc=True, noCNameLoc=True)
    sim.ready()
    sim.run(10)
    _, rows = read_tsv(sim.folder)
    r = {x["id"]: x for x in rows}["q001_main"]
    assert r["title"] == ""
    assert "GetLocalizedText: not available" in r["err"] and "CName" in r["err"]
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


def test_hash_error_goes_in_err(sim):
    sim.set(noHash=True)
    sim.ready()
    sim.run(10)
    _, rows = read_tsv(sim.folder)
    assert len(rows) == sim.expected()
    assert all(r["hash"] == "" and "GetEntryHash" in r["err"] for r in rows)


def test_tree_header_and_total(sim):
    sim.ready()
    sim.run(10)
    header, rows = read_tree(sim.folder)
    assert header == ["depth", "hash", "id", "path", "class", "state", "type", "ep1", "err"]
    assert len(rows) == 29
    assert all(len(r) == len(header) for r in rows)
    assert len({r["path"] for r in rows}) == 29, "an entry was written twice"


def test_tree_holds_quest_not_returned_by_getquests(sim):
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    by_id = {r["id"]: r for r in rows}
    unmet = by_id["sq099_unmet"]
    assert (unmet["class"], unmet["state"], unmet["type"], unmet["path"], unmet["depth"]) == (
        "gameJournalQuest", "Inactive", "SideQuest", "quests/side_quest/sq099_unmet", "2")
    _, dump = read_tsv(sim.folder)
    assert "sq099_unmet" not in {r["id"] for r in dump}


def test_tree_folders_phases_and_objectives(sim):
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    by_id = {r["id"]: r for r in rows}
    by_path = {r["path"]: r for r in rows}
    assert by_path["quests"]["depth"] == "0" and by_path["quests"]["class"] == "gameJournalFolderEntry"
    assert by_path["quests"]["state"] == "" and by_path["quests"]["type"] == ""
    assert by_path["ep1/quests"]["depth"] == "1" and by_path["ep1/quests"]["ep1"] == "true"
    assert "ep1" not in by_path, "the ep1 root is above the quest folder: not a start"
    assert by_id["q307_tomorrow"]["path"] == "ep1/quests/main_quest/q307_tomorrow"
    ph = by_id["sts_ph1"]
    assert (ph["class"], ph["path"], ph["depth"]) == (
        "gameJournalQuestPhase", "quests/street_stories/sts_wat_02/sts_ph1", "3")
    ob = by_id["sts_o2"]
    assert (ob["class"], ob["state"], ob["depth"]) == ("gameJournalQuestObjective", "Inactive", "4")
    assert by_id["ncpd_o1"]["path"] == "quests/minor_activities/watson/ncpd_o1"
    assert by_id["ma_tab bed"]["hash"].isdigit()


def test_children_asked_with_all_four_filter_bits(sim):
    sim.ready()
    sim.run(10)
    f = sim.child_filter()
    assert f == {"inactive": True, "active": True, "succeeded": True, "failed": True}


def test_children_pair_return_form(sim):
    sim.set(pairReturn=True)
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    assert len(rows) == 29


def test_getchildren_error_on_one_entry_is_kept(sim):
    sim.set(noChildrenOn="sts_wat_02")
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    by_id = {r["id"]: r for r in rows}
    assert "GetChildren" in by_id["sts_wat_02"]["err"]
    assert "sts_ph1" not in by_id and "ncpd_o1" in by_id
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


def test_tree_depth_limited_to_six_below_a_start(sim):
    sim.set(deepChain=True)
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    deep = sorted(int(r["depth"]) for r in rows if r["id"].startswith("deep"))
    assert deep == [1, 2, 3, 4, 5, 6]


def test_summary_tree_lines(sim):
    sim.ready()
    sim.run(10)
    s = read_summary(sim.folder)
    assert s["tree_rows_total"] == "29"
    assert s["tree_class gameJournalFolderEntry"] == "7"
    assert s["tree_class gameJournalQuest"] == "10"
    assert s["tree_class gameJournalQuestPhase"] == "3"
    assert s["tree_class gameJournalQuestObjective"] == "9"
    assert not any(k.startswith("tree_class") and ("Pin" in k or "Link" in k) for k in s)
    assert s["tree_quest_class_entries"] == "10"
    assert s["getquests_count"] == "9"
    assert s["tree_quest_class_not_in_getquests"] == "1"
    assert s["minor_activities_objective_state Succeeded"] == "2"
    assert s["minor_activities_objective_state Active"] == "1"
    assert not any(k.startswith("minor_activities_objective_state") and k.endswith(("Failed", "Inactive")) for k in s)
    assert s["tree_cap_hit"] == "false"


def test_tree_cap_stops_at_50000_rows(sim):
    sim.set(manyChildren=50100)
    sim.ready()
    sim.run(40)
    _, rows = read_tree(sim.folder)
    assert len(rows) == 50000
    s = read_summary(sim.folder)
    assert s["tree_cap_hit"] == "true" and s["tree_rows_total"] == "50000"
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


def test_contacts_and_codex_are_not_walked(sim):
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    ids = {r["id"] for r in rows}
    assert not ids & {"contacts", "judy", "msg1", "msg2", "codex", "codex_entry"}
    assert not any(r["class"] == "gameJournalPhoneMessage" for r in rows)
    asked = sim.children_asked()
    assert asked, "no GetChildren call recorded, so the check proves nothing"
    assert not set(asked) & {"contacts", "judy", "msg1", "msg2", "codex", "codex_entry"}


def test_map_pins_and_codex_links_counted_not_emitted(sim):
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    skipped = {"pin_q001", "link_q001", "poi_sts", "pin_sts", "pin_q307"}
    assert not skipped & {r["id"] for r in rows}
    assert not set(sim.children_asked()) & skipped, "a skipped row was descended into"
    s = read_summary(sim.folder)
    assert s["tree_skipped_class gameJournalQuestMapPin"] == "3"
    assert s["tree_skipped_class gameJournalQuestCodexLink"] == "1"
    assert s["tree_skipped_class gameJournalQuestPointOfInterestMapPin"] == "1"
    assert s["tree_skipped_total"] == "5"
    assert s["tree_rows_total"] == "29"


def test_quest_roots_found_by_ancestors_and_by_string(sim):
    sim.ready()
    sim.run(10)
    s = read_summary(sim.folder)
    assert s["start_root quests"] == "ancestors,GetEntryByString"
    assert s["start_root ep1/quests"] == "ancestors,GetEntryByString"
    # the real class name of the quest folder is unknown: the primary-folder class is tried first, then the plain one
    assert s["getentrybystring quests gameJournalPrimaryFolderEntry"] == "null"
    assert s["getentrybystring quests gameJournalFolderEntry"] == "found"
    assert s["getentrybystring ep1/quests gameJournalFolderEntry"] == "found"
    assert "quests|gameJournalPrimaryFolderEntry" in sim.by_string()


def test_walk_survives_getentrybystring_error(sim):
    sim.set(noByString=True)
    sim.ready()
    sim.run(10)
    s = read_summary(sim.folder)
    assert s["start_root quests"] == "ancestors" and s["start_root ep1/quests"] == "ancestors"
    assert s["getentrybystring quests gameJournalFolderEntry"].startswith("error")
    assert s["tree_rows_total"] == "29"
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


def test_summary_quests_per_folder_and_type(sim):
    sim.ready()
    sim.run(10)
    s = read_summary(sim.folder)
    assert s["quests_in quests/main_quest"] == "1"
    assert s["quests_in quests/side_quest"] == "3"
    assert s["quests_in quests/street_stories"] == "4"
    assert s["quests_in quests/minor_activities"] == "1"
    assert s["quests_in ep1/quests/main_quest"] == "1"
    assert s["quests_of_type MainQuest"] == "2"
    assert s["quests_of_type SideQuest"] == "2"
    assert s["quests_of_type StreetStory"] == "2"
    assert s["quests_of_type Contract"] == "2"
    assert s["quests_of_type MinorQuest"] == "1" and s["quests_of_type CyberPsycho"] == "1"
    assert s["ep1_objective_state Active"] == "1" and s["ep1_objective_state Succeeded"] == "1"
    assert not any(k.startswith("ep1_objective_state") and k.endswith(("Failed", "Inactive")) for k in s)


def test_walk_is_spread_over_frames(sim):
    sim.set(manyChildren=2000)
    sim.ready()
    done = sim.folder / "journal_dump.done"
    for _ in range(400):
        sim.step()
        if done.exists():
            break
    assert done.exists() and done.read_text() == "ok"
    _, rows = read_tree(sim.folder)
    assert len(rows) == 29 + 2000
    s = read_summary(sim.folder)
    assert s["tree_rows_total"] == str(29 + 2000)
    assert int(s["entries_per_frame_limit"]) == 300
    assert int(s["max_entries_per_frame"]) <= 300
    assert int(s["frames_used"]) >= (29 + 2000) // 300
    # measured outside the probe: GetChildren is called once per walked entry
    assert sim.max_children_per_frame() <= 300


def test_no_output_until_the_walk_has_finished(sim):
    sim.set(manyChildren=2000)
    sim.ready()
    sim.run(4)   # past the 30 game seconds wait, a few frames into the walk
    assert sim.calls().count("jm:GetChildren") > 0, "the walk has not started"
    assert not list(sim.folder.iterdir()), "files written while the walk is still running"
    sim.run(20)
    assert (sim.folder / "journal_dump.done").read_text() == "ok"


@pytest.fixture
def sim_lua(tmp_path, monkeypatch):
    """Like `sim`, but also returns the Lua runtime, to wrap a method of the simulated journal manager."""
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(PRELUDE)
    lua.execute(CET_LIBS)
    with open(PROBE, encoding="utf-8") as f:
        lua.execute(f.read())
    lua.eval("SIM.handlers.onInit and SIM.handlers.onInit()")
    return lua, Sim(lua.eval("SIM"), tmp_path)


FIRST_CHILDREN_TWICE = """
local jm = Game.GetJournalManager()
local orig, first = jm.GetChildren, true
jm.GetChildren = function(self, e, f)
    local out = orig(self, e, f)
    if first and #out > 0 then first = false out[#out + 1] = out[1] end
    return out
end
"""


def test_an_entry_listed_twice_gets_one_tree_row(sim_lua):
    lua, sim = sim_lua
    lua.execute(FIRST_CHILDREN_TWICE)
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    keys = [(r["hash"], r["path"]) for r in rows]
    assert len(keys) == len(set(keys))
    assert len(rows) == 29


def test_a_child_whose_id_cannot_be_read_gets_a_question_mark_in_its_path(sim_lua):
    lua, sim = sim_lua
    lua.execute(
        "local jm = Game.GetJournalManager()\n"
        "local orig, done = jm.GetChildren, false\n"
        "jm.GetChildren = function(self, e, f)\n"
        "    local out = orig(self, e, f)\n"
        "    if not done and #out > 0 then done = true out[1].GetId = function() error('no id') end end\n"
        "    return out\n"
        "end")
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    assert any(r["path"].endswith("/?") for r in rows)


def test_two_errors_on_one_tree_row_are_joined_with_a_bar(sim):
    sim.set(ep1Errors=True, noChildrenOn="sts_wat_02")
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    err = {r["id"]: r for r in rows}["sts_wat_02"]["err"]
    assert "IsEp1Entry" in err and "GetChildren" in err
    assert " | " in err


def test_depth_limit_holds_even_if_the_chain_never_ends(sim_lua):
    # a bounded form of test_tree_depth_limited_to_six_below_a_start: the journal stops answering after 60 child
    # requests, so a walk that ignores the depth limit ends with too many deep rows instead of never ending
    lua, sim = sim_lua
    lua.execute(
        "local jm = Game.GetJournalManager()\n"
        "local orig, n = jm.GetChildren, 0\n"
        "jm.GetChildren = function(self, e, f)\n"
        "    n = n + 1\n"
        "    if n > 60 then error('request budget spent') end\n"
        "    return orig(self, e, f)\n"
        "end")
    sim.set(deepChain=True)
    sim.ready()
    sim.run(10)
    _, rows = read_tree(sim.folder)
    deep = sorted(int(r["depth"]) for r in rows if r["id"].startswith("deep"))
    assert deep == [1, 2, 3, 4, 5, 6]
