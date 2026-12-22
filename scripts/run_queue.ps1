# Run several prepared Abaqus/CFD cases one after another (never two MPI jobs at once).
# Each case goes through run_abaqus_case.ps1 (solve, extract, post, monitor).
# Stops before a case if free space on the case drive is below -MinFreeGB.
param(
    [Parameter(Mandatory = $true)][string[]]$CaseIds,
    [int]$Cpus = 16,
    [int]$MinFreeGB = 20,
    # wait until no solver and no other case wrapper is running, instead of stopping
    [switch]$WaitForIdle
)
# pwsh -File passes "a,b,c" as one string
$CaseIds = $CaseIds | ForEach-Object { $_ -split ',' } | Where-Object { $_ }
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root "cases\queue.log"
function Note($msg) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Add-Content $log }

if ($WaitForIdle) {
    Note "queue waiting for the running case to finish"
    while ((Get-Process SMACfdMain -ErrorAction SilentlyContinue) -or
           (Get-CimInstance Win32_Process -Filter "Name='pwsh.exe'" | Where-Object { $_.CommandLine -match 'run_abaqus_case\.ps1' })) {
        Start-Sleep 60
    }
}
Note "queue start: $($CaseIds -join ', ')"
foreach ($id in $CaseIds) {
    $free = (Get-PSDrive (Split-Path -Qualifier $root).TrimEnd(':')).Free / 1GB
    if ($free -lt $MinFreeGB) { Note ("STOP before {0}: only {1:N0} GB free" -f $id, $free); break }
    if (Get-Process SMACfdMain -ErrorAction SilentlyContinue) { Note "STOP before ${id}: another solver is running"; break }
    Note ("start {0} ({1:N0} GB free)" -f $id, $free)
    & pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "run_abaqus_case.ps1") -CaseId $id -Cpus $Cpus *>> (Join-Path $root "cases\$id\queue_run.log")
    $sum = Join-Path $root "cases\$id\run_summary.txt"
    $exit = if (Test-Path $sum) { (Select-String -Path $sum -Pattern 'solver exit=\S+' | Select-Object -First 1).Matches.Value } else { "no run_summary" }
    Note "done $id ($exit)"
}
Note "queue end"
