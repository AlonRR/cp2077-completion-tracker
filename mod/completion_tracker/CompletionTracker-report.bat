@echo off
rem Completion Tracker support report. Double-click it, then paste the text file it makes (or attach it) to your bug report.
rem It can sit anywhere: if it is not inside the game folder, it asks you to paste the game folder's path.
rem
rem What it does: reads version numbers and the ends of a few log files, and writes ONE file,
rem CompletionTracker-report.txt, on your Desktop (or in this folder if there is no Desktop).
rem What it does not do: no network, no registry, no changes to the game, your saves or your mods.
rem Privacy: your Windows profile path is printed as %USERPROFILE%, the game folder as <game>, and your user and
rem computer names are replaced by <user> and <computer>. Read the txt before you post it if you like.
setlocal
set "HERE=%~dp0"
set "PS=powershell -NoProfile -ExecutionPolicy Bypass -Command"

rem --- Find the game folder: the first argument if given (CompletionTracker-report.bat "<game folder>"),
rem     else walk up from this script until bin\x64\Cyberpunk2077.exe is there,
rem     else ask for the game folder's path to be pasted (a path inside it, such as the exe's, works too).
if "%~1"=="" goto walk
set "GAME=%~1"
set "FROM=argument"
goto found
:walk
set "FROM=script location"
set "GAME=%HERE:~0,-1%"
set "ONFAIL=ask"
:up
if exist "%GAME%\bin\x64\Cyberpunk2077.exe" goto found
for %%I in ("%GAME%\..") do set "PARENT=%%~fI"
if /i "%PARENT%"=="%GAME%" goto %ONFAIL%
set "GAME=%PARENT%"
goto up
:ask
echo.
echo Paste your Cyberpunk 2077 game folder and press Enter (the folder with bin and r6 in it).
echo   Steam: right-click the game, Manage, Browse local files, then copy the address bar.
echo   GOG Galaxy: the game's settings button, Manage installation, Show folder.
echo   Press Enter on an empty line to write the report without the game folder.
set "TYPED="
set /p "TYPED=Game folder: "
if not defined TYPED goto notfound
set "TYPED=%TYPED:"=%"
if not defined TYPED goto notfound
if "%TYPED:~-1%"=="\" set "TYPED=%TYPED:~0,-1%"
set "GAME=%TYPED%"
if not exist "%GAME%\" for %%I in ("%GAME%") do set "GAME=%%~dpI"
if "%GAME:~-1%"=="\" set "GAME=%GAME:~0,-1%"
set "FROM=pasted path"
set "ONFAIL=retry"
goto up
:retry
echo No Cyberpunk2077.exe found in or above that folder. Try again.
goto ask
:notfound
set "FROM=not found"
set "GAME=%HERE:~0,-1%"
set "NOGAME=1"
:found
if "%GAME:~-1%"=="\" set "GAME=%GAME:~0,-1%"

rem --- Where the report goes.
set "OUTDIR=%HERE%"
if exist "%USERPROFILE%\Desktop\" set "OUTDIR=%USERPROFILE%\Desktop\"
if defined OneDrive if exist "%OneDrive%\Desktop\" set "OUTDIR=%OneDrive%\Desktop\"
rem Windows' own Desktop wins: with a work OneDrive signed in too, %OneDrive% can name one with no Desktop while the
rem Desktop shown is the personal OneDrive one. Only a folder inside the profile is taken.
for /f "usebackq delims=" %%D in (`%PS% "$d=[Environment]::GetFolderPath('Desktop'); if($d -and (Test-Path -LiteralPath $d) -and $d.StartsWith($env:USERPROFILE+'\',[StringComparison]::OrdinalIgnoreCase)){$d}"`) do set "OUTDIR=%%D\"
set "OUT=%OUTDIR%CompletionTracker-report.txt"
if exist "%OUT%" del "%OUT%"

