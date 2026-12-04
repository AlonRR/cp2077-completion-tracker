-- Completion Tracker, CET side: collects the journal's quests (collector), counts them (count), and hands the figures to
-- the redscript CompletionSystem (bridge), which draws them and writes the per-save sidecar. See docs/bridge.md.
-- It never changes game state: read-only journal calls, and files only in this mod's folder (settings.json).
local Count = require("count")
local Collector = require("collector")
local Bridge = require("bridge")
local Settings = require("settings")

local POLL_SECONDS = 0.5   -- how often the redscript side is asked whether the journal screen wants a fresh count

local settings = Settings.new()
local bridge = Bridge.new({ log = print })
local collector
local sincePoll = 0
local uiTried = false

local function onDone(result)
    if result.error then return end   -- already logged once by the collector; the previous figures stay on screen
    local counted = Count.count(result.records, { dlc_installed = result.dlc_installed })
    bridge:push(counted, settings.values)
    -- the sidecar is written only by the walk that began after the save finished, never by an older walk
    if result.reasons and result.reasons.save then bridge:writeSidecar() end
end

collector = Collector.new({ onDone = onDone, log = print })

local function registerUI()
    settings:registerUI(function() collector:request("settings") end)
end

registerForEvent("onInit", function()
    settings:load()
    registerUI()
    -- a manual save (research: display-and-saves.md Q2); "success" may arrive as the first or the second argument
    Observe("gameuiInGameMenuGameController", "OnSavingComplete", function(a, b)
        local success = a
        if type(success) ~= "boolean" then success = b end
        if success == false then return end
        collector:request("save")
    end)
end)

registerForEvent("onUpdate", function(dt)
    collector:update()
    if not collector.wasInPlay then return end
    if not uiTried then
        uiTried = true
        registerUI()   -- Native Settings UI may have loaded after this mod's onInit
    end
    sincePoll = sincePoll + (dt or 0)
    if sincePoll >= POLL_SECONDS then
        sincePoll = 0
        if bridge:takeRefreshRequest() then collector:request("journal") end
    end
end)
