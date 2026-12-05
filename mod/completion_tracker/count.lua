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
    -- mod-added on the port's install (D1: mods' quests never count); a vanilla tree will replace these by a list
    { pattern = "^quests/arman3_quest/",          exclude = true, basis = "measured" }, -- Lizzie's Braindances (LizziesBDs)
    { pattern = "^quests/minor_quest/dedra_",     exclude = true, basis = "inferred" }, -- Dedra mod quests
    -- each matches the name of an installed mod's .journal (docs/counting.md, "Mod-added quests")
    { pattern = "^quests/minor_quest/betcha_never$",       exclude = true, basis = "inferred" },
    { pattern = "^quests/minor_quest/false_alarm$",        exclude = true, basis = "inferred" },
    { pattern = "^quests/minor_quest/heres_brendan$",      exclude = true, basis = "inferred" },
    { pattern = "^quests/minor_quest/sompar_",             exclude = true, basis = "inferred" },
    { pattern = "^quests/minor_quest/nccab_",              exclude = true, basis = "inferred" }, -- Night City Cab
    { pattern = "^quests/minor_quest/ncpizza_",            exclude = true, basis = "inferred" }, -- Night City Pizza
    { pattern = "^quests/minor_quest/nctrauma_",           exclude = true, basis = "inferred" }, -- Night City Trauma
    { pattern = "^quests/minor_quest/imm_fix_",            exclude = true, basis = "inferred" }, -- Immersive Fixers
    { pattern = "^quests/main_quest/prologue/[nr][qe]_californication$", exclude = true, basis = "inferred" },
    { pattern = "^quests/minor_quest/nq_cali_hotel$",      exclude = true, basis = "inferred" }, -- hotel_cali (under ep1/)
    { pattern = "^ep1/",             category = "ep1",         ep1_flag = true, basis = "measured" },
    { pattern = "^quests/main_quest/",                 category = "main",        basis = "measured" },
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

M.CATEGORIES = { "main", "side", "gigs", "ncpd", "cyberpsycho", "ep1", "other" }

-- Unit per category: "quest" or "objective". Objective mode needs opts.objectives = { {parent_hash, state}, ... }.
-- NCPD: probe v2 showed hustles are quests (46) under <district>/<sub>/, so "quest".
M.DEFAULT_UNITS = { ncpd = "quest" }

local DONE = { Succeeded = true, Failed = true }

local function classify(path, ep1)
    path = path:gsub("^/+", "") -- the journal tree writes paths with a leading "/"
    local stripped = path:gsub("^ep1/", "")
    for _, r in ipairs(M.RULES) do
        if r.exclude then
            if stripped:find(r.pattern) then return nil, true end
        elseif path:find(r.pattern) or (r.ep1_flag and ep1) then
            return r.category, false
        end
    end
    return "other", false, true -- unknown path
end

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

function M.count(records, opts)
    opts = opts or {}
    local units = {}
    for k, v in pairs(M.DEFAULT_UNITS) do units[k] = v end
    for k, v in pairs(opts.units or {}) do units[k] = v end
    local mod_added = opts.mod_added or {}

    local cats, overall, unclassified = {}, bucket(), {}
    for _, n in ipairs(M.CATEGORIES) do cats[n] = bucket() end
    local catOf = {} -- hash -> category, for objective mode

    for _, r in ipairs(records or {}) do
        local path = (r.path or ""):gsub("^/+", "") -- strip once; mod_added keys are slashless
        if not mod_added[path] and not (r.hash ~= nil and mod_added[r.hash]) then
            local c, excluded, unknown = classify(path, r.ep1)
            if not excluded and (c ~= "ep1" or opts.dlc_installed) then
                if unknown then unclassified[#unclassified + 1] = path end
                catOf[r.hash] = c
                if units[c] ~= "objective" then
                    add(cats[c], r.state); add(overall, r.state)
                end
            end
        end
    end

    for _, o in ipairs(opts.objectives or {}) do
        local c = catOf[o.parent_hash]
        if c and units[c] == "objective" then
            add(cats[c], o.state); add(overall, o.state)
        end
    end

    local out = { categories = {}, unclassified = unclassified }
    local function finish(b) return { done = b.done, total = b.total, failed = b.failed, pct = pct(b.done, b.total) } end
    out.overall = finish(overall)
    for n, b in pairs(cats) do out.categories[n] = finish(b) end
    return out
end

return M
