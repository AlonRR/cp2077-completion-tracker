"""The journal dump probe (probe/journal_dump/init.lua) run under LuaJIT against a simulated game: a fake JournalManager
holding a small made-up journal tree. No game is started. Needs `lupa` (uv run pytest)."""

import os

import pytest

lupa = pytest.importorskip("lupa.luajit21", reason="needs lupa")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROBE = os.path.join(ROOT, "probe", "journal_dump", "init.lua")

PRELUDE = r"""
SIM = { now = 0, gameT = 0, handlers = {}, pre = true, hasPlayer = false, calls = {}, sc = {} }
os.clock = function() return SIM.now end
os.time = function() return 1793300000 + math.floor(SIM.now) end
function print() end
function registerForEvent(name, fn) SIM.handlers[name] = fn end
local function rec(name) SIM.calls[#SIM.calls + 1] = name end

-- a made-up journal: folder entries (no state) and quests below them
local function node(id, parent, kind, qtype, state)
    return { id = id, parent = parent, kind = kind, qtype = qtype, state = state }
end
local root = node("quests", nil, "folder")
local mq = node("main_quest", root, "folder")
local sq = node("side_quest", root, "folder")
local ma = node("street_stories", root, "folder")
local ep1 = node("ep1", nil, "folder")
local ep1q = node("quests", ep1, "folder")
local ep1m = node("main_quest", ep1q, "folder")
local all = {
    node("q001_main", mq, "quest", "MainQuest", "Active"),
    node("sq010_side", sq, "quest", "SideQuest", "Succeeded"),
    node("mq002_minor", sq, "quest", "MinorQuest", "Inactive"),
    node("ma_wbr_01", ma, "quest", "StreetStory", "Failed"),
    node("sts_wat_02", ma, "quest", "Contract", "Active"),
    node("q307_tomorrow", ep1m, "quest", "MainQuest", "Inactive"),
    node("cp_bad_title", ma, "quest", "CyberPsycho", "Succeeded"),
    node("ma_tab\tbed", ma, "quest", "StreetStory", "Active"),   -- an id with a tab must not break the TSV
}
SIM.expected = #all

local function path(e)
    local parts, p = {}, e
    while p do table.insert(parts, 1, p.id) p = p.parent end
    return table.concat(parts, "/")
end

local function entryObj(n)
    local e = {}
    function e:GetId() rec("entry:GetId") return n.id end
    function e:GetType() rec("entry:GetType") return { value = n.qtype } end
    function e:GetTitle(jm)
        rec("entry:GetTitle")
        if n.id == "cp_bad_title" then error("title lookup failed") end
        return "Title of " .. n.id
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
function jm:GetEntryState(e) rec("jm:GetEntryState") return { value = e.__n.state } end
function jm:GetParentEntry(e) rec("jm:GetParentEntry") return wrap(e.__n.parent) end
function jm:IsEp1Entry(e)
    rec("jm:IsEp1Entry")
    if SIM.sc.ep1Errors then error("IsEp1Entry: bad argument") end
    return path(e.__n):sub(1, 3) == "ep1"
end
-- state-changing methods exist so a wrong call is recorded, not crashing
for _, m in ipairs({ "ChangeEntryState", "SetEntryVisited", "TrackEntry", "UntrackEntry", "SetEntryTracked" }) do
    jm[m] = function() rec("MUTATE:" .. m) end
end
-- every entry gets a mutator too
for _, n in ipairs(all) do
    local e = wrap(n)
    e.Track = function() rec("MUTATE:entry:Track") end
    e.SetState = function() rec("MUTATE:entry:SetState") end
end

local handler = {}
function handler:IsPreGame() return SIM.pre end
Game = {}
function Game.GetPlayer() if SIM.hasPlayer then return {} end return nil end
function Game.GetTimeSystem() return { GetGameTimeStamp = function() return SIM.gameT end } end
function Game.GetSystemRequestsHandler() return handler end
function Game.GetJournalManager()
    if SIM.sc.noJournal then error("no journal manager") end
    return jm
end

-- frame loop: seconds of real time at 20 fps; the game clock runs 8x once out of pre-game
function SIM.run(seconds)
    local dt = 0.05
    for _ = 1, math.floor(seconds / dt) do
        SIM.now = SIM.now + dt
        if not SIM.pre then SIM.gameT = SIM.gameT + dt * 8 end
        if SIM.handlers.onUpdate then SIM.handlers.onUpdate(dt) end
    end
end
"""


@pytest.fixture
def sim(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute(PRELUDE)
    with open(PROBE, encoding="utf-8") as f:
        lua.execute(f.read())
    lua.eval("SIM.handlers.onInit and SIM.handlers.onInit()")
    S = lua.eval("SIM")

    class Sim:
        folder = tmp_path

        def set(self, **kw):
            for k, v in kw.items():
                if k in ("pre", "hasPlayer"):
                    S[k] = v
                else:
                    S["sc"][k] = v

        def run(self, seconds):
            S["run"](seconds)

        def ready(self):
            self.set(pre=False, hasPlayer=True)

        def calls(self):
            return [S["calls"][i] for i in range(1, len(S["calls"]) + 1)]

        def expected(self):
            return S["expected"]

    return Sim()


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
    assert header == ["id", "path", "type", "state", "ep1", "title", "err"]
    assert len(rows) == sim.expected()
    by_id = {r["id"]: r for r in rows}
    r = by_id["q001_main"]
    assert (r["path"], r["type"], r["state"], r["ep1"], r["title"], r["err"]) == (
        "quests/main_quest/q001_main", "MainQuest", "Active", "false", "Title of q001_main", "")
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
    assert s["total_rows"] == "8"
    assert s["filter inactive"] == "2"
    assert s["filter active"] == "3"
    assert s["filter succeeded"] == "2"
    assert s["filter failed"] == "1"
    assert s["type_state MainQuest Active"] == "1"
    assert s["type_state MainQuest Inactive"] == "1"
    assert s["type_state StreetStory Failed"] == "1"
    assert s["type_state StreetStory Active"] == "1"
    assert s["type_state Contract Active"] == "1"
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
    assert set(mt) == {"journal_dump.tsv", "journal_summary.txt", "journal_dump.done"}
    assert mt["journal_dump.done"] >= max(mt["journal_dump.tsv"], mt["journal_summary.txt"])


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
    readonly = {"jm:GetQuests", "jm:GetEntryState", "jm:GetParentEntry", "jm:IsEp1Entry",
                "entry:GetId", "entry:GetType", "entry:GetTitle"}
    assert set(calls) <= readonly


def test_writes_only_in_its_own_folder(sim):
    src = open(PROBE, encoding="utf-8").read()
    assert "io.open(" in src
    for bad in ("../", "..\\", ":\\", "io.popen", "os.execute", "os.remove", "os.rename"):
        assert bad not in src
