-- journal_dump: a research probe, not the mod. Once a save is in play it dumps the quest journal (read-only calls only)
-- to journal_dump.tsv and journal_summary.txt in this folder, then writes journal_dump.done ("ok" or the error).
-- journal_tree.tsv is a walk of the quest folders of the journal tree ("quests" and "ep1/quests"; GetChildren, all four
-- state bits), at most ENTRIES_PER_FRAME entries per frame. Map pins and codex links are counted, not listed.
-- It changes no game state: no ChangeEntryState, no tracking, no visiting. It writes only into its own folder.

local PLAY_GAME_SECONDS = 30   -- game seconds that must pass out of pre-game before the save counts as in play
local FILES = { tsv = "journal_dump.tsv", tree = "journal_tree.tsv", summary = "journal_summary.txt", done = "journal_dump.done" }
local COLUMNS = { "id", "hash", "path", "type", "state", "ep1", "title", "err" }
local TREE_COLUMNS = { "depth", "hash", "id", "path", "class", "state", "type", "ep1", "err" }
local TREE_MAX_DEPTH = 6      -- levels below each starting entry
local TREE_ROW_CAP = 50000
local ENTRIES_PER_FRAME = 300   -- journal entries handled per onUpdate; the walk is spread over frames
local QUEST_CLASS = "gameJournalQuest"
local FILTER_BITS = { "inactive", "active", "succeeded", "failed" }

local Probe = { t0 = nil, co = nil, finished = false, inFrame = 0, maxFrame = 0, frames = 0 }

-- called once per entry handled; ends the frame's share of work when the limit is reached
local function tick()
    Probe.inFrame = Probe.inFrame + 1
    if Probe.inFrame > Probe.maxFrame then Probe.maxFrame = Probe.inFrame end
    if Probe.inFrame >= ENTRIES_PER_FRAME then coroutine.yield() end
end

local function inPlay()
    local okPre, pre = pcall(function() return Game.GetSystemRequestsHandler():IsPreGame() end)
    if not okPre or pre ~= false then Probe.t0 = nil return false end
    local okP, player = pcall(function() return Game.GetPlayer() end)
    if not okP or player == nil then return false end
    local okT, now = pcall(function() return Game.GetTimeSystem():GetGameTimeStamp() end)
    if not okT or type(now) ~= "number" then return false end
    if Probe.t0 == nil then Probe.t0 = now end
    return now - Probe.t0 >= PLAY_GAME_SECONDS
end

local function write(name, text)
    local f, err = io.open(name, "w")
    if not f then error("cannot write " .. name .. ": " .. tostring(err)) end
    f:write(text)
    f:close()
end

-- one TSV cell: no tabs or line breaks
local function cell(v)
    return (tostring(v == nil and "" or v):gsub("[\t\r\n]", " "))
end

-- an enum value as its name: a string, a table with .value, or a CET enum through EnumValueToString
local function enumName(enumType, v)
    if v == nil then return "" end
    if type(v) == "string" then return v end
    if type(v) == "table" and type(v.value) == "string" then return v.value end
    if EnumValueToString and EnumInt then
        local ok, name = pcall(function() return EnumValueToString(enumType, EnumInt(v)) end)
        if ok and type(name) == "string" and name ~= "" then return name end
    end
    return tostring(v)
end

local function makeContext(bits)
    local f = {}
    for _, b in ipairs(FILTER_BITS) do f[b] = bits[b] == true end
    return gameJournalRequestContext.new({ stateFilter = gameJournalRequestStateFilter.new(f) })
end

local function getQuests(jm, bits)
    local list = jm:GetQuests(makeContext(bits))
    local out = {}
    if list ~= nil then for i = 1, #list do out[#out + 1] = list[i] end end
    return out
end

local function fullPath(jm, entry)
    local parts, e, depth = {}, entry, 0
    while e ~= nil and depth < 24 do
        local ok, id = pcall(function() return e:GetId() end)
        if not ok then return "" end
        table.insert(parts, 1, tostring(id))
        local okP, parent = pcall(function() return jm:GetParentEntry(e) end)
        if not okP then return "" end
        e = parent
        depth = depth + 1
    end
    return table.concat(parts, "/")
end

