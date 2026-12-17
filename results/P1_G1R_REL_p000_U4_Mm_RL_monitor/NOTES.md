# P1 · G1R base case (δ = 0) — finer mesh Mm and the mesh comparison with Mc

## Case setup

Case `P1_G1R_REL_p000_U4_Mm_RL`, compared against `P1_G1R_REL_p000_U4_Mc_RL_WS2`.

- **Mesh:** 4.32 M cells, 2 m in the core, 0.33 m first cell, 2 m spacing below 30 m.
- **Run:** cold start, 1500 iterations, field output every 10 (151 frames). Wall time 30.3 h on 16 cores, about 1.2 GB per rank.
- **Inflow roughness:** emulated with a 0.70 m momentum-sink layer, the depth that passed P0 on this grid (`P0_G1R_REL_p000_U4_Mm_RL_h070`).
- **Pressure smoother:** ILU/BCGS. No solver errors.

The table below uses the same statistics as `../P1_G1R_REL_p000_U4_Mc_RL_WS2_monitor/NOTES.md`: means over the last 400 iterations (40 frames), K = Uh/U10, area-mean over each patch.

## Checks (task book 6.2)

| Check | Result | Status |
|---|---|---|
| Mass balance | 8.29203e6 kg/s in = out; top 0 | pass |
| Residuals (iteration 1500) | V_x 1.9e-6; V_y 1.1e-3; V_z 5.8e-4; ε 4.2e-4; all lower than on Mc | plateau |
| Window test, 200-iteration windows (1100–1300 vs 1300–1500), \|Δ\| < 0.01 | Pass: O_across, F_edge, L_back at all heights; F_centre at 1.5 m and 5 m; L_front at 10 m and 15 m. Marginal fails: L_front 1.5 m (−0.016), L_front 5 m (−0.012), F_centre 10 m and 15 m (−0.010, −0.009 borderline). | near pass |
| ΔK(1.5 m) window means | +0.068 → +0.052. The six 200-iteration windows since iteration 300 range from +0.049 to +0.081. | wanders ±0.015 |
| Mesh sensitivity, Mc → Mm (criteria: side-patch change < 0.05 U10, ΔK change < 0.03, same sign) | ΔK at 1.5 m changes by +0.105, from −0.045 to +0.060, and **changes sign**. L_front changes +0.104 at 1.5 m and +0.073 at 5 m. | **fail** |

## Oscillation after refinement

The L_front limit cycle survives on Mm, but at half the amplitude. The period is about 60 iterations.

**L_front at 1.5 m:** K 0.83–1.05, standard deviation 0.072 (Mc: 0.60–1.01, standard deviation 0.147). The deep dips that dragged the Mc mean down are gone.

**Other patches:**
- O_across and F_edge: standard deviation ≤ 0.010.
- F_centre: slow wander, period about 210 iterations, standard deviation about 0.03.
- L_back: standard deviation 0.02–0.04, no longer drifting.

## Results: last 400 iterations

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.940 ± 0.072 (0.83–1.05) | 0.880 ± 0.006 | 0.611 ± 0.007 | 0.623 ± 0.036 | 0.273 ± 0.022 |
| 5 | 0.980 ± 0.051 | 0.835 ± 0.006 | 0.528 ± 0.005 | 0.696 ± 0.036 | 0.290 ± 0.017 |
| 10 | 1.024 ± 0.035 | 0.794 ± 0.005 | 0.548 ± 0.007 | 0.806 ± 0.031 | 0.367 ± 0.034 |
| 15 | 1.060 ± 0.046 | 0.837 ± 0.004 | 0.682 ± 0.010 | 0.932 ± 0.022 | 0.513 ± 0.036 |

± is the frame-to-frame standard deviation, not an error bar on the mean.

- **ΔK(1.5 m) = K(L_front) − K(O_across):** mean +0.060, median +0.056, 10th–90th percentile −0.039 to +0.152; positive in 72 % of frames.
- **ΔK_F(1.5 m) = K(L_front) − K(F_edge):** mean +0.329, minimum +0.212 over the window; positive in every frame.

## Mesh comparison, Mc → Mm (window means, last 400 iterations)

| Patch | z (m) | Mc | Mm | Change | < 0.05 U10? |
|---|---|---|---|---|---|
| L_front | 1.5 | 0.836 | 0.940 | +0.104 | **no** |
| L_front | 5 | 0.907 | 0.980 | +0.073 | **no** |
| L_front | 10 | 0.996 | 1.024 | +0.028 | yes |
| L_front | 15 | 1.056 | 1.060 | +0.004 | yes |
| O_across | 1.5 | 0.881 | 0.880 | −0.000 | yes |
| O_across | 5 | 0.851 | 0.835 | −0.016 | yes |
| O_across | 10 | 0.828 | 0.794 | −0.034 | yes |
| O_across | 15 | 0.887 | 0.837 | −0.049 | borderline |
| F_edge | all heights | 0.52–0.70 | 0.53–0.68 | ≤ 0.014 | yes |
| F_centre | 5–15 | | | −0.056 to −0.079 | **no** |
| L_back | 5–15 | | | +0.10 to +0.33 | **no** (library wake) |

| Metric | Mc | Mm | Change | Criterion |
|---|---|---|---|---|
| ΔK(1.5 m) | −0.045 (median +0.033) | +0.060 (median +0.056) | +0.105 | **fail** (< 0.03, same sign) |
| ΔK_F(1.5 m) | +0.222 | +0.329 | +0.107 | magnitude fails; sign holds |

## Interpretation

O_across and F_edge, on the stadium side, are already mesh-independent: they change by less than 0.02 at 1.5 m and 5 m. All the mesh sensitivity at pedestrian level sits at the library frontage.

The cause is visible in `../P1_G1R_REL_p000_U4_Mm_RL/plan_z1p5.png`. On Mm a narrow fast streak runs along the library's north face, through L_front (y = 26–34 m). This is separate from the diagonal jet that sweeps from the 中基学府 corner to the north kerb. Mc, with 3 m cells, had about 3 cells across that streak and smeared it into the oscillating jet. Mm has 4 cells across it.

The task book (5.2) asks for 0.75–1.5 m horizontal spacing in front of the library. Mm's 2 m is still coarser than that.

**Current answer to the project question for δ = 0:**
- At 1.5 m the library frontage is slightly faster than the opposite kerb: ΔK ≈ +0.06 on Mm. This is not mesh-independent, since the sign flipped between Mc and Mm.
- The frontage is clearly faster than the square edge, by 0.2–0.3 on both meshes.
- Above 10 m the library side is faster by 0.17 to 0.23 on both meshes.

## Next step

Per task book 6.2 ("加密关键通道，报告未独立的指标"), the next run is the fine level Mf: 1.33 m core, 0.22 m first cell, 7.97 M cells.

- **Estimate:** about 35 GB of RAM (from 1.2 GB per rank on Mm) and about 2.5 days on 16 cores.
- **Before Mf P1:** it needs its own P0 sink-depth calibration.
- **What it decides:** whether Mc → Mm → Mf converges for ΔK, so that ΔK can be reported with a mesh-uncertainty range. Until then ΔK(1.5 m) is reported as "not mesh-independent".
- **Stadium-side patches:** O_across and F_edge can already be used.
