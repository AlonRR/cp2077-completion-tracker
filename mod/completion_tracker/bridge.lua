-- Bridge: hands the counts to the redscript side, which draws them and writes the save sidecar (docs/bridge.md).
-- Plain values only. Every call is wrapped in pcall; a missing system or a failing call is logged once, never per frame.
local Count = require("count")
local Diag = require("diag")
local M = {}

M.SYSTEM_NAME = "CompletionTracker.CompletionSystem"

-- percentage times ten as an integer (62.5 % is 625); -1 when the total is 0 (nothing to show)
local function pct10(done, total)
    if total == 0 then return -1 end
    return math.floor(done / total * 1000 + 0.5)
end

local function line(name, b)
    return { name = name, done = b.done, total = b.total, failed = b.failed, pct10 = pct10(b.done, b.total) }
end

-- the values to send, from count.count()'s result and the settings. Without "count Phantom Liberty in the total" the
-- overall figure leaves the ep1 category out; the ep1 line itself is unchanged.
function M.build(counted, settings)
    local o = counted.overall
    local done, total, failed = o.done, o.total, o.failed
    local ep1 = counted.categories.ep1
    if settings.count_phantom_liberty == false and ep1 then
        done, total, failed = done - ep1.done, total - ep1.total, failed - ep1.failed
    end
    local out = { overall = line("overall", { done = done, total = total, failed = failed }), categories = {} }
    for _, name in ipairs(Count.CATEGORIES) do
        out.categories[#out.categories + 1] = line(name, counted.categories[name] or { done = 0, total = 0, failed = 0 })
    end
    return out
end

function M.new(opts)
    opts = opts or {}
    local self = { log = opts.log or print, logged = {}, diag = opts.diag or Diag.new({ enabled = false }), rsOn = false }

    local function logOnce(msg)
        if self.logged[msg] then return end
        self.logged[msg] = true
        self.log("[CompletionTracker] " .. msg)
    end

    -- nil when the redscript side is not compiled in (or not up yet): looked up each time, never cached
    local function system()
        local ok, sys = pcall(function()
            return Game.GetScriptableSystemsContainer():Get(M.SYSTEM_NAME)
        end)
        self.diag:change("system", ok and sys ~= nil, (ok and sys ~= nil) and "CompletionSystem found"
            or ("CompletionSystem nil (ok=" .. tostring(ok) .. ")"))
        if ok and sys ~= nil then return sys end
        logOnce(M.SYSTEM_NAME .. " not found: the redscript side is not compiled in, so nothing is shown in game")
        return nil
    end

    local function call(sys, name, ...)
        local args = { ... }
        local n = select("#", ...)
        local ok, err = pcall(function() return sys[name](sys, unpack(args, 1, n)) end)
        local label = (name == "SetCategory") and (name .. " " .. tostring(args[1])) or name
        self.diag:log(label .. (ok and " ok" or (" failed: " .. tostring(err))))
        if not ok then
            logOnce(name .. " on " .. M.SYSTEM_NAME .. " failed: " .. tostring(err))
            return false
        end
        return true
    end

    -- SetMissions x one per category: the journal hashes of its open, finished and failed missions, comma-separated. A script side
    -- without the method, or a refused call, leaves the figures as they are: they never depend on the lists.
    local function pushMissions(sys, counted)
        local ok, method = pcall(function() return sys.SetMissions end)
        if not ok or method == nil then return end
        for _, name in ipairs(Count.CATEGORIES) do
            local m = counted.missions[name]
            if not call(sys, "SetMissions", name, table.concat(m.open, ","), table.concat(m.finished, ","),
                        table.concat(m.failed, ",")) then return end
        end
    end

    -- SetSettings, SetCurrent, SetCategory x one per category, SetMissions likewise, Commit. False (nothing more is sent) at the
    -- first failure, the mission lists excepted.
    function self:push(counted, settings)
        local sys = system()
        if sys == nil then self.diag:log("push skipped: no CompletionSystem") return false end
        local v = M.build(counted, settings)
        if not call(sys, "SetSettings", settings.show_in_journal ~= false, settings.show_on_load_screen ~= false,
                    settings.count_phantom_liberty ~= false, settings.count_mod_quests == true,
                    settings.count_vehicle_offers == true) then return false end
        local o = v.overall
        if not call(sys, "SetCurrent", o.done, o.total, o.failed, o.pct10) then return false end
        for _, c in ipairs(v.categories) do
            if not call(sys, "SetCategory", c.name, c.done, c.total, c.failed, c.pct10) then return false end
        end
        pushMissions(sys, counted)
        return call(sys, "Commit")
    end

    function self:writeSidecar()
        local sys = system()
        if sys == nil then return false end
        return call(sys, "WriteSaveSidecar")
    end

    -- true once after the redscript side asked for a fresh count (the journal screen opened)
    function self:takeRefreshRequest()
        local sys = system()
        if sys == nil then return false end
        local ok, r = pcall(function() return sys:TakeRefreshRequest() end)
        self.diag:poll(ok and r == true, os.clock())
        if not ok then
            logOnce("TakeRefreshRequest on " .. M.SYSTEM_NAME .. " failed: " .. tostring(r))
            return false
        end
        return r == true
    end

    -- D43: the redscript side keeps its own diagnostic lines in a ring on the SidecarStore service (it lives through the main
    -- menu, where the load screen runs); switch it on once found and move its lines into this log. Needs no save in play.
    function self:drainDiag()
        if not self.diag.on then return end
        local ok, store = pcall(function()
            return Game.GetScriptableServiceContainer():GetService("CompletionTracker.SidecarStore")
        end)
        local found = ok and store ~= nil
        self.diag:change("store", found, found and "SidecarStore found" or "SidecarStore nil")
        if not found then self.rsOn = false return end
        if not self.rsOn then
            self.rsOn = pcall(function() store:SetDiagEnabled(true) end)
        end
        -- once a second the redscript side adds its counters (SidecarStore.DiagTick: Load Game screen open only)
        local now = os.clock()
        if self.lastTick == nil or now - self.lastTick >= 1 then
            self.lastTick = now
            pcall(function() store:DiagTick() end)
        end
        local okT, text = pcall(function() return store:TakeDiag() end)
        if okT and type(text) == "string" and text ~= "" then
            for l in text:gmatch("[^\n]+") do self.diag:log("[rs] " .. l) end
        end
    end

    return self
end

return M
