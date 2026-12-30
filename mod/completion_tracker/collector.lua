-- Collector: once a save is in play, walks the journal's quest folders ("quests" and "ep1/quests") and collects one
-- record per quest { hash, path, type, state, ep1 }. Read-only calls only (no ChangeEntryState, no tracking, no visiting).
-- The walk is a state machine (CET has no coroutine library): update() runs once per frame and takes at most
-- ENTRIES_PER_FRAME steps of it, one entry per step.
-- Only one walk runs at a time: a request during a walk is kept and becomes one more walk afterwards.
-- The approach is that of probe/journal_dump (v3): roots by GetEntryByString, else by walking up from GetQuests results.
local Diag = require("diag")
local M = {}

M.ENTRIES_PER_FRAME = 300
M.PLAY_GAME_SECONDS = 30       -- game seconds out of pre-game before a save counts as in play
M.MAX_DEPTH = 12
M.QUEST_CLASS = "gameJournalQuest"
M.ROOT_PATHS = { "quests", "ep1/quests" }
M.ROOT_CLASSES = { "gameJournalPrimaryFolderEntry", "gameJournalFolderEntry" }

local unpack = table.unpack or unpack
local FILTER_BITS = { "inactive", "active", "succeeded", "failed" }

local function enumName(v)
    if v == nil then return "" end
    if type(v) == "string" then return v end
    if type(v) == "table" and type(v.value) == "string" then return v.value end
    if EnumValueToString and EnumInt then
        local ok, name = pcall(function() return EnumValueToString("gameJournalEntryState", EnumInt(v)) end)
        if ok and type(name) == "string" and name ~= "" then return name end
    end
    return tostring(v)
end

local function className(entry)
    local v = entry:GetClassName()
    if type(v) == "string" then return v end
    if NameToString then
        local ok, n = pcall(NameToString, v)
        if ok and type(n) == "string" then return n end
    end
    if type(v) == "table" and type(v.value) == "string" then return v.value end
    return tostring(v)
end

local function pack(...) return { n = select("#", ...), ... } end

-- the Lua form of GetChildren(entry, filter, out) returns the array (or the array among its results)
local function getChildren(jm, entry, filter)
    local r = pack(jm:GetChildren(entry, filter))
    for i = 1, r.n do
        if type(r[i]) == "table" or type(r[i]) == "userdata" then
            local out = {}
            for j = 1, #r[i] do out[j] = r[i][j] end
            return out
        end
    end
    error("GetChildren returned no array", 0)
end

local function allStates()
    local f = {}
    for _, b in ipairs(FILTER_BITS) do f[b] = true end
    return gameJournalRequestStateFilter.new(f)
end

