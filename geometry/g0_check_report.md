# G0 geometry check (generated)

Overall: **PASS**

| id | group | h (m) | vertices | area (m2) | winding in | open edges | non-manifold | degenerate | volume = area*h | self-intersections | duplicate vertices |
|---|---|---|---|---|---|---|---|---|---|---|---|
| LIB | library | 27 | 4 | 3758.0 | CCW | 0 | 0 | 0 | True | none | none |
| T1 | towers | 78 | 4 | 1257.0 | CCW | 0 | 0 | 0 | True | none | none |
| T2 | towers | 78 | 4 | 948.0 | CCW | 0 | 0 | 0 | True | none | none |
| T3 | towers | 60 | 4 | 954.0 | CCW | 0 | 0 | 0 | True | none | none |
| S1 | opposite | 16 | 4 | 2381.5 | CCW | 0 | 0 | 0 | True | none | none |

Bounding box [xmin,xmax,ymin,ymax,zmin,zmax] (m): [-37.0, 168.0, -108.0, 131.0, 0.0, 78.0]

## Pairwise clearance

| pair | overlap | min gap (m) |
|---|---|---|
| LIB-T1 | False | 24.43 |
| LIB-T2 | False | 56.70 |
| LIB-T3 | False | 68.00 |
| LIB-S1 | False | 87.28 |
| T1-T2 | False | 32.14 |
| T1-T3 | False | 91.53 |
| T1-S1 | False | 81.38 |
| T2-T3 | False | 36.00 |
| T2-S1 | False | 138.99 |
| T3-S1 | False | 197.44 |

## Gaps < 60 m vs Z3 local cell size [0.25, 0.75] m (target >= 10 cells across)

| pair | gap (m) | cells at fine / coarse dx | >= 10 at coarse dx |
|---|---|---|---|
| LIB-T1 | 24.43 | [97.708, 32.569] | True |
| LIB-T2 | 56.70 | [226.784, 75.595] | True |
| T1-T2 | 32.14 | [128.56, 42.853] | True |
| T2-T3 | 36.00 | [144.0, 48.0] | True |

## Patches

| patch | rect [xmin,xmax,ymin,ymax] | size (m) | overlaps footprints |
|---|---|---|---|
| L_front | [-25, 0, 29, 37] | [25, 8] | none |
| O_across | [-25, 0, 80, 88] | [25, 8] | none |
| F_edge | [-35, -15, 103, 115] | [20, 12] | none |
| F_centre | [-82, -62, 159, 179] | [20, 20] | none |
| L_back | [-20, 0, -57, -45] | [20, 12] | none |

Errors: none

Warnings: none

Note: G0 is a concept model for pipeline testing. It is NOT survey data.
