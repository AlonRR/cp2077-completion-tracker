-- journal_dump: a research probe, not the mod. Once a save is in play it dumps the quest journal (read-only calls only)
-- to journal_dump.tsv and journal_summary.txt in this folder, then writes journal_dump.done ("ok" or the error).
-- It changes no game state: no ChangeEntryState, no tracking, no visiting. It writes only into its own folder.

local PLAY_GAME_SECONDS = 30   -- game seconds that must pass out of pre-game before the save counts as in play
local FILES = { tsv = "journal_dump.tsv", summary = "journal_summary.txt", done = "journal_dump.done" }
local COLUMNS = { "id", "path", "type", "state", "ep1", "title", "err" }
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

local function describe(jm, entry)
    local row, errs = {}, {}
    local function try(label, fn)
        local ok, v = pcall(fn)
        if not ok then errs[#errs + 1] = label .. ": " .. tostring(v) return nil end
        return v
    end
    row.id = try("GetId", function() return entry:GetId() end)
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
            local key = s:match("^LocKey#(%d+)$")
            if key and Game.GetLocalizedTextByKey then return Game.GetLocalizedTextByKey(tonumber(key)) end
            return s
        end
        return tostring(s)
    end)
    row.title = title or ""
    row.err = table.concat(errs, " | ")
    return row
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
    local perBit = {}
    for _, b in ipairs(FILTER_BITS) do perBit[b] = #getQuests(jm, { [b] = true }) end
    table.sort(typeStateKeys)
    local s = {}
    s[#s + 1] = "total_rows: " .. #all
    for _, b in ipairs(FILTER_BITS) do s[#s + 1] = "filter " .. b .. ": " .. perBit[b] end
    for _, k in ipairs(typeStateKeys) do s[#s + 1] = "type_state " .. k .. ": " .. byTypeState[k] end
    s[#s + 1] = "game_version: " .. gameVersion()
    s[#s + 1] = string.format("elapsed_seconds: %.3f", os.clock() - started)
    write(FILES.tsv, table.concat(lines, "\n") .. "\n")
    write(FILES.summary, table.concat(s, "\n") .. "\n")
end

registerForEvent("onUpdate", function(dt)
    if Probe.ran or not inPlay() then return end
    Probe.ran = true
    local ok, err = pcall(run)
    -- the marker is written last
    pcall(write, FILES.done, ok and "ok" or ("error: " .. tostring(err)))
end)