>>"%OUT%" echo Completion Tracker support report
>>"%OUT%" echo Made %DATE% %TIME%
>>"%OUT%" ver
>>"%OUT%" echo Game folder found from: %FROM%
if not exist "%GAME%\bin\x64\Cyberpunk2077.exe" if not defined NOGAME >>"%OUT%" echo NOTE: no bin\x64\Cyberpunk2077.exe in that folder, so everything below reads missing.
if defined NOGAME >>"%OUT%" echo NOTE: no game folder above this script and none pasted, so everything below reads missing.
>>"%OUT%" echo.

>>"%OUT%" echo == Versions ==
call :ver "Game exe" "%GAME%\bin\x64\Cyberpunk2077.exe"
call :ver "RED4ext" "%GAME%\red4ext\RED4ext.dll"
call :ver "bin\x64\winmm.dll (RED4ext loader)" "%GAME%\bin\x64\winmm.dll"
call :ver "bin\x64\version.dll (often Ultimate ASI Loader, not RED4ext)" "%GAME%\bin\x64\version.dll"
call :ver "Codeware" "%GAME%\red4ext\plugins\Codeware\Codeware.dll"
call :ver "RedFileSystem" "%GAME%\red4ext\plugins\RedFileSystem\RedFileSystem.dll"
call :ver "RedData" "%GAME%\red4ext\plugins\RedData\RedData.dll"
call :ver "Cyber Engine Tweaks" "%GAME%\bin\x64\plugins\cyber_engine_tweaks.asi"
call :ver "redscript scc.exe" "%GAME%\engine\tools\scc.exe"
call :ver "redscript scc_lib.dll" "%GAME%\engine\tools\scc_lib.dll"
>>"%OUT%" echo.

>>"%OUT%" echo == Our files ==
set "MOD=bin\x64\plugins\cyber_engine_tweaks\mods\completion_tracker"
for %%F in (init.lua count.lua collector.lua bridge.lua settings.lua endings.lua vanilla_quests.lua diag.lua) do call :chk "%MOD%\%%F"
for %%F in (CategoryList.reds CompletionSystem.reds DetailsPanel.reds Format.reds JournalTab.reds LoadScreen.reds MissionList.reds Plugin.reds SidecarStore.reds) do call :chk "r6\scripts\CompletionTracker\%%F"
call :chk "red4ext\plugins\CompletionTracker\CompletionTracker.dll"
call :chk "red4ext\plugins\CompletionTracker\THIRD_PARTY_LICENSE-RED4ext.SDK.md"
>>"%OUT%" echo (the RED4ext plugin is optional: without it, saves made before the mod show a dash)
>>"%OUT%" echo.

>>"%OUT%" echo == Logs, last 60 lines each ==
set "XLOG="
for /f "delims=" %%F in ('dir /b /o:d "%GAME%\red4ext\logs\red4ext-*.log" 2^>nul') do set "XLOG=%%F"
if not defined XLOG >>"%OUT%" echo --- red4ext log: missing
if defined XLOG >>"%OUT%" echo --- red4ext log picked: red4ext\logs\%XLOG% - the newest red4ext-*.log by modified time
if defined XLOG call :tail "red4ext log, tail" "%GAME%\red4ext\logs\%XLOG%"
if defined XLOG call :grep "red4ext log, error lines (up to 40), then plugin or loaded lines (up to 80)" "%GAME%\red4ext\logs\%XLOG%"
set "RLOG="
for /f "delims=" %%F in ('dir /b /o:d "%GAME%\r6\logs\redscript*.log" 2^>nul') do set "RLOG=%%F"
if defined RLOG call :tail "redscript log (newest: %RLOG%)" "%GAME%\r6\logs\%RLOG%"
if not defined RLOG >>"%OUT%" echo --- redscript log: missing
call :tail "cyber_engine_tweaks.log" "%GAME%\bin\x64\plugins\cyber_engine_tweaks\cyber_engine_tweaks.log"
if not exist "%GAME%\%MOD%\*.log" >>"%OUT%" echo --- Completion Tracker CET mod log: missing
for %%F in ("%GAME%\%MOD%\*.log") do call :tail "Completion Tracker CET mod log %%~nxF" "%%~fF"

