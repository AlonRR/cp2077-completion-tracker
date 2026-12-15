"""A simulated CET game for the mod's Lua tests (lupa, LuaJIT): a fake journal built from a list of quests, a fake
redscript system, a fake Native Settings UI, and a frame loop. No game is started."""

import os

import pytest

lupa = pytest.importorskip("lupa.luajit21", reason="needs lupa")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MOD = os.path.join(ROOT, "mod", "completion_tracker")

PRELUDE = r"""
SIM = { now = 0, gameT = 0, handlers = {}, hooks = {}, pre = true, hasPlayer = false, calls = {}, sc = {}, frame = 0,
        perFrame = {}, events = {}, log = {}, sysCalls = {}, mods = {}, nsCalls = {}, refresh = false }
os.clock = function() return SIM.now end
os.time = function() return 1793300000 + math.floor(SIM.now) end
function print(...)
    local t = {}
    for i = 1, select("#", ...) do t[#t + 1] = tostring((select(i, ...))) end
    SIM.log[#SIM.log + 1] = table.concat(t, " ")
end
function registerForEvent(name, fn) SIM.handlers[name] = fn end
function Observe(cls, fn, cb) SIM.hooks["before:" .. cls .. "." .. fn] = cb end
function ObserveAfter(cls, fn, cb) SIM.hooks["after:" .. cls .. "." .. fn] = cb end
function SIM.fire(cls, fn, ...)
    for _, k in ipairs({ "before:", "after:" }) do
        local cb = SIM.hooks[k .. cls .. "." .. fn]
        if cb then cb({}, ...) end
    end
end
function GetMod(name) return SIM.mods[name] end
local function rec(name) SIM.calls[#SIM.calls + 1] = name end

gameJournalRequestStateFilter = { new = function(t) return t end }
gameJournalRequestContext = { new = function(t) return t end }

local F, Q = "gameJournalFolderEntry", "gameJournalQuest"
local nodes, byPath, wrappers = {}, {}, {}
local function node(id, parent, class, qtype, state)
    local n = { id = id, parent = parent, class = class, qtype = qtype, state = state, kids = {} }
    n.hash = 7000 + #nodes + 1
    nodes[#nodes + 1] = n
    if parent then parent.kids[#parent.kids + 1] = n end
    return n
end
local function pathOf(n)
    local parts, p = {}, n
    while p do table.insert(parts, 1, p.id) p = p.parent end
    return table.concat(parts, "/")
end
-- list of { path, type, state, err = id of an entry whose calls fail }; folders are made from the path
function SIM.build(list)
    nodes, byPath, wrappers = {}, {}, {}
    SIM.all = {}
    for _, q in ipairs(list) do
        local parent, acc = nil, ""
        local comps = {}
        for c in q.path:gmatch("[^/]+") do comps[#comps + 1] = c end
        for i = 1, #comps - 1 do
            acc = (i == 1) and comps[1] or (acc .. "/" .. comps[i])
            if not byPath[acc] then byPath[acc] = node(comps[i], parent, F) end
            parent = byPath[acc]
        end
        local n = node(comps[#comps], parent, Q, q.type, q.state)
        n.bad = q.bad
        byPath[q.path] = n
        SIM.all[#SIM.all + 1] = n
    end
end
local function entryObj(n)
    local e = {}
    function e:GetId() rec("entry:GetId") return n.id end
    function e:GetType() rec("entry:GetType") if n.bad then error("GetType failed") end return { value = n.qtype } end
    function e:GetClassName() rec("entry:GetClassName") return { value = n.class } end
    e.__n = n
    e.Track = function() rec("MUTATE:entry:Track") end
    e.SetState = function() rec("MUTATE:entry:SetState") end
    return e
end
local function wrap(n) if n == nil then return nil end wrappers[n] = wrappers[n] or entryObj(n) return wrappers[n] end

local function pass(n, f)
    local s = n.state
    return s == nil or (s == "Inactive" and f.inactive) or (s == "Active" and f.active)
        or (s == "Succeeded" and f.succeeded) or (s == "Failed" and f.failed) or s == "Undefined"
end
local jm = {}
function jm:GetQuests(ctx)
    rec("jm:GetQuests")
    local out = {}
    for _, n in ipairs(SIM.all) do if pass(n, ctx.stateFilter) then out[#out + 1] = wrap(n) end end
    return out
end
function jm:GetEntryState(e)
    rec("jm:GetEntryState")
    SIM.perFrame[SIM.frame] = (SIM.perFrame[SIM.frame] or 0) + 1
    if e.__n.state == nil then return nil end
    return { value = e.__n.state }
end
function jm:GetParentEntry(e) rec("jm:GetParentEntry") return wrap(e.__n.parent) end
function jm:GetEntryHash(e) rec("jm:GetEntryHash") return e.__n.hash end
function jm:GetChildren(e, filter)
    rec("jm:GetChildren")
    SIM.perFrame[SIM.frame] = (SIM.perFrame[SIM.frame] or 0) + 1
    SIM.childFilter = filter
    local out = {}
    for _, n in ipairs(e.__n.kids) do if pass(n, filter) then out[#out + 1] = wrap(n) end end
    if SIM.sc.pairReturn then return true, out end
    return out
end
function jm:GetEntryByString(p, cls)
    rec("jm:GetEntryByString")
    if p == "quests" and cls == F then SIM.events[#SIM.events + 1] = "root" end
    if SIM.sc.noByString then error("GetEntryByString: unavailable") end
    local n = byPath[p]
    if n and n.class == cls then return wrap(n) end
    return nil
end
function jm:IsEp1Entry(e) rec("jm:IsEp1Entry") return pathOf(e.__n):sub(1, 4) == "ep1/" end
for _, m in ipairs({ "ChangeEntryState", "SetEntryVisited", "TrackEntry", "UntrackEntry", "SetEntryTracked" }) do
    jm[m] = function() rec("MUTATE:" .. m) end
end

local handler = {}
function handler:IsPreGame() return SIM.pre end
Game = {}
function Game.GetPlayer() if SIM.hasPlayer then return {} end return nil end
function Game.GetTimeSystem() return { GetGameTimeStamp = function() return SIM.gameT end } end
function Game.GetSystemRequestsHandler() return handler end
function Game.GetJournalManager() return jm end

-- the redscript system: records every call as "Name(arg,arg)"
local system = {}
local function sysCall(name)
    system[name] = function(self, ...)
        local a = {}
        for i = 1, select("#", ...) do a[#a + 1] = tostring((select(i, ...))) end
        SIM.sysCalls[#SIM.sysCalls + 1] = name .. "(" .. table.concat(a, ",") .. ")"
        if SIM.sc.failOn == name then error(name .. " failed") end
    end
end
for _, m in ipairs({ "SetSettings", "SetCurrent", "SetCategory", "Commit", "WriteSaveSidecar" }) do sysCall(m) end
function system:TakeRefreshRequest()
    local r = SIM.refresh
    SIM.refresh = false
    return r
end
SIM.hasSystem = true
function Game.GetScriptableSystemsContainer()
    return { Get = function(_, name)
        SIM.lastSystemName = name
        if SIM.hasSystem and name == "CompletionTracker.CompletionSystem" then return system end
        return nil
    end }
end

-- the redscript SidecarStore service: holds the diagnostic ring (D43) the Lua side drains
SIM.hasStore = true
SIM.storeCalls = {}
SIM.rsDiag = {}
local store = {}
function store:SetDiagEnabled(v) SIM.storeCalls[#SIM.storeCalls + 1] = "SetDiagEnabled(" .. tostring(v) .. ")" end
function store:DiagTick() SIM.storeCalls[#SIM.storeCalls + 1] = "DiagTick" end
function store:TakeDiag()
    local t = table.concat(SIM.rsDiag, "\n")
    SIM.rsDiag = {}
    return t
end
function Game.GetScriptableServiceContainer()
    return { GetService = function(_, name)
        if SIM.hasStore and name == "CompletionTracker.SidecarStore" then return store end
        return nil
    end }
end

-- a Native Settings UI that records its calls and keeps the switch callbacks
SIM.nsCallbacks = {}
function SIM.installNativeSettings()
    local ns = {}
    local function r(name, ...)
        local a = {}
        for i = 1, select("#", ...) do
            local v = select(i, ...)
            if type(v) ~= "function" then a[#a + 1] = tostring(v) end
        end
        SIM.nsCalls[#SIM.nsCalls + 1] = name .. "(" .. table.concat(a, "|") .. ")"
    end
    function ns.addTab(...) r("addTab", ...) end
    function ns.addSubcategory(...) r("addSubcategory", ...) end
    function ns.pathExists() return false end
    function ns.addSwitch(path, label, desc, cur, def, cb)
        r("addSwitch", path, label, desc, cur, def)
        SIM.nsCallbacks[label] = cb
    end
    SIM.mods.nativeSettings = ns
end

-- frame loop: 20 fps; the game clock runs 8x once out of pre-game
function SIM.step()
    local dt = 0.05
    SIM.frame = SIM.frame + 1
    SIM.now = SIM.now + dt
    if not SIM.pre and not SIM.frozen then SIM.gameT = SIM.gameT + dt * 8 end
    if SIM.handlers.onUpdate then SIM.handlers.onUpdate(dt) end
end
function SIM.run(seconds) for _ = 1, math.floor(seconds / 0.05 + 0.5) do SIM.step() end end

SIM.build({
    { path = "quests/main_quest/q001_main", type = "MainQuest", state = "Active" },
    { path = "quests/main_quest/q002_main", type = "MainQuest", state = "Succeeded" },
    { path = "quests/side_quest/sq010_side", type = "SideQuest", state = "Succeeded" },
    { path = "quests/minor_quest/mq002_minor", type = "MinorQuest", state = "Inactive" },
    { path = "quests/street_stories/watson/lch/sts_wat_lch_01", type = "StreetStory", state = "Failed" },
    { path = "quests/minor_activities/watson/lch/ma_wat_lch_01", type = "Contract", state = "Succeeded" },
    { path = "quests/minor_quest/ma_wat_cp_01", type = "CyberPsycho", state = "Active" },
    { path = "ep1/quests/main_quest/q301_pl", type = "MainQuest", state = "Succeeded" },
    { path = "ep1/quests/main_quest/q302_pl", type = "MainQuest", state = "Active" },
})
-- The vanilla list (D15) of this simulated game: the paths above. A test that wants the shipped list puts it back with
-- SIM.useShippedVanilla() before init.lua loads; a test that adds a mod's quest just adds a path outside this set.
package.loaded["vanilla_quests"] = {}
for _, n in ipairs(SIM.all) do package.loaded["vanilla_quests"][pathOf(n)] = true end
function SIM.useShippedVanilla() package.loaded["vanilla_quests"] = nil end
"""


# CET 1.37 on 2.5 has no coroutine library (measured: probe v3 on a save, 5 Dec 2026, "attempt to index global
# 'coroutine' (a nil value)"), so the simulated game has none either.
CET_LIBS = "coroutine = nil"


def make_sim(tmp_path, monkeypatch, modules=(), after_prelude=""):
    """A lupa runtime with the prelude loaded and the mod folder on package.path; returns (lua, SIM)."""
    monkeypatch.chdir(tmp_path)
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("jit.off()")
    lua.execute(f'package.path = "{MOD.replace(os.sep, "/")}/?.lua;" .. package.path')
    lua.execute(PRELUDE)
    lua.execute(CET_LIBS)
    if after_prelude:
        lua.execute(after_prelude)
    return lua, lua.eval("SIM")


def lua_list(t):
    return [t[i] for i in range(1, len(t) + 1)]
