-- journal_dump: a research probe, not the mod. Once a save is in play it dumps the quest journal (read-only calls only)
-- to journal_dump.tsv and journal_summary.txt in this folder, then writes journal_dump.done ("ok" or the error).
-- journal_tree.tsv is a walk of the journal tree (GetChildren, all four state bits) from the ancestors of every quest.
-- It changes no game state: no ChangeEntryState, no tracking, no visiting. It writes only into its own folder.

local PLAY_GAME_SECONDS = 30   -- game seconds that must pass out of pre-game before the save counts as in play
local FILES = { tsv = "journal_dump.tsv", tree = "journal_tree.tsv", summary = "journal_summary.txt", done = "journal_dump.done" }
local COLUMNS = { "id", "hash", "path", "type", "state", "ep1", "title", "err" }
local TREE_COLUMNS = { "depth", "hash", "id", "path", "class", "state", "type", "ep1", "err" }
local TREE_MAX_DEPTH = 6      -- levels below each starting entry
local TREE_ROW_CAP = 20000
local QUEST_CLASS = "gameJournalQuest"
local FILTER_BITS = { "inactive", "active", "succeeded", "failed" }

local Probe = { t0 = nil, ran = false }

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

-- the ancestors of every quest, each as { entry, depth, path }: roots first, then by depth
local function ancestorStarts(jm, quests)
    local starts, seen = {}, {}
    for _, q in ipairs(quests) do
        local chain, e = {}, q
        for _ = 1, 24 do
            local ok, parent = pcall(function() return jm:GetParentEntry(e) end)
            if not ok or parent == nil then break end
            table.insert(chain, 1, parent)
            e = parent
        end
        local path = ""
        for i, a in ipairs(chain) do
            local ok, id = pcall(function() return a:GetId() end)
            path = (i == 1 and "" or path .. "/") .. (ok and tostring(id) or "?")
            local okH, h = pcall(function() return jm:GetEntryHash(a) end)
            local key = (okH and tostring(h) or "") .. "|" .. path
            if not seen[key] then
                seen[key] = true
                starts[#starts + 1] = { entry = a, depth = i - 1, path = path }
            end
        end
    end
    table.sort(starts, function(x, y) return x.depth < y.depth end)   -- stable enough: ties keep no order guarantee
    return starts
end

-- writes tree rows into lines; returns stats
local function walkTree(jm, quests, lines)
    local filter = gameJournalRequestStateFilter.new({ inactive = true, active = true, succeeded = true, failed = true })
    local st = { rows = 0, classes = {}, classOrder = {}, questPaths = {}, questClassCount = 0, capHit = false,
                 ncpd = {}, ncpdOrder = {} }
    local best = {}   -- key -> most levels left it was walked with
    local function visit(entry, depth, path, left)
        if st.capHit then return end
        local row, errs = treeRow(jm, entry, depth, path)
        local key = row.hash .. "|" .. path
        if best[key] ~= nil and best[key] >= left then return end
        local fresh = best[key] == nil
        best[key] = left
        local children
        if left > 0 then
            local ok, v = pcall(getChildren, jm, entry, filter)
            if ok then children = v else errs[#errs + 1] = "GetChildren: " .. tostring(v) end
        end
        if fresh then
            if st.rows >= TREE_ROW_CAP then st.capHit = true return end
            row.err = table.concat(errs, " | ")
            local cells = {}
            for i, c in ipairs(TREE_COLUMNS) do cells[i] = cell(row[c]) end
            lines[#lines + 1] = table.concat(cells, "\t")
            st.rows = st.rows + 1
            if st.classes[row.class] == nil then st.classes[row.class] = 0 st.classOrder[#st.classOrder + 1] = row.class end
            st.classes[row.class] = st.classes[row.class] + 1
            if row.class == QUEST_CLASS then
                st.questClassCount = st.questClassCount + 1
                st.questPaths[path] = true
            end
            if path:sub(1, 23) == "quests/minor_activities" and row.class:find("Objective", 1, true) then
                if st.ncpd[row.state] == nil then st.ncpd[row.state] = 0 st.ncpdOrder[#st.ncpdOrder + 1] = row.state end
                st.ncpd[row.state] = st.ncpd[row.state] + 1
            end
        end
        for _, c in ipairs(children or {}) do
            local ok, id = pcall(function() return c:GetId() end)
            visit(c, depth + 1, path .. "/" .. (ok and tostring(id) or "?"), left - 1)
            if st.capHit then return end
        end
    end
    for _, a in ipairs(ancestorStarts(jm, quests)) do
        visit(a.entry, a.depth, a.path, TREE_MAX_DEPTH)
        if st.capHit then break end
    end
    return st
end

local function gameVersion()
    local ok, v = pcall(function() return GetVersion() end)
    return ok and tostring(v) or "unknown"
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
    end
    local treeLines = { table.concat(TREE_COLUMNS, "\t") }
    local okTree, tree = pcall(walkTree, jm, all, treeLines)
    local perBit = {}
    for _, b in ipairs(FILTER_BITS) do perBit[b] = #getQuests(jm, { [b] = true }) end
    table.sort(typeStateKeys)
    local s = {}
    s[#s + 1] = "total_rows: " .. #all
    for _, b in ipairs(FILTER_BITS) do s[#s + 1] = "filter " .. b .. ": " .. perBit[b] end
    for _, k in ipairs(typeStateKeys) do s[#s + 1] = "type_state " .. k .. ": " .. byTypeState[k] end
    if okTree then
        s[#s + 1] = "tree_rows_total: " .. tree.rows
        table.sort(tree.classOrder)
        for _, c in ipairs(tree.classOrder) do s[#s + 1] = "tree_class " .. c .. ": " .. tree.classes[c] end
        local missing = 0
        for _, entry in ipairs(all) do
            local p = fullPath(jm, entry)
            if not tree.questPaths[p] then missing = missing + 1 end
        end
        s[#s + 1] = "tree_quest_class_entries: " .. tree.questClassCount
        s[#s + 1] = "getquests_count: " .. #all
        s[#s + 1] = "getquests_missing_from_tree: " .. missing
        local extra = 0
        local listed = {}
        for _, entry in ipairs(all) do listed[fullPath(jm, entry)] = true end
        for p in pairs(tree.questPaths) do if not listed[p] then extra = extra + 1 end end
        s[#s + 1] = "tree_quest_class_not_in_getquests: " .. extra
        table.sort(tree.ncpdOrder)
        for _, st in ipairs(tree.ncpdOrder) do s[#s + 1] = "minor_activities_objective_state " .. st .. ": " .. tree.ncpd[st] end
        s[#s + 1] = "tree_cap_hit: " .. tostring(tree.capHit)
    else
        s[#s + 1] = "tree_error: " .. tostring(tree)
    end
    s[#s + 1] = "game_version: " .. gameVersion()
    s[#s + 1] = string.format("elapsed_seconds: %.3f", os.clock() - started)
    write(FILES.tsv, table.concat(lines, "\n") .. "\n")
    write(FILES.tree, table.concat(treeLines, "\n") .. "\n")
    write(FILES.summary, table.concat(s, "\n") .. "\n")
end

registerForEvent("onUpdate", function(dt)
    if Probe.ran or not inPlay() then return end
    Probe.ran = true
    local ok, err = pcall(run)
    -- the marker is written last
    pcall(write, FILES.done, ok and "ok" or ("error: " .. tostring(err)))
end)
