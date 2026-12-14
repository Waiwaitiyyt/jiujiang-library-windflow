# One-factor ablation check (generated)

| pair | declared change | geometry diff | matched case pairs | setting differences | OK |
|---|---|---|---|---|---|
| BASE vs REF | all buildings removed | removed=['LIB', 'S1', 'T1', 'T2', 'T3'] | 7 | none | PASS |
| BASE vs LOW | height of group towers only | height_changed=['T1', 'T2', 'T3'] | 2 | none | PASS |
| BASE vs REMOVE | group towers removed only | removed=['T1', 'T2', 'T3'] | 2 | none | PASS |
| BASE vs OPEN_OPP | S1 removed only | removed=['S1'] | 2 | none | PASS |
| BASE vs COMBINED | group towers and S1 removed only | removed=['S1', 'T1', 'T2', 'T3'] | 2 | none | PASS |
| BASE vs TREE | trees flag only | trees_changed=True | 2 | none | PASS |