-- "LocKey#123" to text: the CET global first, then Game.GetLocalizedTextByKey with a CName; both errors kept
local function localise(key)
    local errs = {}
    local function attempt(label, fn)
        local ok, v = pcall(fn)
        if ok and type(v) == "string" and v ~= "" then return v end
        errs[#errs + 1] = label .. ": " .. (ok and "empty result" or tostring(v))
    end
    local text = attempt("GetLocalizedText", function() return GetLocalizedText(key) end)
        or attempt("GetLocalizedTextByKey", function() return Game.GetLocalizedTextByKey(CName.new(key)) end)
    if text then return text end
    error(table.concat(errs, "; "), 0)
end

local function describe(jm, entry)
    local row, errs = {}, {}
    local function try(label, fn)
        local ok, v = pcall(fn)
        if not ok then errs[#errs + 1] = label .. ": " .. tostring(v) return nil end
        return v
    end
    row.id = try("GetId", function() return entry:GetId() end)
    local h = try("GetEntryHash", function() return jm:GetEntryHash(entry) end)
    row.hash = h == nil and "" or tostring(h)
    row.path = try("path", function() return fullPath(jm, entry) end) or ""
    local t = try("GetType", function() return entry:GetType() end)
    if t == nil then t = try("GetQuestType", function() return jm:GetQuestType(entry) end) end
    row.type = enumName("gameJournalQuestType", t)
    row.state = enumName("gameJournalEntryState", try("GetEntryState", function() return jm:GetEntryState(entry) end))
    local ep1 = try("IsEp1Entry", function() return jm:IsEp1Entry(entry) end)
    row.ep1 = ep1 == nil and "?" or tostring(ep1)
    local title = try("GetTitle", function()
        local s = entry:GetTitle(jm)
        if type(s) == "string" then
            if s:match("^LocKey#%d+$") then return localise(s) end
            return s
        end
        return tostring(s)
    end)
    row.title = title or ""
    row.err = table.concat(errs, " | ")
    return row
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
        if type(r[i]) == "table" then
            local out = {}
            for j = 1, #r[i] do out[j] = r[i][j] end
            return out
        end
    end
    error("GetChildren returned no array", 0)
end

local function treeRow(jm, entry, depth, path)
    local row, errs = { depth = depth, path = path }, {}
    local function try(label, fn)
        local ok, v = pcall(fn)
        if not ok then errs[#errs + 1] = label .. ": " .. tostring(v) return nil end
        return v
    end
    row.id = try("GetId", function() return entry:GetId() end)
    local h = try("GetEntryHash", function() return jm:GetEntryHash(entry) end)
    row.hash = h == nil and "" or tostring(h)
    row.class = try("GetClassName", function() return className(entry) end) or ""
    row.state = enumName("gameJournalEntryState", try("GetEntryState", function() return jm:GetEntryState(entry) end))
    if row.class == QUEST_CLASS then
        row.type = enumName("gameJournalQuestType", try("GetType", function() return entry:GetType() end))
    else
        row.type = ""
    end
    local ep1 = try("IsEp1Entry", function() return jm:IsEp1Entry(entry) end)
    row.ep1 = ep1 == nil and "?" or tostring(ep1)
    return row, errs
end

-- the quest-folder roots to walk, each { entry, depth, path, via = { ... } }. Found two ways, both recorded:
-- walking up from every GetQuests result (the first ancestor whose id is "quests": "quests" or "ep1/quests"), and
-- GetEntryByString(path, className). Nothing outside the quest folders (contacts, codex, onscreens) is ever a start.
local ROOT_PATHS = { "quests", "ep1/quests" }
local ROOT_CLASSES = { "gameJournalPrimaryFolderEntry", "gameJournalFolderEntry" }   -- the real class is not known

local function findStarts(jm, quests, info)
    local starts, byKey = {}, {}
    local function add(entry, depth, path, via)
        local okH, h = pcall(function() return jm:GetEntryHash(entry) end)
        local key = (okH and tostring(h) or "") .. "|" .. path
        local s = byKey[key]
        if s then
            for _, v in ipairs(s.via) do if v == via then return end end
            s.via[#s.via + 1] = via
            return
        end
        s = { entry = entry, depth = depth, path = path, via = { via } }
        byKey[key] = s
        starts[#starts + 1] = s
    end
    info.noRoot = 0
    for _, q in ipairs(quests) do
        local chain, e = {}, q
        for _ = 1, 24 do
            local ok, parent = pcall(function() return jm:GetParentEntry(e) end)
            if not ok or parent == nil then break end
            table.insert(chain, 1, parent)
            e = parent
        end
        local path, found = "", false
        for i, a in ipairs(chain) do
            local ok, id = pcall(function() return a:GetId() end)
            id = ok and tostring(id) or "?"
            path = (i == 1) and id or (path .. "/" .. id)
            if id == "quests" then add(a, i - 1, path, "ancestors") found = true break end
        end
        if not found then info.noRoot = info.noRoot + 1 end
        tick()
    end
    info.byString = {}
    for _, p in ipairs(ROOT_PATHS) do
        for _, cls in ipairs(ROOT_CLASSES) do
            local ok, e = pcall(function() return jm:GetEntryByString(p, cls) end)
            local result
            if not ok then
                result = "error " .. (tostring(e):gsub(":", " -"))   -- no colon: one "key: value" per summary line
            elseif e == nil or not pcall(function() return e:GetId() end) then
                result = "null"
            else
                result = "found"
                local _, slashes = p:gsub("/", "")
                add(e, slashes, p, "GetEntryByString")
            end
            info.byString[#info.byString + 1] = { path = p, class = cls, result = result }
            if result == "found" then break end
        end
    end
    return starts
end

local SKIP_CLASSES = { gameJournalQuestMapPin = true, gameJournalQuestCodexLink = true,
                       gameJournalQuestPointOfInterestMapPin = true }

local function counter()
    return { n = {}, order = {} }
end
local function bump(c, k)
    if c.n[k] == nil then c.n[k] = 0 c.order[#c.order + 1] = k end
    c.n[k] = c.n[k] + 1
end

-- the folder a quest sits in: "quests/main_quest" or "ep1/quests/main_quest"
local function topFolder(path)
    local comps = {}
    for c in path:gmatch("[^/]+") do comps[#comps + 1] = c end
    local idx = (comps[1] == "ep1") and 3 or 2
    if #comps <= idx then idx = #comps - 1 end
    return table.concat(comps, "/", 1, math.max(idx, 1))
end

-- an iterative depth-first walk from the starts; calls tick() once per entry looked at, so the caller can spread it over frames
local function walkTree(jm, starts, lines)
    local filter = gameJournalRequestStateFilter.new({ inactive = true, active = true, succeeded = true, failed = true })
    local st = { rows = 0, classes = counter(), questPaths = {}, questClassCount = 0, capHit = false,
                 ncpd = counter(), ep1obj = counter(), skipped = counter(), skippedTotal = 0,
                 folders = counter(), types = counter() }
    local seen, stack = {}, {}
    for i = #starts, 1, -1 do
        local s = starts[i]
        stack[#stack + 1] = { entry = s.entry, depth = s.depth, path = s.path, left = TREE_MAX_DEPTH }
    end
    while #stack > 0 and not st.capHit do
        local it = table.remove(stack)
        local row, errs = treeRow(jm, it.entry, it.depth, it.path)
        local key = row.hash .. "|" .. it.path
        if not seen[key] then
            seen[key] = true
            if SKIP_CLASSES[row.class] then
                bump(st.skipped, row.class)
                st.skippedTotal = st.skippedTotal + 1
            elseif st.rows >= TREE_ROW_CAP then
                st.capHit = true
            else
                if it.left > 0 then
                    local ok, v = pcall(getChildren, jm, it.entry, filter)
                    if ok then
                        for j = #v, 1, -1 do
                            local c = v[j]
                            local okId, id = pcall(function() return c:GetId() end)
                            stack[#stack + 1] = { entry = c, depth = it.depth + 1,
                                                  path = it.path .. "/" .. (okId and tostring(id) or "?"), left = it.left - 1 }
                        end
                    else
                        errs[#errs + 1] = "GetChildren: " .. tostring(v)
                    end
                end
                row.err = table.concat(errs, " | ")
                local cells = {}
                for i, c in ipairs(TREE_COLUMNS) do cells[i] = cell(row[c]) end
                lines[#lines + 1] = table.concat(cells, "\t")
                st.rows = st.rows + 1
                bump(st.classes, row.class)
                if row.class == QUEST_CLASS then
                    st.questClassCount = st.questClassCount + 1
                    st.questPaths[it.path] = true
                    bump(st.folders, topFolder(it.path))
                    bump(st.types, row.type)
                end
                if row.class:find("Objective", 1, true) then
                    if it.path:sub(1, 23) == "quests/minor_activities" then bump(st.ncpd, row.state) end
                    if it.path:sub(1, 4) == "ep1/" then bump(st.ep1obj, row.state) end
                end
            end
        end
        tick()
    end
    return st
end

local function gameVersion()
    local ok, v = pcall(function() return GetVersion() end)
    return ok and tostring(v) or "unknown"
end

local function sortedLines(s, prefix, c)
    local keys = {}
    for _, k in ipairs(c.order) do keys[#keys + 1] = k end
    table.sort(keys)
    for _, k in ipairs(keys) do s[#s + 1] = prefix .. k .. ": " .. c.n[k] end
end

local function run()
    local started = os.clock()
    local jm = Game.GetJournalManager()
    local lines = { table.concat(COLUMNS, "\t") }
    local byTypeState, typeStateKeys = {}, {}
    local all = getQuests(jm, { inactive = true, active = true, succeeded = true, failed = true })
    for _, entry in ipairs(all) do
        local row = describe(jm, entry)
        local cells = {}
        for i, c in ipairs(COLUMNS) do cells[i] = cell(row[c]) end
        lines[#lines + 1] = table.concat(cells, "\t")
        local key = row.type .. " " .. row.state
        if not byTypeState[key] then byTypeState[key] = 0 typeStateKeys[#typeStateKeys + 1] = key end
        byTypeState[key] = byTypeState[key] + 1
        tick()
    end
    local treeLines = { table.concat(TREE_COLUMNS, "\t") }
    local info = { byString = {}, noRoot = 0 }
    local starts
    local okStarts, errStarts = pcall(function() starts = findStarts(jm, all, info) end)
    local okTree, tree = false, errStarts
    if okStarts then okTree, tree = pcall(walkTree, jm, starts, treeLines) end
    local perBit = {}
    for _, b in ipairs(FILTER_BITS) do perBit[b] = #getQuests(jm, { [b] = true }) end
    table.sort(typeStateKeys)
    local s = {}
    s[#s + 1] = "total_rows: " .. #all
    for _, b in ipairs(FILTER_BITS) do s[#s + 1] = "filter " .. b .. ": " .. perBit[b] end
    for _, k in ipairs(typeStateKeys) do s[#s + 1] = "type_state " .. k .. ": " .. byTypeState[k] end
    if okStarts then
        for _, st in ipairs(starts) do s[#s + 1] = "start_root " .. st.path .. ": " .. table.concat(st.via, ",") end
        s[#s + 1] = "quests_without_quest_root: " .. info.noRoot
        for _, r in ipairs(info.byString) do
            s[#s + 1] = "getentrybystring " .. r.path .. " " .. r.class .. ": " .. cell(r.result)
        end
    end
    if okTree then
        s[#s + 1] = "tree_rows_total: " .. tree.rows
        sortedLines(s, "tree_class ", tree.classes)
        sortedLines(s, "tree_skipped_class ", tree.skipped)
        s[#s + 1] = "tree_skipped_total: " .. tree.skippedTotal
        local missing = 0
        local listed = {}
        for _, entry in ipairs(all) do
            local p = fullPath(jm, entry)
            listed[p] = true
            if not tree.questPaths[p] then missing = missing + 1 end
            tick()
        end
        s[#s + 1] = "tree_quest_class_entries: " .. tree.questClassCount
        s[#s + 1] = "getquests_count: " .. #all
        s[#s + 1] = "getquests_missing_from_tree: " .. missing
        local extra = 0
        for p in pairs(tree.questPaths) do if not listed[p] then extra = extra + 1 end end
        s[#s + 1] = "tree_quest_class_not_in_getquests: " .. extra
        sortedLines(s, "quests_in ", tree.folders)
        sortedLines(s, "quests_of_type ", tree.types)
        sortedLines(s, "minor_activities_objective_state ", tree.ncpd)
        sortedLines(s, "ep1_objective_state ", tree.ep1obj)
        s[#s + 1] = "tree_cap_hit: " .. tostring(tree.capHit)
    else
        s[#s + 1] = "tree_error: " .. tostring(tree)
    end
    s[#s + 1] = "game_version: " .. gameVersion()
    s[#s + 1] = "entries_per_frame_limit: " .. ENTRIES_PER_FRAME
    s[#s + 1] = "frames_used: " .. Probe.frames
    s[#s + 1] = "max_entries_per_frame: " .. Probe.maxFrame
    s[#s + 1] = string.format("elapsed_seconds: %.3f", os.clock() - started)
    write(FILES.tsv, table.concat(lines, "\n") .. "\n")
    write(FILES.tree, table.concat(treeLines, "\n") .. "\n")
    write(FILES.summary, table.concat(s, "\n") .. "\n")
end

-- the work runs as a coroutine: tick() yields after ENTRIES_PER_FRAME entries, the next onUpdate resumes it.
-- Output files and the done marker are written only when the whole run has finished.
registerForEvent("onUpdate", function(dt)
    if Probe.finished then return end
    if Probe.co == nil then
        if not inPlay() then return end
        Probe.co = coroutine.create(run)
    end
    Probe.inFrame = 0
    Probe.frames = Probe.frames + 1
    local ok, err = coroutine.resume(Probe.co)
    if coroutine.status(Probe.co) == "dead" then
        Probe.finished = true
        -- the marker is written last
        pcall(write, FILES.done, ok and "ok" or ("error: " .. tostring(err)))
    end
end)
