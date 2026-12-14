# Read-only environment inventory for Windows hosts (task book 2.1).
# Prints tool paths and versions only. Never prints environment-variable VALUES,
# licence servers or other users' data. Launches no solver and no licensed client.
$ErrorActionPreference = 'SilentlyContinue'
"== host"; (Get-CimInstance Win32_OperatingSystem).Caption
$cs = Get-CimInstance Win32_ComputerSystem
"sockets={0} logical_cpus={1} ram_GB={2}" -f $cs.NumberOfProcessors, $cs.NumberOfLogicalProcessors, [math]::Round($cs.TotalPhysicalMemory / 1GB, 1)
(Get-CimInstance Win32_Processor | Select-Object -First 1).Name
"== disk (project drive)"; Get-PSDrive -Name (Get-Location).Drive.Name | ForEach-Object { "free_GB={0:N0} used_GB={1:N0}" -f ($_.Free / 1GB), ($_.Used / 1GB) }
"== tools on PATH"
foreach ($t in 'python', 'python3', 'py', 'gmsh', 'simpleFoam', 'blockMesh', 'snappyHexMesh', 'foamVersion', 'starccm+', 'fluent', 'mpiexec', 'mpirun', 'sbatch', 'qsub', 'bsub', 'wsl', 'git', 'abaqus', 'paraview', 'pvpython') {
    $c = Get-Command $t | Select-Object -First 1
    "{0,-14} {1}" -f $t, $(if ($c) { $c.Source } else { 'NOT_FOUND' })
}
"== installed CFD software folders"
foreach ($d in 'C:\Program Files\Siemens', 'C:\Program Files\CD-adapco', 'C:\Program Files\ANSYS Inc', 'C:\SIMULIA\Abaqus') {
    if (Test-Path $d) { Get-ChildItem $d -Directory | ForEach-Object { $_.FullName } }
}
"== STAR-CCM+ launchers"
Get-ChildItem 'C:\Program Files\Siemens\*\STAR-CCM+*\star\bin\starccm+.bat', 'C:\Program Files\Siemens\*\STAR-CCM+*\star\bin\starccm+.exe' | ForEach-Object FullName
"== bundled python interpreters (STAR-CCM+)"
Get-ChildItem 'C:\Program Files\Siemens\*\STAR-CCM+*\star\lib\python\python.exe' | ForEach-Object FullName
"== JDK 17 (for javac syntax check of macros)"
Get-ChildItem 'C:\Program Files\Siemens\*\jdk\win64\jdk17*\bin\javac.exe' | ForEach-Object FullName
"== licence-related variable NAMES present (values not shown)"
Get-ChildItem env: | Where-Object { $_.Name -match 'LICENSE|LM_|CDLMD|ANSYSLMD|PODKEY' } | ForEach-Object Name