function M.new(opts)
    opts = opts or {}
    local self = { onDone = opts.onDone or function() end, log = opts.log or print,
                   t0 = nil, wasInPlay = false, job = nil, reasons = nil, pending = {}, inFrame = 0, logged = {},
                   diag = opts.diag or Diag.new({ enabled = false }) }

    local function logOnce(msg)
        if self.logged[msg] then return end
        self.logged[msg] = true
        self.log("[CompletionTracker] " .. msg)
    end

    -- why the save is not (yet) in play: logged whenever one of the inputs changes (D43)
    local function why(pre, player, now)
        self.diag:change("inputs", tostring(pre) .. "|" .. tostring(player),
            "waiting pre=" .. tostring(pre) .. " player=" .. tostring(player) .. " gameT=" .. tostring(now) ..
            " t0=" .. tostring(self.t0))
    end

    function self:inPlay()
        self.loaded = false
        local okPre, pre = pcall(function() return Game.GetSystemRequestsHandler():IsPreGame() end)
        if not okPre or pre ~= false then why(okPre and pre or "error", false) self.t0 = nil return false end
        local okP, player = pcall(function() return Game.GetPlayer() end)
        -- a load from the pause menu never passes through pre-game: a missing player (the loading screen) or a game
        -- clock that went backwards (an earlier save) also starts a new session (load test 9, 5 Dec 2026)
        if not okP or player == nil then why(false, false) self.t0 = nil return false end
        self.loaded = true   -- out of pre-game with a player: the journal exists, whatever the game clock does
        local okT, now = pcall(function() return Game.GetTimeSystem():GetGameTimeStamp() end)
        if not okT or type(now) ~= "number" then why(false, true, "unreadable") return false end
        if self.t0 ~= nil and now < self.t0 then
            self.diag:log("game clock went back (" .. tostring(self.t0) .. " -> " .. tostring(now) .. "): t0 reset")
            self.t0 = now
            return false
        end
        self.now = now
        if self.t0 == nil then self.t0 = now end
        why(false, true, now)
        return now - self.t0 >= M.PLAY_GAME_SECONDS
    end

    -- one line of state for the frame loop's heartbeat
    function self:describe()
        local n = 0
        for _ in pairs(self.pending) do n = n + 1 end
        return "wasInPlay=" .. tostring(self.wasInPlay) .. " job=" .. tostring(self.job ~= nil) .. " pending=" .. n ..
            " t0=" .. tostring(self.t0) .. " gameT=" .. tostring(self.now)
    end

    function self:busy() return self.job ~= nil end

    -- ask for a walk; asking while one runs (or before a save is in play) keeps the reason for the next one
    function self:request(reason)
        self.pending[reason or "request"] = true
        self.diag:log("count requested (" .. tostring(reason or "request") .. ")")
    end

    local function pathOfChain(chain)
        local parts = {}
        for _, a in ipairs(chain) do parts[#parts + 1] = tostring(a:GetId()) end
        return table.concat(parts, "/")
    end

    -- a walk as an explicit state machine. Phases: "ancestors" (only when GetEntryByString finds no root: one GetQuests
    -- result per step, walked up to its "quests" folder), then "walk" (one stack entry per step). step() returns true
    -- once job.result is complete.
    local function startWalk(job)
        for i = #job.roots, 1, -1 do
            job.stack[#job.stack + 1] = { entry = job.roots[i].entry, path = job.roots[i].path, depth = 0 }
        end
        job.phase = "walk"
    end

    -- the first root class under which GetEntryByString finds a usable entry for path p, or nil
    local function findRoot(jm, p)
        for _, cls in ipairs(M.ROOT_CLASSES) do
            local ok, e = pcall(function() return jm:GetEntryByString(p, cls) end)
            if ok and e ~= nil and pcall(function() return e:GetId() end) then return e end
        end
        return nil
    end

    local function newJob()
        local jm = Game.GetJournalManager()
        local job = { jm = jm, filter = allStates(), roots = {}, seenRoot = {}, stack = {}, seen = {},
                      result = { records = {}, skipped = 0, errors = 0 } }
        for _, p in ipairs(M.ROOT_PATHS) do
            local e = findRoot(jm, p)
            if e ~= nil and not job.seenRoot[p] then
                job.seenRoot[p] = true
                job.roots[#job.roots + 1] = { entry = e, path = p }
            end
        end
        if #job.roots > 0 then
            startWalk(job)
        else
            local list = jm:GetQuests(gameJournalRequestContext.new({ stateFilter = allStates() }))
            job.list, job.n, job.i, job.phase = list, (list and #list or 0), 0, "ancestors"
        end
        return job
    end

    local function ancestorsStep(job)
        job.i = job.i + 1
        local jm, chain, e = job.jm, {}, job.list[job.i]
        for _ = 1, 24 do
            local ok, parent = pcall(function() return jm:GetParentEntry(e) end)
            if not ok or parent == nil then break end
            table.insert(chain, 1, parent)
            e = parent
        end
        for k, a in ipairs(chain) do
            local okId, id = pcall(function() return a:GetId() end)
            if okId and tostring(id) == "quests" then
                local p = pathOfChain({ unpack(chain, 1, k) })
                if not job.seenRoot[p] then job.seenRoot[p] = true job.roots[#job.roots + 1] = { entry = a, path = p } end
                break
            end
        end
    end

    local function readQuestRow(jm, it)
        local row = { path = it.path }
        local ok = pcall(function()
            local h = jm:GetEntryHash(it.entry)
            row.hash = h
            row.state = enumName(jm:GetEntryState(it.entry))
            row.type = enumName(it.entry:GetType())
            -- when a main mission last changed, in game seconds: what endings.lua tells playthroughs apart by
            if it.path:find("quests/main_quest/", 1, true) then
                local okT, t = pcall(function() return jm:GetEntryTimestamp(it.entry):GetSeconds() end)
                if okT and type(t) == "number" then row.time = t end
            end
            local okE, ep1 = pcall(function() return jm:IsEp1Entry(it.entry) end)
            if okE and type(ep1) == "boolean" then row.ep1 = ep1 else row.ep1 = it.path:sub(1, 4) == "ep1/" end
        end)
        return ok, row
    end

    local function visitQuest(job, it)
        local result = job.result
        local ok, row = readQuestRow(job.jm, it)
        if not ok then
            result.errors = result.errors + 1
        elseif row.state == "" or row.state == "Undefined" then
            result.skipped = result.skipped + 1
        else
            result.records[#result.records + 1] = row
        end
    end

    local function pushChildren(job, it, kids)
        local result = job.result
        for j = #kids, 1, -1 do
            local okId, id = pcall(function() return kids[j]:GetId() end)
            if okId then
                job.stack[#job.stack + 1] = { entry = kids[j], path = it.path .. "/" .. tostring(id), depth = it.depth + 1 }
            else
                result.errors = result.errors + 1
            end
        end
    end

    local function visitFolder(job, it)
        job.seen[it.path] = true
        local ok, kids = pcall(getChildren, job.jm, it.entry, job.filter)
        if not ok then
            job.result.errors = job.result.errors + 1
        else
            pushChildren(job, it, kids)
        end
    end

    local function visit(job, it)
        local okC, class = pcall(className, it.entry)
        if not okC then
            job.result.errors = job.result.errors + 1
        elseif class == M.QUEST_CLASS then
            visitQuest(job, it)
        elseif class:find("Folder", 1, true) and it.depth < M.MAX_DEPTH and not job.seen[it.path] then
            visitFolder(job, it)
        end
    end

    local function complete(job)
        local result = job.result
        if #result.records == 0 then
            result.error = "no quests found: the journal returned no quest entries"
        end
        local dlc, source = false, "none"
        for _, r in ipairs(result.records) do
            if r.ep1 then dlc, source = true, "ep1_quests" break end
        end
        if not dlc then
            local ok, v = pcall(function() return IsEP1 and IsEP1() end)
            if ok and v == true then dlc, source = true, "IsEP1" end
        end
        result.dlc_installed, result.dlc_source = dlc, source
    end

    -- one unit of work; true once the walk has finished
    local function step(job)
        if job.phase == "ancestors" then
            if job.i < job.n then ancestorsStep(job) return false end
            if #job.roots == 0 then
                job.result.error = "no quests found: no journal quest folder could be read"
                return true
            end
            startWalk(job)
            return false
        end
        if #job.stack == 0 then complete(job) return true end
        visit(job, table.remove(job.stack))
        return false
    end

    local function finish(ok, result)
        local reasons = self.reasons
        self.job, self.reasons = nil, nil
        if not ok then result = { records = {}, error = tostring(result) } end
        result.reasons = reasons
        if result.error then logOnce(result.error) end
        self.diag:log("walk finished: " .. tostring(result.records and #result.records or 0) .. " records, skipped=" ..
            tostring(result.skipped) .. " errors=" .. tostring(result.errors) .. " steps=" .. tostring(self.steps) ..
            (result.error and (" error: " .. tostring(result.error)) or ""))
        self.onDone(result)
    end

    -- once per frame
    function self:update()
        local play = self:inPlay()
        if not play then
            if self.wasInPlay then
                self.wasInPlay = false
                self.diag:log("left play: the walk and the pending requests are dropped")
                self.job, self.reasons, self.pending = nil, nil, {}   -- the journal on screen is gone; drop the walk
                return
            end
            -- Load test 4: menus pause the game clock, so a player who goes straight into the journal never reaches the 30
            -- game seconds, and nothing was ever counted. The journal being open proves the journal is loaded: that request
            -- counts as soon as a player exists. So does a completed save: the game has just written the journal out, and in the
            -- ending missions the clock stands still for an hour or more, so saves made there had no figures (30 Dec 2026).
            -- The 30 s gate stays for the other counts (session, settings), which can fire while the journal is still filling.
            if not self.loaded then return end
            if self.job == nil then   -- a walk already running carries on; otherwise start one for the request
                local journal, save = self.pending.journal, self.pending.save
                if not (journal or save) then return end
                self.pending.journal, self.pending.save = nil, nil
                self.reasons = { journal = journal, save = save }
            end
        else
            if not self.wasInPlay then
                self.wasInPlay = true
                self.pending.session = true
                self.diag:log("in play (gameT " .. tostring(self.t0) .. " + " .. M.PLAY_GAME_SECONDS .. " s): count requested (session)")
            end
        end
        local fresh = self.job == nil
        if fresh then
            if self.reasons == nil then
                if next(self.pending) == nil then return end
                self.reasons, self.pending = self.pending, {}
            end
            self.steps = 0
            local rs = {}
            for k in pairs(self.reasons) do rs[#rs + 1] = k end
            table.sort(rs)
            self.diag:log("walk started (" .. table.concat(rs, ",") .. ")")
        end
        self.inFrame = 0
        local ok, res = pcall(function()
            if fresh then self.job = newJob() end
            local job = self.job
            while self.inFrame < M.ENTRIES_PER_FRAME do
                self.inFrame = self.inFrame + 1
                self.steps = (self.steps or 0) + 1
                if self.steps % 3000 == 0 then
                    self.diag:log("walk running: " .. self.steps .. " steps, phase " .. tostring(job.phase))
                end
                if step(job) then return job.result end
            end
            return nil
        end)
        if not ok then self.diag:log("walk raised: " .. tostring(res)) finish(false, res) elseif res ~= nil then finish(true, res) end
    end

    return self
end

return M