rem --- Privacy pass over the finished report: swap your paths and names for placeholders.
set "CT_OUT=%OUT%"
set "CT_GAME=%GAME%"
if defined NOGAME set "CT_GAME="
%PS% "$t=[IO.File]::ReadAllText($env:CT_OUT); foreach($p in @(@($env:CT_GAME,'<game>'),@($env:USERPROFILE,'%%USERPROFILE%%'),@($env:COMPUTERNAME,'<computer>'),@($env:USERNAME,'<user>'))){ if($p[0].Length -ge 3){ foreach($s in @($p[0],$p[0].Replace('\','/'))){ $t=[regex]::Replace($t,[regex]::Escape($s),$p[1].Replace('$','$$'),'IgnoreCase') } } }; [IO.File]::WriteAllText($env:CT_OUT,$t,(New-Object Text.UTF8Encoding $false))"

echo.
echo Report written to: %OUT%
echo Paste its contents into your bug report, or attach the file.
echo.
pause
exit /b 0

:ver
rem :ver "label" "file" - file and product version, or missing
set "CT_L=%~1"
set "CT_P=%~2"
if not exist "%~2" goto vermissing
%PS% "$i=Get-Item -LiteralPath $env:CT_P; $v=$i.VersionInfo; if(-not ($v.FileMajorPart+$v.FileMinorPart+$v.FileBuildPart+$v.FilePrivatePart) -and -not $v.ProductVersion -and -not $v.FileDescription){ $env:CT_L+': present, no version info, '+$i.Length+' bytes, modified '+$i.LastWriteTime.ToString('yyyy-MM-dd HH:mm') } else { $env:CT_L+': '+$(if($v.FileDescription){$v.FileDescription}else{'no description'})+', FileVersion '+$v.FileMajorPart+'.'+$v.FileMinorPart+'.'+$v.FileBuildPart+'.'+$v.FilePrivatePart+', ProductVersion '+$(if($v.ProductVersion){$v.ProductVersion}else{'none'}) }" >>"%OUT%" 2>&1
goto :eof
:vermissing
>>"%OUT%" echo %~1: missing
goto :eof

:chk
rem :chk "path below the game folder" - present or missing
if exist "%GAME%\%~1" goto chkyes
>>"%OUT%" echo %~1: missing
goto :eof
:chkyes
>>"%OUT%" echo %~1: present
goto :eof

:tail
rem :tail "label" "file" - the last 60 lines of a log, or missing
>>"%OUT%" echo --- %~1
if not exist "%~2" goto tailmissing
set "CT_P=%~2"
%PS% "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Content -LiteralPath $env:CT_P -Tail 60" >>"%OUT%" 2>&1
>>"%OUT%" echo.
goto :eof
:tailmissing
>>"%OUT%" echo missing
>>"%OUT%" echo.
goto :eof

:grep
rem :grep "label" "file" - error lines first (up to 40), then up to 80 lines mentioning plugin or loaded (case-insensitive),
rem wherever they are in the log, so an error is never cut by a long plugin list
>>"%OUT%" echo --- %~1
set "CT_P=%~2"
%PS% "[Console]::OutputEncoding=[Text.Encoding]::UTF8; $m = @(Select-String -LiteralPath $env:CT_P -Pattern 'plugin|loaded|error'); $e = @($m | Where-Object { $_.Line -match '\berror\b|\[critical\]' } | Select-Object -First 40); $o = @($m | Where-Object { $_.Line -notmatch '\berror\b|\[critical\]' } | Select-Object -First 80); ($e + $o) | ForEach-Object { $_.Line }" >>"%OUT%" 2>&1
>>"%OUT%" echo.
goto :eof
