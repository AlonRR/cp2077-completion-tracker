-- Counting core: pure Lua, no Game calls (LuaJIT 2.1 / Lua 5.1 compatible). Rules are explained in docs/counting.md.
local M = {}

-- ONE ordered table: the first row whose pattern matches the journal path wins. To correct a rule, edit one line.
-- Exclusions are matched against the path with a leading "ep1/" stripped. basis: "measured" (probe-run-1) or
-- "inferred" (not yet seen on a save).
M.RULES = {
    { pattern = "^quests/game_version_tracking/", exclude = true, basis = "measured" },
    { pattern = "^quests/templates/",             exclude = true, basis = "measured" },
    { pattern = "generic_sts_quest",              exclude = true, basis = "measured" },
    { pattern = "^quests/meta/",                  exclude = true, basis = "inferred" }, -- containers; see docs/counting.md
    { pattern = "^quests/street_stories/.*_reward$", exclude = true, basis = "inferred" }, -- per-district (and PL) reward entry
    { pattern = "^quests/sandbox_activities/courier_test$", exclude = true, basis = "inferred" }, -- PL test entry
    { pattern = "^quests/street_stories/e3_vm_hack_v2/", exclude = true, basis = "inferred" }, -- dev leftover
    { pattern = "^ep1/",             category = "ep1",         ep1_flag = true, basis = "measured" },
    { pattern = "^quests/main_quest/",                 category = "main",        basis = "measured" },
    { pattern = "^quests/side_quest/sq032_tapeworm$",  category = "main",        basis = "decided" }, -- D20 (a): typed MainQuest
    { pattern = "^quests/side_quest/",                 category = "side",        basis = "measured" },
    { pattern = "^quests/minor_quest/mq",              category = "side",        basis = "measured" },
    { pattern = "^quests/minor_quest/ma_",             category = "cyberpsycho", basis = "measured" },
    { pattern = "^quests/street_stories/.+/sts_",   category = "gigs",        basis = "measured" },
    { pattern = "^quests/minor_activities/",           category = "ncpd",        basis = "measured" },
    { pattern = "^quests/minor_quest/mws_",            category = "other",       basis = "inferred" },
    { pattern = "^quests/minor_quest/ue_",             category = "other",       basis = "inferred" },
    { pattern = "^quests/minor_quest/",                category = "side",        basis = "inferred" }, -- MinorQuest-typed rest
    { pattern = "^quests/vehicle_metaquest",           category = "other",       basis = "inferred" },
    { pattern = "^quests/apartment",                   category = "other",       basis = "inferred" },
}

-- "mods" is last: the redscript side and the bridge read the others by position.
M.CATEGORIES = { "main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other", "mods" }

-- The 36 vehicle-offer quests (D13): left out unless opts.count_vehicle_offers, then counted under "other" (the rule below).
M.VEHICLE_OFFERS = "^quests/vehicle_metaquest"

-- Unit per category: "quest" or "objective". Objective mode needs opts.objectives = { {parent_hash, state}, ... }.
-- NCPD: probe v2 showed hustles are quests (46) under <district>/<sub>/, so "quest".
M.DEFAULT_UNITS = { ncpd = "quest" }

-- Quests of which one character can only ever play one: each group counts as a single quest, the one that got furthest.
-- D120 (a): the openings of the three life paths.
M.ONE_OF = {
    {
        "quests/main_quest/prologue/q000_corpo",
        "quests/main_quest/prologue/q000_nomad",
        "quests/main_quest/prologue/q000_street_kid",
    },
}

-- The endings and their epilogues. The game takes them back after the credits (docs/counting.md), and one route is all a
-- playthrough needs, so they count as one mission, "finish an ending", unless opts.count_each_ending is on (D119).
M.ENDINGS = {
    "quests/main_quest/act_01/q113_corpo",
    "quests/main_quest/act_01/q113_rescuing_hanako",
    "quests/main_quest/act_01/q114_01_nomad_initiation",
    "quests/main_quest/act_01/q114_02_maglev_line_assault",
    "quests/main_quest/act_01/q114_03_attack_on_arasaka_tower",
    "quests/main_quest/act_01/q115_afterlife",
    "quests/main_quest/act_01/q115_rogues_last_flight",
    "quests/main_quest/act_01/q116_cyberspace",
    "quests/main_quest/epilogues/q201_heir",
    "quests/main_quest/epilogues/q202_nomads",
    "quests/main_quest/epilogues/q203_legend",
    "quests/main_quest/epilogues/q204_reborn",
}
M.EPILOGUES = {
    ["quests/main_quest/epilogues/q201_heir"] = true,
    ["quests/main_quest/epilogues/q202_nomads"] = true,
    ["quests/main_quest/epilogues/q203_legend"] = true,
    ["quests/main_quest/epilogues/q204_reborn"] = true,
}
-- Finished before any ending can start; when each was finished tells one playthrough from another (endings.lua).
M.ENDING_MARKS = {
    "quests/main_quest/prologue/q001_02_dex",
    "quests/main_quest/act_01/q101_resurrection",
    "quests/main_quest/act_01/q110_03_cyberspace",
    "quests/main_quest/act_01/q112_04_hideout",
}

-- Nocturne Op55N1, the quest every ending starts from: it names the one ending mission in the lists (D114 (a)). It is a
-- container and is never counted itself; the game reopens it after the credits.
M.ENDING_NAME = "quests/meta/02_sickness"

local DONE = { Succeeded = true, Failed = true }
-- the mission list a state goes to; any other state is "not found yet", which is only ever a number (D110 (a))
local LIST = { Active = "open", Succeeded = "finished", Failed = "failed" }

