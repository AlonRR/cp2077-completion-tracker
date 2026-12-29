<#
  sandbox_compile.ps1 - compile-check redscript (.reds) files in the sandbox VM, never on the host.

  Copies the base bundle (final.redscripts) and the script folders into the VM by scp, runs the
  redscript CLI there, copies the result back, prints the errors, and exits non-zero on any error.

  Nothing machine-specific lives here: the VM name, key path and paths come from parameters, the
  VM address is found at run time (MAC + ARP, the Hyper-V KVP address is empty on this image).

  Usage:
    pwsh -File scripts\sandbox_compile.ps1 -VMName <vm> -KeyPath <ssh-private-key> `
         -Bundle <path>\final.redscripts -ScriptDirs <dir>,<dir>,...

  Exit codes: 0 compiled with no error, 1 the compiler reported errors, 2 set-up problem
  (VM, address, copy or SSH).

  Keep this file ASCII-only (Windows PowerShell 5.1 misparses non-ASCII in a BOM-less file).
#>
param(
  [Parameter(Mandatory)] [string]  $VMName,
  [Parameter(Mandatory)] [string]  $KeyPath,
  [Parameter(Mandatory)] [string]  $Bundle,
  [Parameter(Mandatory)] [string[]]$ScriptDirs,
  [string]$SwitchName = 'ExternalSwitch',
  [string]$User       = 'ubuntu',
  # Default: redscript 0.5.32, the version the game install runs (its scc.exe). redscript 1.0 is stricter
  # and rejects code 0.5.32 accepts (Codeware itself fails), so it is not the reference. To use 1.0.4:
  # -Checkpoint redscript-built -CliPath ~/redscript/target/release/redscript-cli
  # -CompilerFlags '--runtime-compatible -W unforwarded_wrap_method'
  [string]$Checkpoint = 'redscript-0532-built',
  [string]$CliPath    = '~/redscript-0532/target/release/redscript-cli',
  [string]$CompilerFlags = '',
  [string]$OutDir     = '',
  [switch]$Restore,
  [string]$VmAddress  = ''
)
$ErrorActionPreference = 'Stop'
function Fail([string]$m, [int]$code = 2) { Write-Host "sandbox_compile: $m" -ForegroundColor Red; exit $code }

foreach ($p in @($KeyPath, $Bundle)) { if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { Fail "file not found: $p" } }
foreach ($d in $ScriptDirs) { if (-not (Test-Path -LiteralPath $d -PathType Container)) { Fail "folder not found: $d" } }
if (-not $OutDir) { $OutDir = Join-Path ([System.IO.Path]::GetTempPath()) "sandbox_compile_$VMName" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

# 1. VM state
$vm = Get-VM -Name $VMName -ErrorAction SilentlyContinue
if (-not $vm) { Fail "no VM named $VMName" }
if ($Restore) { Restore-VMCheckpoint -VMName $VMName -Name $Checkpoint -Confirm:$false; $vm = Get-VM -Name $VMName }
if ($vm.State -ne 'Running') { Start-VM -Name $VMName | Out-Null }

# 2. Address: MAC + ARP (ping-sweep the host's /24 on the VM's switch)
# a real file in the temp folder: Git's ssh writes a file named NUL into the current folder, and refuses the VM with 'none'
$knownHosts = (Join-Path ([IO.Path]::GetTempPath()) "sandbox_compile_known_hosts_$PID") -replace '\\', '/'
$sshOpt = @('-i', $KeyPath, '-o', 'StrictHostKeyChecking=no', '-o', "UserKnownHostsFile=$knownHosts", '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5')
$ip = $VmAddress
if (-not $ip) {
  $mac = (Get-VMNetworkAdapter -VMName $VMName).MacAddress
  $macDash = ($mac -replace '(..)(..)(..)(..)(..)(..)', '$1-$2-$3-$4-$5-$6').ToLower()
  $hostIp = (Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "vEthernet ($SwitchName)" -ErrorAction SilentlyContinue | Select-Object -First 1).IPAddress
  if (-not $hostIp) { Fail "no host address on switch $SwitchName" }
  $prefix = $hostIp -replace '\.\d+$', ''
  for ($t = 0; $t -lt 20 -and -not $ip; $t++) {
    1..254 | ForEach-Object -Parallel { $null = Test-Connection -ComputerName "$using:prefix.$_" -Count 1 -TimeoutSeconds 1 -Quiet } -ThrottleLimit 64
    $line = arp -a | Select-String $macDash
    if ($line) { $ip = ([regex]'(\d+\.\d+\.\d+\.\d+)').Match($line.ToString()).Value } else { Start-Sleep -Seconds 5 }
  }
}
if (-not $ip) { Fail "could not find the VM address" }
$target = "$User@$ip"
for ($t = 0; $t -lt 30; $t++) {
  if ((ssh @sshOpt $target 'echo ok' 2>$null) -eq 'ok') { break }
  if ($t -eq 29) { Fail "SSH to the VM does not answer" }
  Start-Sleep -Seconds 4
}

# 3. Copy inputs in (fresh work folder each run; each script dir lands under a numbered folder)
ssh @sshOpt $target 'rm -rf ~/work && mkdir -p ~/work/in ~/work/out' ; if ($LASTEXITCODE) { Fail "cannot prepare ~/work" }
scp @sshOpt -q $Bundle "${target}:work/final.redscripts"; if ($LASTEXITCODE) { Fail "cannot copy the bundle" }
$i = 0
foreach ($d in $ScriptDirs) {
  $i++
  $remote = "work/in/{0:d2}" -f $i
  ssh @sshOpt $target "mkdir -p ~/$remote"
  scp @sshOpt -q -r (Resolve-Path -LiteralPath $d).Path "${target}:$remote/"
  if ($LASTEXITCODE) { Fail "cannot copy $d" }
}

# 4. Compile, then lint, with the CLI built in the VM (flags: docs/redscript.md). Each script folder
#    is its own -s argument. $CompilerFlags is empty for 0.5.32 (it has no other flags).
$srcArgs = (1..$ScriptDirs.Count | ForEach-Object { "-s ~/work/in/{0:d2}" -f $_ }) -join ' '
$cmd = @"
set -u
$CliPath compile $srcArgs -b ~/work/final.redscripts -o ~/work/out/result.redscripts $CompilerFlags > ~/work/compile.log 2>&1
c=`$?
echo "--- lint" >> ~/work/compile.log
$CliPath lint $srcArgs -b ~/work/final.redscripts $CompilerFlags >> ~/work/compile.log 2>&1
l=`$?
echo "compile exit `$c, lint exit `$l" >> ~/work/compile.log
# redscript 0.5.32 exits 0 even when it reports errors (bf9032e: 14 errors, exit 0), so an error line
# in the log fails the run too: "ERROR [" (0.5.x) or "error[" (1.0).
e=`$(grep -cE '^(ERROR \[|error\[)' ~/work/compile.log)
echo "error lines: `$e" >> ~/work/compile.log
if [ `$c -ne 0 ]; then echo `$c > ~/work/exit.code; elif [ `$e -gt 0 ]; then echo 1 > ~/work/exit.code; else echo `$l > ~/work/exit.code; fi
"@
$cmd = $cmd -replace "`r", ''
$local = Join-Path $OutDir 'remote_run.sh'
[System.IO.File]::WriteAllText($local, $cmd + "`n", (New-Object System.Text.UTF8Encoding($false)))
scp @sshOpt -q $local "${target}:work/remote_run.sh"; if ($LASTEXITCODE) { Fail "cannot copy the run script" }
ssh @sshOpt $target 'bash ~/work/remote_run.sh'

# 5. Copy the output back and report
scp @sshOpt -q "${target}:work/compile.log" (Join-Path $OutDir 'compile.log'); if ($LASTEXITCODE) { Fail "cannot copy the compile log back" }
Remove-Item -LiteralPath (Join-Path $OutDir 'exit.code'), (Join-Path $OutDir 'result.redscripts') -ErrorAction SilentlyContinue
scp @sshOpt -q "${target}:work/exit.code" (Join-Path $OutDir 'exit.code')
if (-not (Test-Path -LiteralPath (Join-Path $OutDir 'exit.code'))) { Write-Host (Get-Content -LiteralPath (Join-Path $OutDir 'compile.log') -Raw); Fail "the run script did not finish" }
scp @sshOpt -q "${target}:work/out/result.redscripts" (Join-Path $OutDir 'result.redscripts') 2>$null
$log = Get-Content -LiteralPath (Join-Path $OutDir 'compile.log') -Raw
$code = [int]((Get-Content -LiteralPath (Join-Path $OutDir 'exit.code') -Raw).Trim())
Write-Host $log
if ($code -ne 0) { Write-Host "sandbox_compile: compiler exit code $code (output in $OutDir)" -ForegroundColor Red; exit 1 }
Write-Host "sandbox_compile: ok (output in $OutDir)" -ForegroundColor Green
exit 0
