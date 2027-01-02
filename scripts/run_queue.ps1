# Run several prepared Abaqus/CFD cases one after another (never two MPI jobs at once).
# Each case goes through run_abaqus_case.ps1 (solve, extract, post, monitor).
# Stops before a case if free space on the case drive is below -MinFreeGB.
#
# Watchdog: PETSc 2.3.3 in Abaqus 6.14 can crash one MPI rank ("Memory regions overlap"),
# after which the other ranks wait forever. If run.log shows a PETSC ERROR and the .sta has
# not changed for -StallMinutes, the case is killed, its outputs are moved to failed_*, and it
# is restarted from scratch with the next cpu count in -Cpus (the crash depends on the partition).
# A run whose solver exits with an error is retried the same way.
param(
    [Parameter(Mandatory = $true)][string[]]$CaseIds,
    [string[]]$Cpus = @('16'),
    [int]$MinFreeGB = 20,
    [int]$StallMinutes = 10,
    # wait until no solver and no other case wrapper is running, instead of stopping; a case that
    # is already running is watched meanwhile and, if it hangs, killed and queued first
    [switch]$WaitForIdle
)
# pwsh -File passes "a,b,c" as one string
$CaseIds = @($CaseIds | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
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

function Move-Failed($dir, $id, $label) {
    # keep the build inputs (deck, grid, meta and the monitor element set it includes)
    $keep = 'case_meta.json', 'grid.npz', "$id.inp", 'monitor_elset.inp', 'monitor_labels.npy'
    $failed = Join-Path $dir ("failed_{0}_{1}" -f $label, (Get-Date -Format 'yyyyMMdd_HHmm'))
    New-Item -ItemType Directory $failed | Out-Null
    Get-ChildItem $dir -File | Where-Object { $_.Name -notin $keep } | Move-Item -Destination $failed
    return (Split-Path -Leaf $failed)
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
    while ($true) {
        $w = Get-CimInstance Win32_Process -Filter "Name='pwsh.exe'" | Where-Object { $_.CommandLine -match 'run_abaqus_case\.ps1' } | Select-Object -First 1
        if (-not $w -and -not (Get-Process SMACfdMain -ErrorAction SilentlyContinue)) { break }
        if ($w -and $w.CommandLine -match '-CaseId\s+(\S+)') {
            $rid = $Matches[1]
            $rdir = Join-Path $root "cases\$rid"
            if (Test-Hung $rdir $rid) {
                Stop-Case $rid
                $f = Move-Failed $rdir $rid 'adopted'
                Note "HUNG $rid (running before this queue started): killed, outputs moved to $f; queued first"
                $CaseIds = @($rid) + @($CaseIds | Where-Object { $_ -ne $rid })
            }
        }
        Start-Sleep 120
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
            $f = Move-Failed $dir $id "cpus$n"
            Note "HUNG $id on $n cpus (PETSC ERROR, .sta stale > $StallMinutes min): killed, outputs moved to $f"
            continue
        }
        $sum = Join-Path $dir "run_summary.txt"
        $exit = if (Test-Path $sum) { (Select-String -Path $sum -Pattern 'solver exit=\S+' | Select-Object -First 1).Matches.Value } else { "no run_summary" }
        if ($exit -ne 'solver exit=0') {
            $f = Move-Failed $dir $id "cpus$n"
            Note "FAILED $id on $n cpus ($exit): outputs moved to $f"
            continue
        }
        Note "done $id ($exit)"
        $done = $true
    }
    if (-not $done) { Note "GIVE UP on ${id}: every cpu count in the list failed"; Note "queue end"; exit 1 }
}
Note "queue end"