-- Order: the container exclusions; the vehicle offers (their switch); a path outside opts.vanilla is a mod's (D15), when a
-- vanilla set is given; then the category rules. Paths are compared without the leading "/".
local function classify(path, ep1, opts)
    path = path:gsub("^/+", "") -- the journal tree writes paths with a leading "/"
    local stripped = path:gsub("^ep1/", "")
    for _, r in ipairs(M.RULES) do
        if r.exclude and stripped:find(r.pattern) then return nil, true end
    end
    if not opts.count_vehicle_offers and stripped:find(M.VEHICLE_OFFERS) then return nil, true end
    if opts.vanilla and not opts.vanilla[path] then return "mods", false end
    for _, r in ipairs(M.RULES) do
        if not r.exclude and (path:find(r.pattern) or (r.ep1_flag and ep1)) then return r.category, false end
    end
    return "other", false, true -- unknown path
end

-- exported for the build-time class table of the D9 (b) plugin (tracker/quest_classes.py); not used in game
M.classify = classify

local function pct(done, total)
    if total == 0 then return nil end
    return math.floor(done / total * 1000 + 0.5) / 10
end

local function bucket() return { done = 0, total = 0, failed = 0 } end

local function add(b, state)
    b.total = b.total + 1
    if DONE[state] then b.done = b.done + 1 end
    if state == "Failed" then b.failed = b.failed + 1 end
end

local function barePath(r) return ((r.path or ""):gsub("^/+", "")) end

-- the records left out because another one of their M.ONE_OF group stands for it (the first, when none was met)
local function standIns(records)
    local groupOf, best, skip = {}, {}, {}
    for g, paths in ipairs(M.ONE_OF) do
        for _, p in ipairs(paths) do groupOf[p] = g end
    end
    local function rank(r) return DONE[r.state] and 2 or r.state == "Active" and 1 or 0 end
    for _, r in ipairs(records) do
        local g = groupOf[barePath(r)]
        if g and not best[g] then
            best[g] = r
        elseif g and rank(r) > rank(best[g]) then
            skip[best[g]], best[g] = true, r
        elseif g then
            skip[r] = true
        end
    end
    return skip
end

local function isEnding(path)
    for _, p in ipairs(M.ENDINGS) do
        if p == path then return true end
    end
    return false
end

-- The twelve as one: its state and the record that stands for it in the list (nil when only the item tells), or nil when the
-- records hold no ending. opts.endings_seen: paths the mod saw finished; opts.ending_item: the item an ending leaves is there.
local function oneEnding(endings, opts)
    if #endings == 0 then return nil end
    local met, finished = nil, nil   -- opts.endings_seen is left out: a save from before the ending keeps its figures (D124 (b))
    for _, r in ipairs(endings) do
        if M.EPILOGUES[barePath(r)] and DONE[r.state] then finished = finished or r end
        if LIST[r.state] then met = met or r end
    end
    if finished then return "Succeeded", finished end
    if met then return "Active", met end   -- the item comes before the ending is over, so it tells nothing here
    return opts.ending_item and "Succeeded" or "Inactive", nil
end

-- the ending mission's state and row with M.ENDING_NAME's row in its place, once the player has met that quest
local function named(records, state, row)
    if not state then return nil end
    for _, r in ipairs(records) do
        if barePath(r) == M.ENDING_NAME and LIST[r.state] then return state == "Inactive" and "Active" or state, r end
    end
    return state, row
end

function M.count(records, opts)
    opts = opts or {}
    local units = {}
    for k, v in pairs(M.DEFAULT_UNITS) do units[k] = v end
    for k, v in pairs(opts.units or {}) do units[k] = v end
    local inTotal = function(c) return c ~= "mods" or opts.count_mod_quests == true end

    local cats, overall, unclassified = {}, bucket(), {}
    for _, n in ipairs(M.CATEGORIES) do cats[n] = bucket() end
    local missions = {} -- per category, the hashes of the counted quests the player has met, in journal order
    for _, n in ipairs(M.CATEGORIES) do missions[n] = { open = {}, finished = {}, failed = {} } end
    local catOf = {} -- hash -> category, for objective mode

    local skip, endings = standIns(records or {}), {}
    local function countRecord(r)
        if skip[r] then return end
        local path = barePath(r)
        local state = r.state
        if isEnding(path) then
            if not opts.count_each_ending then endings[#endings + 1] = r return end
            if (opts.endings_seen or {})[path] and not DONE[state] then state = "Succeeded" end
        end
        local c, excluded, unknown = classify(path, r.ep1, opts)
        local dlcOff = not opts.dlc_installed and (c == "ep1" or (c == "mods" and r.ep1))
        if excluded or dlcOff then return end
        if unknown then unclassified[#unclassified + 1] = path end
        catOf[r.hash] = c
        if units[c] == "objective" then return end
        add(cats[c], state)
        if inTotal(c) then add(overall, state) end
        local list = LIST[state]
        if list then table.insert(missions[c][list], r.hash) end
    end
    for _, r in ipairs(records or {}) do countRecord(r) end
    local endState, endRow = named(records, oneEnding(endings, opts))
    if endState then
        add(cats.main, endState)
        add(overall, endState)
        if endRow and LIST[endState] then table.insert(missions.main[LIST[endState]], endRow.hash) end
    end

    for _, o in ipairs(opts.objectives or {}) do
        local c = catOf[o.parent_hash]
        if c and units[c] == "objective" then
            add(cats[c], o.state)
            if inTotal(c) then add(overall, o.state) end
        end
    end

    local out = { categories = {}, unclassified = unclassified, missions = missions }
    local function finish(b) return { done = b.done, total = b.total, failed = b.failed, pct = pct(b.done, b.total) } end
    out.overall = finish(overall)
    for n, b in pairs(cats) do out.categories[n] = finish(b) end
    return out
end

return M
