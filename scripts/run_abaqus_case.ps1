# Run one Abaqus/CFD case end-to-end: solve -> extract ODB -> post-process.
# Usage: pwsh scripts/run_abaqus_case.ps1 -CaseId <id> [-Cpus 4]
# Uses the UWA Abaqus licence configured in C:\SIMULIA\Abaqus\6.14-1\SMA\site\abaqus_v6.env.
param([Parameter(Mandatory = $true)][string]$CaseId, [int]$Cpus = 4)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root "cases\$CaseId"
$abq = 'C:\SIMULIA\Abaqus\Commands\abaqus.bat'
$py = 'C:\Program Files\Siemens\19.02.013\STAR-CCM+19.02.013\star\lib\python\python.exe'
if (Test-Path (Join-Path $dir "$CaseId.odb")) { throw "ABORT: $CaseId.odb exists (no overwrite)" }
Push-Location $dir
try {
    $t = Get-Date
    & $abq "job=$CaseId" "cpus=$Cpus" interactive ask_delete=OFF *> run.log
    "solver exit=$LASTEXITCODE wall=$([int]((Get-Date) - $t).TotalSeconds)s" | Tee-Object -FilePath run_summary.txt
} finally { Pop-Location }
Push-Location $root
try {
    & $abq python scripts\abaqus_odb_extract.py "cases\$CaseId" $CaseId *>> (Join-Path $dir run_summary.txt)
    & $py -X utf8 -B scripts\abaqus_cfd.py post --case-id $CaseId *>> (Join-Path $dir run_summary.txt)
    if ($CaseId -notlike 'P0_*') {
        # task book 6.2 window test on the patch velocities of every saved frame
        & $py -X utf8 -B scripts\abaqus_cfd.py monitor --case-id $CaseId --prepare *>> (Join-Path $dir run_summary.txt)
        & $abq python scripts\abaqus_odb_extract.py "cases\$CaseId" $CaseId monitor *>> (Join-Path $dir run_summary.txt)
        & $py -X utf8 -B scripts\abaqus_cfd.py monitor --case-id $CaseId *>> (Join-Path $dir run_summary.txt)
    }
} finally { Pop-Location }
