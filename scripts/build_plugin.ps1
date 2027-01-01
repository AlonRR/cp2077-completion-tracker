# Builds the CompletionTracker RED4ext plugin (D9 (b)) with the host's MSVC.
#
#   & ./scripts/build_plugin.ps1 [-Sdk out/third_party/red4ext-sdk] [-Out out/plugin] [-Diag] [-PadFeed]
#
# -Diag builds the load-test diagnostic variant (defines CT_PLUGIN_DIAG: per-native timings in ct_plugin_diag.log). Never
# for a release; without it the plugin carries no diagnostics.
#
# -PadFeed builds native/padfeed instead: CtPadFeed.dll, the pretend controller for tests in the game. Never for a release.
#
# The RED4ext SDK (a git clone kept under out/, gitignored, at the commit pinned below) is used as headers only: no SDK
# build script runs. Our sources only are compiled; the DLL is never run on this host (it runs in the game, in the port
# session's load tests).
# An SDK header puts its own file path in the DLL; /d1trimfile cuts it to the part inside the SDK's include folder.
# Exit 0 and the DLL path on success; 1 on a compile error; 2 when the set-up is missing.
[CmdletBinding()]
param(
  [string] $Sdk = 'out/third_party/red4ext-sdk',
  [string] $Out = 'out/plugin',
  [switch] $Diag,
  [switch] $PadFeed
)
$ErrorActionPreference = 'Stop'
function Fail([string]$msg, [int]$code) { Write-Host "build_plugin: $msg"; exit $code }

$root = Resolve-Path (Join-Path $PSScriptRoot '..')
Set-Location $root
if (-not (Test-Path (Join-Path $Sdk 'include/RED4ext/RED4ext.hpp'))) { Fail "SDK headers not found under $Sdk" 2 }
# The pinned SDK commit: the head of RED4ext.SDK pull request 241 ("Initial Patch 2.51 compatibility", open, unmerged) as of
# 15 Dec 2026. Game 2.51 lacks three address hashes that master (a34f0ad, 13 Nov) and tag 1.0.0 use, and the game ends at
# startup (load test 24); this commit has none of them. The PR may still move, so the exact commit is pinned. Fetch it with:
#   git -C out/third_party/red4ext-sdk fetch origin refs/pull/241/head && git -C out/third_party/red4ext-sdk checkout <this sha>
$SdkCommit = 'b7dcc7406965258dcf65539e6a753c4b910b94e6'
$head = (git -C $Sdk rev-parse HEAD 2>$null)
if ($head -ne $SdkCommit) { Fail "the SDK at $Sdk is at '$head', not the pinned $SdkCommit" 2 }
$dirty = (git -C $Sdk status --porcelain 2>$null)
if ($dirty) { Fail "the SDK clone at $Sdk has local changes: $dirty" 2 }
if (-not (Test-Path (Join-Path $Sdk 'include/RED4ext/Version.hpp'))) { Fail 'the SDK has no include/RED4ext/Version.hpp' 2 }

$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) { Fail 'vswhere.exe not found: Visual Studio is not installed' 2 }
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { Fail 'no Visual Studio with the C++ x64 tools' 2 }
$vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'

New-Item -ItemType Directory -Force $Out | Out-Null
$outAbs = (Resolve-Path $Out).Path
$inc = (Resolve-Path (Join-Path $Sdk 'include')).Path
$vend = (Resolve-Path (Join-Path $Sdk 'vendor/D3D12MemAlloc')).Path
$name = $PadFeed ? 'CtPadFeed' : 'CompletionTracker'
$files = $PadFeed ? @('native\padfeed\padfeed.cpp') :
  @('native\plugin\Main.cpp', 'native\plugin\scan_queue.cpp', 'native\savereader\savereader.cpp', 'native\savereader\scan.cpp')
$sources = $files |
  ForEach-Object { (Resolve-Path $_).Path }
$src = ($sources | ForEach-Object { '"' + $_ + '"' }) -join ' '
$cl = "cl /nologo /std:c++20 /O2 /MT /EHsc /W3 /utf-8 /DWIN32_LEAN_AND_MEAN /DNOMINMAX /D_SILENCE_CXX20_U8PATH_DEPRECATION_WARNING " +
      $(if ($Diag) { "/DCT_PLUGIN_DIAG " } else { "" }) +
      "/d1trimfile:`"$inc\\`" /I`"$inc`" /I`"$vend`" /Fo`"$outAbs\\`" $src /LD /link /OUT:`"$outAbs\$name.dll`" /IMPLIB:`"$outAbs\$name.lib`" " +
      "Shell32.lib Ole32.lib User32.lib"
$log = Join-Path $outAbs 'build.log'
cmd /c "call `"$vcvars`" >nul && $cl" *> $log
$code = $LASTEXITCODE
Get-Content $log | Select-String -Pattern ' error |fatal error' | Select-Object -First 20 | ForEach-Object { Write-Host $_ }
if ($code -ne 0) { Fail "compile failed (exit $code), log: $log" 1 }
Write-Host "build_plugin: ok $outAbs\$name.dll"
exit 0
