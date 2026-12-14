# STAR-CCM+ 18.02 macro template

`BuildCase_TEMPLATE.java` reads `cases/<case_id>/case.properties` (written by `scripts/build.py`) and builds a **set-up only** `.sim`: wind-aligned domain, STL buildings, boolean subtraction, physics, ABL field functions, and volumetric controls. It never meshes, never runs, and refuses to overwrite.

Status:
- javac 17.0.4.1 compile check against the local STAR-CCM+ 18.02.010-R8 jars: **passes**. Warnings: `setBasis0/1` is deprecated, and there are raw-type `NeoObjectVector` warnings.
- Executed inside STAR-CCM+: **never**.
- Step 8 is still a TODO: block surface split, region and boundary assignment, rough wall, probe point set, and monitors. Record these once in the GUI on a throw-away .sim, then paste them in.

Compile check, which does not launch STAR or use a licence:
```powershell
$jr='C:\Program Files\Siemens\18.02.010-R8\STAR-CCM+18.02.010-R8'
$javac='C:\Program Files\Siemens\18.02.010-R8\jdk\win64\jdk17.0.4.1\bin\javac.exe'
& $javac -proc:none -Xlint:deprecation -cp "$jr\star\lib\java\platform\modules\ext\*;$jr\star\lib\java\platform\core\*;$jr\star\lib\java\platform\lib\*;$jr\star\lib\java\platform\modules\*" -d $env:TEMP\wind_javac templates\starccm\BuildCase_TEMPLATE.java
```

The ABL inlet uses field functions with the same formulas as `scripts/windlib/abl.py`. `cases/<id>/inlet_local.csv` holds the same profile as a table, for cross-checking after the set-up is built.
