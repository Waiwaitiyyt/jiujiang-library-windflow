# Run several prepared Abaqus/CFD cases one after another (never two MPI jobs at once).
# Each case goes through run_abaqus_case.ps1 (solve, extract, post, monitor).
# Stops before a case if free space on the case drive is below -MinFreeGB.
#
# Watchdog: PETSc 2.3.3 in Abaqus 6.14 can crash one MPI rank ("Memory regions overlap"),
# after which the other ranks wait forever. If run.log shows a PETSC ERROR and the .sta has
# not changed for -StallMinutes, the case is killed, its outputs are moved to failed_*, and it
# is restarted from scratch with the next cpu count in -Cpus (the crash depends on the partition).
param(
    [Parameter(Mandatory = $true)][string[]]$CaseIds,
    [string[]]$Cpus = @('16'),
    [int]$MinFreeGB = 20,
    [int]$StallMinutes = 10,
    # wait until no solver and no other case wrapper is running, instead of stopping
    [switch]$WaitForIdle
)
# pwsh -File passes "a,b,c" as one string
$CaseIds = $CaseIds | ForEach-Object { $_ -split ',' } | Where-Object { $_ }
$CpuList = @($Cpus | ForEach-Object { $_ -split ',' } | Where-Object { $_ } | ForEach-Object { [int]$_ })
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root "cases\queue.log"
function Note($msg) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg" | Add-Content $log }

function Stop-Case($id) {
    # wrapper, abaqus driver, mpiexec, solver ranks and licence driver all carry the case id
    $mine = Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match [regex]::Escape($id) }
    $mine | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-Process SMACfdMain, mpiexec -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep 10
}

function Test-Hung($dir, $id) {
    $runlog = Join-Path $dir "run.log"
    $sta = Join-Path $dir "$id.sta"
    if (-not (Test-Path $runlog) -or -not (Select-String -Path $runlog -Pattern 'PETSC ERROR' -SimpleMatch -Quiet)) { return $false }
    $last = if (Test-Path $sta) { (Get-Item $sta).LastWriteTime } else { (Get-Item $runlog).LastWriteTime }
    return ((Get-Date) - $last).TotalMinutes -gt $StallMinutes
}

if ($WaitForIdle) {
    Note "queue waiting for the running case to finish"
    while ((Get-Process SMACfdMain -ErrorAction SilentlyContinue) -or
           (Get-CimInstance Win32_Process -Filter "Name='pwsh.exe'" | Where-Object { $_.CommandLine -match 'run_abaqus_case\.ps1' })) {
        Start-Sleep 60
    }
}
Note "queue start: $($CaseIds -join ', ') (cpus $($CpuList -join '/'))"
foreach ($id in $CaseIds) {
    $dir = Join-Path $root "cases\$id"
    $done = $false
    for ($attempt = 0; $attempt -lt $CpuList.Count -and -not $done; $attempt++) {
        $n = $CpuList[$attempt]
        $free = (Get-PSDrive (Split-Path -Qualifier $root).TrimEnd(':')).Free / 1GB
        if ($free -lt $MinFreeGB) { Note ("STOP before {0}: only {1:N0} GB free" -f $id, $free); Note "queue end"; exit 1 }
        if (Get-Process SMACfdMain -ErrorAction SilentlyContinue) { Note "STOP before ${id}: another solver is running"; Note "queue end"; exit 1 }
        Note ("start {0} on {1} cpus ({2:N0} GB free)" -f $id, $n, $free)
        $p = Start-Process pwsh -PassThru -WindowStyle Hidden -WorkingDirectory $root -ArgumentList @(
            '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', (Join-Path $PSScriptRoot 'run_abaqus_case.ps1'),
            '-CaseId', $id, '-Cpus', "$n") -RedirectStandardOutput (Join-Path $dir 'queue_run.log') -RedirectStandardError (Join-Path $dir 'queue_run.err')
        $hung = $false
        while (-not $p.HasExited) {
            Start-Sleep 120
            if (Test-Hung $dir $id) { $hung = $true; break }
        }
        if ($hung) {
            Stop-Case $id
            $failed = Join-Path $dir ("failed_cpus{0}_{1}" -f $n, (Get-Date -Format 'yyyyMMdd_HHmm'))
            New-Item -ItemType Directory $failed | Out-Null
            Get-ChildItem $dir -File | Where-Object { $_.Name -notin 'case_meta.json', 'grid.npz', "$id.inp" } | Move-Item -Destination $failed
            Note "HUNG $id on $n cpus (PETSC ERROR, .sta stale > $StallMinutes min): killed, outputs moved to $(Split-Path -Leaf $failed)"
            continue
        }
        $sum = Join-Path $dir "run_summary.txt"
        $exit = if (Test-Path $sum) { (Select-String -Path $sum -Pattern 'solver exit=\S+' | Select-Object -First 1).Matches.Value } else { "no run_summary" }
        Note "done $id ($exit)"
        $done = $true
    }
    if (-not $done) { Note "GIVE UP on ${id}: every cpu count in the list hung"; Note "queue end"; exit 1 }
}
Note "queue end"
