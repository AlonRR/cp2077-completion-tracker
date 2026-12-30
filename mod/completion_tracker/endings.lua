-- Endings the mod saw finished, per playthrough, in endings.json inside the mod folder (docs/counting.md). After the credits the
-- game goes back to before the ending and its journal forgets it, so this is the only record of which one was played.
-- A playthrough is told by when four early main missions were finished (game time, kept in every save's journal): no
-- playthrough id reaches scripts in a running game. All four come before any ending can start.
local Count = require("count")
local M = {}

M.FILE = "endings.json"
M.MARKS = Count.ENDING_MARKS

local function byPath(records)
    local t = {}
    for _, r in ipairs(records or {}) do t[((r.path or ""):gsub("^/+", ""))] = r end
    return t
end

-- "341556-1593081-3168000-4145400", or nil while one of the four is not finished
function M.fingerprint(rows)
    local parts = {}
    for _, p in ipairs(M.MARKS) do
        local r = rows[p]
        if not r or r.state ~= "Succeeded" or type(r.time) ~= "number" or r.time <= 0 then return nil end
        parts[#parts + 1] = string.format("%.0f", r.time)
    end
    return table.concat(parts, "-")
end

function M.new(opts)
    local self = { seen = {}, writable = true, log = opts and opts.log or function() end }

    function self:load()
        local ok, f = pcall(io.open, M.FILE, "r")
        if not ok or not f then return end
        local okR, text = pcall(f.read, f, "*a")
        pcall(f.close, f)
        local seen, rest = {}, okR and text or "unreadable"
        rest = rest:gsub('"([%d%-]+)"%s*:%s*(%b[])', function(key, list)
            seen[key] = {}
            for p in list:gmatch('"([%w_/]+)"') do seen[key][p] = true end
            return ""
        end)
        if rest:match("^%s*{[%s,]*}%s*$") then
            self.seen = seen
        else   -- not our file as we wrote it: leave it alone and remember for this session only
            self.writable = false
            self.log("endings.json could not be read; it is left as it is and nothing new is written to it")
        end
    end

    function self:save()
        if not self.writable then return false end
        local keys, lines = {}, {}
        for k in pairs(self.seen) do keys[#keys + 1] = k end
        table.sort(keys)
        for _, k in ipairs(keys) do
            local paths = {}
            for p in pairs(self.seen[k]) do paths[#paths + 1] = '"' .. p .. '"' end
            table.sort(paths)
            lines[#lines + 1] = '  "' .. k .. '": [' .. table.concat(paths, ", ") .. "]"
        end
        local ok, f = pcall(io.open, M.FILE, "w")
        if not ok or not f then return false end
        pcall(f.write, f, "{\n" .. table.concat(lines, ",\n") .. "\n}\n")
        pcall(f.close, f)
        return true
    end

    -- takes the ending missions these records show finished, and returns all seen in this playthrough (a set of paths)
    function self:note(records)
        local rows = byPath(records)
        local key = M.fingerprint(rows)
        if not key then return {} end
        local seen, new = self.seen[key] or {}, false
        for _, p in ipairs(Count.ENDINGS) do
            if rows[p] and rows[p].state == "Succeeded" and not seen[p] then seen[p], new = true, true end
        end
        if new then
            self.seen[key] = seen
            self:save()
        end
        return seen
    end

    return self
end

return M
