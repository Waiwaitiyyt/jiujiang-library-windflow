# P2 · direction δ = +60° (wind from 153.8° true, SSE), Mm

## Case

`P1_G1R_REL_p060_U4_Mm_RL` uses the same setup as the other Mm directions:

- G1R geometry, U10 = 4 m/s, z0 = 0.30 m, 0.70 m sink layer.
- The grid is rebuilt in the rotated wind frame: 5.22 M cells, 2 m core, 0.33 m first cell.
- 1000 iterations, with field output every 10.

The result comes from the **third attempt**: 20 cpus, started 26 Dec at 02:08, wall time 32.3 h. The two earlier attempts hung with the PETSc 2.3.3 "Memory regions overlap" crash:

| Attempt | Hung at | Crash location | Files |
|---|---|---|---|
| 20 cpus | iteration 126 | rank 18, `PCSetUp_ASM` | `failed_cpus20_20261225/` |
| 18 cpus | iteration 452 | rank 15; caught by the queue watchdog | `failed_cpus18_20261226_0208/` |

Every attempt starts from scratch with the same deck, so the result does not depend on the failed runs.

Statistics are taken over the last 400 iterations (40 frames); K = Uh/U10.

## Checks

| Check | Result | Status |
|---|---|---|
| Mass balance | 8.73642e6 kg/s in = out; top 0 | pass |
| Window test (600–800 vs 800–1000) | Only F_edge passes at every height. The changes elsewhere are: L_front 1.5 m −0.087 and 5 m −0.053; O_across 1.5 m +0.050; F_centre −0.025 to −0.039; L_back up to +0.035. | **not converged** |
| ΔK(1.5 m), 100-iteration windows | −0.10, −0.19, +0.04, +0.21, +0.04, +0.02, −0.04, −0.05, −0.21, −0.15 | wanders between −0.21 and +0.21; no settled value |

## Flow character

The flow is **unsteady and not converged at pedestrian level**. L_front at 1.5 m swings irregularly between 0.16 and 0.41 (standard deviation 0.071) with no clear period. The other patches show slow swings with periods of about 120–260 iterations.

`plan_z1p5.png` shows why. With the wind from SSE, the approach flow crosses the library block and the dense housing to its south before it reaches the road, so the whole street lies in a broad sheltered zone:

- K is about 0.3–0.45 on both kerbs and over the square.
- L_front is in the library's near wake. It is calm aloft (K ≈ 0.05 at 10 m) and gusty near the ground.
- The only fast streams are the gaps to the east of the library, where flow turns into the road.

## Results (last 400 iterations)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.288 ± 0.071* | 0.400 ± 0.040* | 0.342 ± 0.032 | 0.296 ± 0.014* | 0.282 ± 0.028* |
| 5 | 0.133 ± 0.043* | 0.417 ± 0.032* | 0.371 ± 0.027 | 0.322 ± 0.016* | 0.313 ± 0.032* |
| 10 | 0.045 ± 0.016 | 0.432 ± 0.021* | 0.405 ± 0.022 | 0.359 ± 0.019* | 0.355 ± 0.031 |
| 15 | 0.068 ± 0.021* | 0.441 ± 0.014 | 0.435 ± 0.018 | 0.404 ± 0.022* | 0.351 ± 0.038* |

\* fails the window test.

| Quantity | Value |
|---|---|
| ΔK(1.5 m) | mean −0.112, median −0.115, 10th–90th percentile −0.24 to −0.01, negative in 90 % of frames |
| ΔK at 5 / 10 / 15 m | −0.28 / −0.39 / −0.37 |
| ΔK_F(1.5 m) | mean −0.054, minimum −0.207 |

## Judgement against the P2 rule

The direction **does not reproduce** the library-side excess.

- At 1.5 m the opposite kerb is faster in 90 % of frames, by about 0.11 on average. The magnitude is uncertain because the run has not converged, but the sign is consistent with every other height.
- At 5–15 m the opposite side is faster by 0.28–0.39. The frontage is in the library's own wake there.

Like δ = +30°, wind from the south-east quadrant shelters the library frontage. +30° is the cleaner "does not reproduce" case for P3: its ΔK of −0.53 is large and settled, whereas the +60° run is unsteady and calm on both kerbs.
