#!/bin/bash
# Read-only environment inventory for a Linux login node (task book 2.1).
# Prints tool paths / module names only; no env values, no licence servers,
# no other users' jobs. Skips any command that does not exist.
pwd
uname -srm
df -h . | tail -n +1
for tool in python3 module sbatch squeue qsub qstat bsub bjobs \
            foamVersion foamRun simpleFoam blockMesh snappyHexMesh \
            checkMesh starccm+ fluent gmsh mpirun srun
do
    command -v "$tool" 2>/dev/null || true
done
if command -v module >/dev/null 2>&1; then
    module -t list 2>&1
    module -t avail 2>&1 | grep -Ei 'openfoam|star-?ccm|ansys|fluent|gmsh|mpi|python' | head -80
fi
if command -v sinfo >/dev/null 2>&1; then
    sinfo -s 2>/dev/null | head -20          # partitions only
fi
