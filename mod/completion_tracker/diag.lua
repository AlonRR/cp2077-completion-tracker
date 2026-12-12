-- Diagnostic log (D43, 12 Dec 2026): every step of counting, one line each, so one more test shows where it stops.
-- ONE SWITCH: M.ENABLED below. false makes every call a no-op (no file, no print, no redscript drain).
-- Lines start "[CT] hh:mm:ss f<frame> ". They are printed (CET's console and its log) AND appended to ct_diag.log in this mod's
-- own folder, opened, written and closed per line so nothing waits for an exit flush. (The mod's completion_tracker.log was
-- empty in every run, test 1 included: nothing here ever wrote to it; CET's per-mod log only holds what its own print saw.)
local M = {}

M.ENABLED = true
M.FILE = "ct_diag.log"      -- relative: CET's io.open resolves it inside the mod folder
M.POLL_FIRST = 5            -- TakeRefreshRequest results logged: the first this many, then one per POLL_EVERY seconds
M.POLL_EVERY = 30
M.HEARTBEAT = 10            -- seconds between "alive" lines from the frame loop

function M.new(opts)
    opts = opts or {}
    local self = { frame = 0, polls = 0, lastPoll = nil, seen = {} }
    local out = opts.log or print
    local on = opts.enabled
    if on == nil then on = M.ENABLED end
    self.on = on

    local function stamp()
        local okD, t = pcall(os.date, "%H:%M:%S")
        return (okD and t or "??:??:??") .. " f" .. tostring(self.frame)
    end

    function self:tick() self.frame = self.frame + 1 end

    function self:log(msg)
        if not on then return end
        local text = "[CT] " .. stamp() .. " " .. tostring(msg)
        pcall(out, text)
        local ok, f = pcall(io.open, M.FILE, "a")
        if ok and f then
            pcall(function() f:write(text, "\n") f:flush() end)
            pcall(function() f:close() end)
        end
    end

    -- log only when the value differs from the last one under this key (state changes, not every frame)
    function self:change(key, value, msg)
        if not on then return end
        local v = tostring(value)
        if self.seen[key] == v then return end
        self.seen[key] = v
        self:log(msg or (key .. " = " .. v))
    end

    -- one line per poll of the redscript refresh flag: the first few, every true, then one per POLL_EVERY seconds
    function self:poll(result, now)
        if not on then return end
        self.polls = self.polls + 1
        if self.polls <= M.POLL_FIRST or result or self.lastPoll == nil or now - self.lastPoll >= M.POLL_EVERY then
            self.lastPoll = now
            self:log("TakeRefreshRequest #" .. self.polls .. " -> " .. tostring(result))
        end
    end

    return self
end

return M
