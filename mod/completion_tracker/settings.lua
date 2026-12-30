-- Settings: six switches, kept in settings.json inside the mod folder (a relative name: CET's io.open resolves it there
-- and nowhere else), and their Native Settings UI entry. Without Native Settings UI the defaults apply, silently.
local M = {}

M.FILE = "settings.json"
M.KEYS = { "show_in_journal", "show_on_load_screen", "count_phantom_liberty", "count_vehicle_offers", "count_mod_quests",
           "count_each_ending" }
-- D13 and D15: vehicle offers and other mods' quests are left out of the total until switched on
M.DEFAULTS = { show_in_journal = true, show_on_load_screen = true, count_phantom_liberty = true,
               count_vehicle_offers = false, count_mod_quests = false, count_each_ending = false }
M.TAB = { path = "/completion_tracker", label = "Completion Tracker" }
M.SUB = { path = "/completion_tracker/display", label = "Display" }
M.SWITCHES = {
    { key = "show_in_journal", label = "Show in journal", desc = "Show the completion percentage in the journal screen." },
    { key = "show_on_load_screen", label = "Show on load screen",
      desc = "Show each save's completion on the load game screen." },
    { key = "count_phantom_liberty", label = "Count Phantom Liberty in the total",
      desc = "Include the Phantom Liberty quests in the overall percentage." },
    { key = "count_vehicle_offers", label = "Count vehicle offers in the total",
      desc = "Include the vehicle offer quests (one per car) in the overall percentage. Off by default: buying a car does not complete its offer." },
    { key = "count_mod_quests", label = "Count mod quests in the total",
      desc = "Include quests added by other mods in the overall percentage. They always show on their own Mods line." },
    { key = "count_each_ending", label = "Count each ending separately",
      desc = "Count all 12 ending missions instead of one mission for finishing any ending. An ending counts from when this mod sees it finished." },
}

function M.new()
    local self = { values = {}, registered = false }
    for k, v in pairs(M.DEFAULTS) do self.values[k] = v end

    function self:get(key) return self.values[key] end

    -- reads the file when there is one; anything not "true" or "false" for a known key keeps its default
    function self:load()
        local ok, f = pcall(io.open, M.FILE, "r")
        if not ok or not f then return end
        local okR, text = pcall(f.read, f, "*a")
        pcall(f.close, f)
        if not okR or type(text) ~= "string" then return end
        for key, word in text:gmatch('"([%w_]+)"%s*:%s*(%a+)') do
            if M.DEFAULTS[key] ~= nil and (word == "true" or word == "false") then
                self.values[key] = (word == "true")
            end
        end
    end

    function self:save()
        local parts = {}
        for _, k in ipairs(M.KEYS) do
            parts[#parts + 1] = string.format('"%s": %s', k, tostring(self.values[k]))
        end
        local ok, f = pcall(io.open, M.FILE, "w")
        if not ok or not f then return false end
        pcall(f.write, f, "{" .. table.concat(parts, ", ") .. "}\n")
        pcall(f.close, f)
        return true
    end

    function self:set(key, value)
        if M.DEFAULTS[key] == nil then return end
        self.values[key] = value == true
        self:save()
    end

    -- adds the tab when Native Settings UI is there; onChange(key, value) runs after a switch is stored. True when added.
    function self:registerUI(onChange)
        if self.registered then return true end
        local ok, ns = pcall(function() return GetMod("nativeSettings") or GetMod("NativeSettings") end)
        if not ok or ns == nil then return false end
        local added = pcall(function()
            ns.addTab(M.TAB.path, M.TAB.label)
            ns.addSubcategory(M.SUB.path, M.SUB.label)
            for _, sw in ipairs(M.SWITCHES) do
                ns.addSwitch(M.SUB.path, sw.label, sw.desc, self.values[sw.key], M.DEFAULTS[sw.key], function(state)
                    self:set(sw.key, state)
                    if onChange then onChange(sw.key, self.values[sw.key]) end
                end)
            end
        end)
        self.registered = added
        return added
    end

    return self
end

return M
