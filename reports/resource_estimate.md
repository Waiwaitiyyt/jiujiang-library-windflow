# Resource estimate (generated, design stage)

H = 93.6 m (max height_high over all explicit buildings in the comparison set (site_meta.json)).
Standard wind-aligned domain valid for any direction: **2136 x 1200 x 562 m** (L x W x H), volume 1.44e+09 m3.
Worst blockage over 0-355 deg (height_high): 2.11 % at delta = 50 deg (limit 3 %).
A uniform 1 m mesh of this box would need 1.44e+09 cells, so far-field coarsening is mandatory (this is NOT the planned mesh size).

| level | volume cells (low-high) | near-wall layer cells | x transition | total range |
|---|---|---|---|---|
| M_coarse | 0.27M - 4.60M | 0.10M - 0.80M | [1.2, 1.6] | **0.45M - 8.65M** |
| M_medium | 0.91M - 15.54M | 0.23M - 1.81M | [1.2, 1.6] | **1.37M - 27.76M** |
| M_fine | 3.08M - 52.44M | 0.51M - 4.07M | [1.2, 1.6] | **4.31M - 90.43M** |

Per-zone detail (M_medium):

| zone | exclusive volume (m3) | dx (m) | N low | N high |
|---|---|---|---|---|
| Z3_local | 1.4e+05 | [0.25, 0.75] | 3.33e+05 | 8.99e+06 |
| Z2_focus | 8.54e+05 | [0.75, 1.5] | 2.53e+05 | 2.02e+06 |
| Z1_block | 2.97e+07 | [2.0, 5.0] | 2.38e+05 | 3.71e+06 |
| Z0_far | 1.41e+09 | [12.0, 25.0] | 9.02e+04 | 8.15e+05 |

Low bound = coarse end of every spacing range, fewest prism layers, x1.2; high bound = fine end, most layers, x1.6.
Memory, wall time, core-hours and storage: **TBD by pilot** - no RANS run of this backend on this machine to calibrate against.
