# =====================================================================
# TEMPLATE - DO NOT RUN IN THE PREPARE_ONLY ROUND.
# Local (this Windows workstation, 2 x Xeon E5-2690 v3, 24 cores / 48 threads,
# 64 GB RAM) launcher for building a case set-up with STAR-CCM+ 18.02.
# It only builds the set-up .sim (BuildCase_TEMPLATE.java never meshes or runs),
# but STAR-CCM+ still checks out a licence, so it needs explicit approval.
# =====================================================================
param(
    [Parameter(Mandatory = $true)][string]$CaseId,
    [string]$StarExe = '__STARCCM_EXE__',     # e.g. ...\STAR-CCM+18.02.010-R8\star\bin\starccm+.bat (verify)
    [int]$Np = 0                               # 0 = serial set-up
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot

if ($StarExe -match '__[A-Z_]+__') { throw "ABORT: replace __STARCCM_EXE__ first" }
if ($env:WIND_RUN_APPROVED -ne $CaseId) { throw "ABORT: set `$env:WIND_RUN_APPROVED='$CaseId' after written approval" }
$props = Join-Path $root "cases\$CaseId\case.properties"
if (-not (Test-Path $props)) { throw "ABORT: $props not found - run scripts/build.py first" }

$env:WIND_CASE_PROPS = $props
$env:WIND_ALLOW_BUILD = '1'
$macro = Join-Path $root 'templates\starccm\BuildCase_TEMPLATE.java'
$log = Join-Path $root "cases\$CaseId\build_setup.log"
if (Test-Path $log) { throw "ABORT: $log exists (no overwrite)" }

$starArgs = @('-batch', $macro, '-new')
if ($Np -gt 0) { $starArgs = @('-np', "$Np") + $starArgs }
& $StarExe @starArgs *> $log
"exit code $LASTEXITCODE; log: $log"
