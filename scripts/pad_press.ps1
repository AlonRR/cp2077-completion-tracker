# Presses buttons on the pretend controller (native/padfeed) in a running game. For tests in the game only.
#
#   pwsh -NoProfile -File scripts/pad_press.ps1 -Press Down,Down,A [-HoldMs 150] [-GapMs 600]
#   pwsh -NoProfile -File scripts/pad_press.ps1                      # switches it on, and says whether the game is reading it
#   pwsh -NoProfile -File scripts/pad_press.ps1 -Off                 # gives the slot back to a real controller at once
#
# The pretend controller stands in for real ones from the first call, until -Off or -OnSeconds after the last call.
#
# In the journal: A selects, B goes back, X tracks, Y opens the map, Up and Down move, LT and RT change the filter; Start opens
# the menu hub. A press is held for less than 200 ms, because the game repeats a direction held that long, and
# not much shorter: at 90 ms a slow frame hid 2 of 92 presses (run pad1, 31 Dec 2026).
#
# Exit 0 when the game saw every press; 1 when it missed one or has stopped asking; 2 when the plugin is not there.
[CmdletBinding()]
param(
  [string[]] $Press = @(),
  [ValidateRange(30, 190)][int] $HoldMs = 150,
  [ValidateRange(50, 10000)][int] $GapMs = 600,
  [ValidateRange(5, 1800)][int] $OnSeconds = 300,
  [switch] $Off
)
$ErrorActionPreference = 'Stop'
# XInput's button bits; the triggers are values of their own, kept above them here
$bits = @{ Up = 0x1; Down = 0x2; Left = 0x4; Right = 0x8; Start = 0x10; Back = 0x20; LS = 0x40; RS = 0x80; LB = 0x100; RB = 0x200
  A = 0x1000; B = 0x2000; X = 0x4000; Y = 0x8000; LT = 0xFF0000; RT = 0xFF000000L }
# `-File` hands a list over as one string
$names = @($Press | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ })
foreach ($n in $names) {
  if (-not $bits.ContainsKey($n)) { Write-Host "pad_press: no button '$n' (known: $(($bits.Keys | Sort-Object) -join ', '))"; exit 2 }
}
try { $map = [IO.MemoryMappedFiles.MemoryMappedFile]::OpenExisting('Local\CtPadFeed') }
catch { Write-Host 'pad_press: no pretend controller: the game is not running with CtPadFeed'; exit 2 }
$view = $map.CreateViewAccessor(0, 40)
try {
  if ($view.ReadUInt32(0) -ne 0x44504354) { Write-Host 'pad_press: the plugin has not replaced the import'; exit 2 }
  if ($Off) { $view.Write(8, [int64]0); $view.Write(32, [int64]0); Write-Host 'controller off'; exit 0 }
  $view.Write(32, [int64]([Environment]::TickCount64 + $OnSeconds * 1000))
  $before = $view.ReadInt32(16)
  Start-Sleep -Milliseconds 400
  $calls = $view.ReadInt32(16) - $before
  Write-Host "controller: asked for $calls times in 0.4 s, import in place: $($view.ReadInt32(24))"
  if ($calls -le 0) { Write-Host 'pad_press: the game is not asking for the controller'; exit 1 }
  $missed = 0
  foreach ($n in $names) {
    $was = $view.ReadInt32(20)
    $view.Write(8, [int64]0)   # nothing held while the buttons change
    $view.Write(28, [int](($bits[$n] -shr 16) -band 0xFFFF))
    $view.Write(4, [int]($bits[$n] -band 0xFFFF))
    $view.Write(8, [int64]([Environment]::TickCount64 + $HoldMs))
    Start-Sleep -Milliseconds ($HoldMs + $GapMs)
    $seen = $view.ReadInt32(20) - $was
    if ($seen -le 0) { $missed++ }
    Write-Host ("{0:HH:mm:ss.fff} {1}: seen in {2} reads" -f (Get-Date), $n, $seen)
  }
  if ($missed) { Write-Host "pad_press: $missed of $($names.Count) presses were not seen"; exit 1 }
} finally { $view.Dispose(); $map.Dispose() }
exit 0
