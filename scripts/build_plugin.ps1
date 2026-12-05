# Builds the CompletionTracker RED4ext plugin (D9 (b)) with the host's MSVC.
#
#   & ./scripts/build_plugin.ps1 [-Sdk out/third_party/red4ext-sdk] [-Out out/plugin]
#
# The RED4ext SDK (tag 1.0.0, a git clone kept under out/, gitignored) is used as headers only: no SDK build script runs.
# Its Version.hpp is written here from the template's three numbers instead of by its CMake. Our sources only are
# compiled; the DLL is never run on this host (it runs in the game, in the port session's load tests).
# Exit 0 and the DLL path on success; 1 on a compile error; 2 when the set-up is missing.
[CmdletBinding()]
param(
  [string] $Sdk = 'out/third_party/red4ext-sdk',
  [string] $Out = 'out/plugin'
)
$ErrorActionPreference = 'Stop'
function Fail([string]$msg, [int]$code) { Write-Host "build_plugin: $msg"; exit $code }

$root = Resolve-Path (Join-Path $PSScriptRoot '..')
Set-Location $root
if (-not (Test-Path (Join-Path $Sdk 'include/RED4ext/RED4ext.hpp'))) { Fail "SDK headers not found under $Sdk" 2 }
$tag = (git -C $Sdk describe --tags --exact-match 2>$null)
if ($tag -ne '1.0.0') { Fail "the SDK at $Sdk is not at tag 1.0.0 (found '$tag')" 2 }

# Version.hpp, as the SDK's CMake would configure it for project VERSION 1.0.0
$ver = Join-Path $Sdk 'include/RED4ext/Version.hpp'
$text = "#pragma once`n`n#define RED4EXT_VER_MAJOR 1`n#define RED4EXT_VER_MINOR 0`n#define RED4EXT_VER_PATCH 0`n`n" +
        "#define RED4EXT_VERSION RED4EXT_VER_MAJOR * 10000 + RED4EXT_VER_MINOR * 100 + RED4EXT_VER_PATCH`n"
[System.IO.File]::WriteAllText((Join-Path $root $ver), $text)

$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) { Fail 'vswhere.exe not found: Visual Studio is not installed' 2 }
$vs = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $vs) { Fail 'no Visual Studio with the C++ x64 tools' 2 }
$vcvars = Join-Path $vs 'VC\Auxiliary\Build\vcvars64.bat'

New-Item -ItemType Directory -Force $Out | Out-Null
$outAbs = (Resolve-Path $Out).Path
$inc = (Resolve-Path (Join-Path $Sdk 'include')).Path
$vend = (Resolve-Path (Join-Path $Sdk 'vendor/D3D12MemAlloc')).Path
$sources = @('native\plugin\Main.cpp', 'native\plugin\scan_queue.cpp', 'native\savereader\savereader.cpp', 'native\savereader\scan.cpp') |
  ForEach-Object { (Resolve-Path $_).Path }
$src = ($sources | ForEach-Object { '"' + $_ + '"' }) -join ' '
$cl = "cl /nologo /std:c++20 /O2 /MT /EHsc /W3 /utf-8 /DWIN32_LEAN_AND_MEAN /DNOMINMAX /D_SILENCE_CXX20_U8PATH_DEPRECATION_WARNING " +
      "/I`"$inc`" /I`"$vend`" /Fo`"$outAbs\\`" $src /LD /link /OUT:`"$outAbs\CompletionTracker.dll`" /IMPLIB:`"$outAbs\CompletionTracker.lib`" " +
      "Shell32.lib Ole32.lib User32.lib"
$log = Join-Path $outAbs 'build.log'
cmd /c "call `"$vcvars`" >nul && $cl" *> $log
$code = $LASTEXITCODE
Get-Content $log | Select-String -Pattern ' error |fatal error' | Select-Object -First 20 | ForEach-Object { Write-Host $_ }
if ($code -ne 0) { Fail "compile failed (exit $code), log: $log" 1 }
Write-Host "build_plugin: ok $outAbs\CompletionTracker.dll"
exit 0
