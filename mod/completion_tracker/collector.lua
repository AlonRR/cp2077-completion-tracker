-- Collector: once a save is in play, walks the journal's quest folders ("quests" and "ep1/quests") and collects one
-- record per quest { hash, path, type, state, ep1 }. Read-only calls only (no ChangeEntryState, no tracking, no visiting).
-- The walk is a coroutine that yields after ENTRIES_PER_FRAME entries; update() runs once per frame and resumes it.
-- Only one walk runs at a time: a request during a walk is kept and becomes one more walk afterwards.
-- The approach is that of probe/journal_dump (v3): roots by GetEntryByString, else by walking up from GetQuests results.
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
                   t0 = nil, wasInPlay = false, co = nil, reasons = nil, pending = {}, inFrame = 0, logged = {} }

    local function logOnce(msg)
        if self.logged[msg] then return end
        self.logged[msg] = true
        self.log("[CompletionTracker] " .. msg)
    end

    local function tick()
        self.inFrame = self.inFrame + 1
        if self.inFrame >= M.ENTRIES_PER_FRAME then coroutine.yield() end
    end

    function self:inPlay()
        local okPre, pre = pcall(function() return Game.GetSystemRequestsHandler():IsPreGame() end)
        if not okPre or pre ~= false then self.t0 = nil return false end
        local okP, player = pcall(function() return Game.GetPlayer() end)
        if not okP or player == nil then return false end
        local okT, now = pcall(function() return Game.GetTimeSystem():GetGameTimeStamp() end)
        if not okT or type(now) ~= "number" then return false end
        if self.t0 == nil then self.t0 = now end
        return now - self.t0 >= M.PLAY_GAME_SECONDS
    end

    function self:busy() return self.co ~= nil end

    -- ask for a walk; asking while one runs (or before a save is in play) keeps the reason for the next one
    function self:request(reason)
        self.pending[reason or "request"] = true
    end

    local function pathOfChain(chain)
        local parts = {}
        for _, a in ipairs(chain) do parts[#parts + 1] = tostring(a:GetId()) end
        return table.concat(parts, "/")
    end

    -- the quest-folder roots { entry, path }: GetEntryByString first, else the ancestors of the GetQuests results
    local function findRoots(jm)
        local roots, seen = {}, {}
        for _, p in ipairs(M.ROOT_PATHS) do
            for _, cls in ipairs(M.ROOT_CLASSES) do
                local ok, e = pcall(function() return jm:GetEntryByString(p, cls) end)
                if ok and e ~= nil and pcall(function() return e:GetId() end) then
                    if not seen[p] then seen[p] = true roots[#roots + 1] = { entry = e, path = p } end
                    break
                end
            end
        end
        if #roots > 0 then return roots end
        local ctx = gameJournalRequestContext.new({ stateFilter = allStates() })
        local list = jm:GetQuests(ctx)
        for i = 1, (list and #list or 0) do
            local chain, e = {}, list[i]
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
                    if not seen[p] then seen[p] = true roots[#roots + 1] = { entry = a, path = p } end
                    break
                end
            end
            tick()
        end
        return roots
    end

    local function walk()
        local result = { records = {}, skipped = 0, errors = 0 }
        local jm = Game.GetJournalManager()
        local roots = findRoots(jm)
        if #roots == 0 then
            result.error = "no quests found: no journal quest folder could be read"
            return result
        end
        local filter = allStates()
        local stack, seen = {}, {}
        for i = #roots, 1, -1 do
            stack[#stack + 1] = { entry = roots[i].entry, path = roots[i].path, depth = 0 }
        end
        while #stack > 0 do
            local it = table.remove(stack)
            tick()
            local okC, class = pcall(className, it.entry)
            if not okC then
                result.errors = result.errors + 1
            elseif class == M.QUEST_CLASS then
                local row = { path = it.path }
                local ok = pcall(function()
                    local h = jm:GetEntryHash(it.entry)
                    row.hash = h
                    row.state = enumName(jm:GetEntryState(it.entry))
                    row.type = enumName(it.entry:GetType())
                    local okE, ep1 = pcall(function() return jm:IsEp1Entry(it.entry) end)
                    if okE and type(ep1) == "boolean" then row.ep1 = ep1 else row.ep1 = it.path:sub(1, 4) == "ep1/" end
                end)
                if not ok then
                    result.errors = result.errors + 1
                elseif row.state == "" or row.state == "Undefined" then
                    result.skipped = result.skipped + 1
                else
                    result.records[#result.records + 1] = row
                end
            elseif class:find("Folder", 1, true) and it.depth < M.MAX_DEPTH and not seen[it.path] then
                seen[it.path] = true
                local ok, kids = pcall(getChildren, jm, it.entry, filter)
                if not ok then
                    result.errors = result.errors + 1
                else
                    for j = #kids, 1, -1 do
                        local okId, id = pcall(function() return kids[j]:GetId() end)
                        if okId then
                            stack[#stack + 1] = { entry = kids[j], path = it.path .. "/" .. tostring(id), depth = it.depth + 1 }
                        else
                            result.errors = result.errors + 1
                        end
                    end
                end
            end
        end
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
        return result
    end

    local function finish(ok, result)
        local reasons = self.reasons
        self.co, self.reasons = nil, nil
        if not ok then result = { records = {}, error = tostring(result) } end
        result.reasons = reasons
        if result.error then logOnce(result.error) end
        self.onDone(result)
    end

    -- once per frame
    function self:update()
        if not self:inPlay() then
            if self.wasInPlay then
                self.wasInPlay = false
                self.co, self.reasons, self.pending = nil, nil, {}   -- the journal on screen is gone; drop the walk
            end
            return
        end
        if not self.wasInPlay then
            self.wasInPlay = true
            self.pending.session = true
        end
        if self.co == nil then
            if next(self.pending) == nil then return end
            self.reasons, self.pending = self.pending, {}
            self.co = coroutine.create(walk)
        end
        self.inFrame = 0
        local co = self.co
        local ok, res = coroutine.resume(co)
        if coroutine.status(co) == "dead" then finish(ok, res) end
    end

    return self
end

return M
