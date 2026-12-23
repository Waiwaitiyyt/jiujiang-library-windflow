# P2 · direction δ = +30° (wind from 123.8° true, SE), Mm

Case `P1_G1R_REL_p030_U4_Mm_RL`. Same setup as the other Mm directions:

- G1R geometry, U10 = 4 m/s, z0 = 0.30 m, 0.70 m sink layer.
- Grid rebuilt in the rotated wind frame: 5.40 M cells, 2 m core, 0.33 m first cell.
- 1000 iterations, field output every 10.
- Wall time 34.9 h on 20 cpus. A first 16-cpu attempt deadlocked after iteration 1 (PETSc ILU/ASM crash). Its files are in `cases/P1_G1R_REL_p030_U4_Mm_RL/failed_cpus16_20261222/`.

Statistics are over the last 400 iterations (40 frames); K = Uh/U10.

## Checks

| Check | Result | Status |
|---|---|---|
| Mass balance | 8.53243e6 kg/s in = out; top 0 | pass |
| Window test, \|Δ\| < 0.01 between the 600–800 and 800–1000 windows | O_across passes at all heights. F_edge is still falling (−0.015 to −0.031) and fails. L_front (+0.007 to +0.017), F_centre at 5–15 m and L_back (up to 0.029) fail. | **not converged** for most patches |
| ΔK(1.5 m), 100-iteration windows | −0.08, −0.18, −0.43, −0.43, −0.60, −0.58, −0.59, −0.49, −0.55, −0.50 | sign settled since iteration 200; magnitude ±0.05 |

The flow has a slow oscillation with a period of 160–190 iterations, which is much longer than the frontage cycle at δ = 0.

| Patch, 1.5 m | Standard deviation | Range |
|---|---|---|
| O_across | 0.052 | 0.60–0.77 |
| L_back | 0.092 | 0.37–0.75 |
| F_edge | 0.020 | |
| L_front | 0.020 | |

F_edge and F_centre also drift slowly downward. More iterations would tighten the numbers, but none of the conclusions below depend on them.

## Flow character

`plan_z1p5.png` shows the street flow:

- With wind from the SE, the road and the library frontage lie in the library's own lee.
- Flow comes over and around the library's east corner, then sweeps diagonally across the road towards the north-west, past O_across and over the square.
- L_front, on the north face of the library, is in the recirculation behind the building: K ≈ 0.15 at 1.5 m and below 0.1 at 10–15 m.
- L_back, on the south face, now faces the wind and is the fastest patch aloft (K ≈ 1.05 at 15 m).

## Results (last 400 iterations)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.150 ± 0.020 | 0.683 ± 0.052 | 0.408 ± 0.020* | 0.592 ± 0.015 | 0.628 ± 0.092* |
| 5 | 0.123 ± 0.022 | 0.678 ± 0.051 | 0.367 ± 0.018* | 0.644 ± 0.021* | 0.758 ± 0.048 |
| 10 | 0.092 ± 0.028 | 0.656 ± 0.047 | 0.340 ± 0.023* | 0.695 ± 0.025* | 0.919 ± 0.027* |
| 15 | 0.071 ± 0.027 | 0.632 ± 0.044 | 0.418 ± 0.037* | 0.738 ± 0.026* | 1.053 ± 0.015* |

\* fails the window test.

- **ΔK(1.5 m):** mean −0.533, median −0.526, 10th–90th percentile −0.61 to −0.46. It is negative in 100 % of the frames.
- **ΔK at 5 / 10 / 15 m:** −0.56 / −0.56 / −0.56.
- **ΔK_F(1.5 m):** mean −0.258, minimum −0.348.

## Judgement against the P2 rule

The direction does **not reproduce** the library-side excess, by a wide margin. The opposite kerb is faster than the frontage by about 0.5 U10 at every height.

The residual iteration drift (about 0.02) and the ±0.06 mesh band are an order of magnitude smaller than this difference, so the conclusion is robust even though the window test is not passed.

δ = +30° (SE) is a clear candidate for the "does not reproduce" direction in P3: there the library shelters its own frontage.
