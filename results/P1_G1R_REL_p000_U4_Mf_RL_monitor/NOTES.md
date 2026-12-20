# P1 · G1R base case (δ = 0) — fine mesh Mf and the three-level mesh comparison

## Case setup

Case `P1_G1R_REL_p000_U4_Mf_RL`.

- **Mesh:** 7.97 M cells, 1.33 m in the core, 0.22 m first cell, 1.33 m spacing below 30 m.
- **Run:** cold start, 1000 iterations, field output every 10 (101 frames). Wall time 55.9 h on 16 cores, about 2.2 GB per rank and about 47 GB of RAM in total.
- **Inflow roughness:** emulated with a 0.47 m momentum-sink layer, the depth that passed P0 on this grid (`P0_G1R_REL_p000_U4_Mf_RL_h047`: |dU| ≤ 0.6 %, |dk| ≤ 4.1 %).

The statistics follow `../P1_G1R_REL_p000_U4_Mm_RL_monitor/NOTES.md`: last 400 iterations (40 frames), K = Uh/U10, area-mean over each patch.

## Checks (task book 6.2)

| Check | Result | Status |
|---|---|---|
| Mass balance | 8.29198e6 kg/s in = out; top 0 | pass |
| Residuals (iteration 1000) | V_x 1.0e-6; V_y 5.2e-4; V_z 5.7e-4; ε 2.5e-4; the lowest of the three levels | plateau |
| Window test, 200-iteration windows (600–800 vs 800–1000), \|Δ\| < 0.01 | L_front, O_across, F_edge, L_back pass at every height; the largest \|Δ\| is 0.008. F_centre fails at 5, 10 and 15 m (−0.014 to −0.026) and is still relaxing, by about −0.01 per 100 iterations. | pass except F_centre |
| ΔK(1.5 m) window means | +0.006 → +0.003 | pass |

## Oscillation

The L_front limit cycle is still present. Its period is longer, about 90–100 iterations (Mc about 50, Mm about 60), and its amplitude sits between the other two levels.

**L_front at 1.5 m:** K 0.71–1.00, standard deviation 0.095 (Mm 0.072, Mc 0.147).

**Other patches:**
- O_across and L_back at 1.5 m: standard deviation ≤ 0.007.
- F_edge at 10–15 m: a slow swing with a period of about 300 iterations, standard deviation about 0.02. The window test still passes.

## Results (Mf, last 400 iterations)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.859 ± 0.095 (0.71–1.00) | 0.854 ± 0.007 | 0.548 ± 0.006 | 0.797 ± 0.014* | 0.179 ± 0.006 |
| 5 | 0.903 ± 0.063 | 0.820 ± 0.007 | 0.558 ± 0.015 | 0.889 ± 0.013* | 0.225 ± 0.010 |
| 10 | 0.957 ± 0.051 | 0.812 ± 0.006 | 0.663 ± 0.022 | 0.989 ± 0.014* | 0.349 ± 0.015 |
| 15 | 1.005 ± 0.064 | 0.903 ± 0.010 | 0.820 ± 0.020 | 1.071 ± 0.016* | 0.523 ± 0.016 |

± is the frame-to-frame standard deviation.

\* fails the window test; still relaxing.

## Three-level mesh comparison (task book 6.2: side patches change < 0.05 U10, ΔK change < 0.03, same sign)

### ΔK at 1.5 m

| Level | Core / first cell | ΔK(1.5 m) mean | Median | 10th–90th percentile | Frames > 0 | ΔK_F(1.5 m) mean (minimum) |
|---|---|---|---|---|---|---|
| Mc | 3 m / 0.5 m | −0.045 | +0.033 | −0.28 to +0.13 | 60 % | +0.222 (−0.03) |
| Mm | 2 m / 0.33 m | +0.060 | +0.056 | −0.04 to +0.15 | 72 % | +0.329 (+0.21) |
| Mf | 1.33 m / 0.22 m | +0.005 | +0.015 | −0.13 to +0.12 | 55 % | +0.311 (+0.15) |

**ΔK(1.5 m)** changes by +0.105 from Mc to Mm and by −0.055 from Mm to Mf.
- It oscillates with refinement and does not converge monotonically, so a Richardson extrapolation or GCI is not applicable.
- The three-level spread is ±0.053 around +0.007, and every level lies inside [−0.05, +0.06].
- The criterion (change < 0.03, same sign) **fails**.

**ΔK_F(1.5 m)** changes by −0.018 from Mm to Mf (< 0.03), with the same sign at all three levels. It **passes** for Mm → Mf.

### Side patches, Mm → Mf (window means)

| Patch | 1.5 m | 5 m | 10 m | 15 m |
|---|---|---|---|---|
| L_front | **−0.081** | **−0.077** | **−0.067** | **−0.055** |
| O_across | −0.026 | −0.015 | +0.018 | **+0.065** |
| F_edge | **−0.063** | +0.030 | **+0.115** | **+0.137** |
| F_centre | **+0.174** | **+0.193** | **+0.183** | **+0.139** |
| L_back | **−0.094** | **−0.065** | −0.019 | +0.011 |

Bold means the change is ≥ 0.05 U10, which fails the criterion.

The flow over the stadium, F_edge and F_centre, became mesh-sensitive on Mf, although it had been stable from Mc to Mm.

`plan_z1p5.png` (Mf) shows the cause. The diagonal jet from the 中基学府 corner now fans out more broadly over the field, which raises F_centre and lowers F_edge at 1.5 m. The streak along the library's north face that Mm resolved is weaker on Mf, so L_front falls back to about the O_across level.

F_centre and F_edge at 10–15 m are also still relaxing or swinging slowly after 1000 iterations. Part of their Mm → Mf change is therefore incomplete convergence on Mf, not mesh dependence.

## What can be said for δ = 0 (along-street wind from ESE)

1. **Library frontage vs opposite kerb at 1.5 m:**
   - no resolvable difference, ΔK = 0.00 ± 0.06 across the three meshes;
   - the sign is mesh-dependent;
   - the library side is not persistently windier in this direction.
2. **Library frontage vs square edge:**
   - the frontage is consistently faster, ΔK_F = +0.22 to +0.33;
   - this is mesh-converged within the task-book criterion between Mm and Mf.
3. **Higher up:**
   - at 5–15 m L_front exceeds O_across on every mesh: by +0.06 to +0.23, and by +0.08 to +0.15 on Mf;
   - the library side is faster aloft, a robust result.
4. **Unsteadiness:**
   - the steady-RANS limit cycle at the frontage is present on every mesh;
   - at pedestrian height its amplitude (frame standard deviation 0.07–0.15) is larger than the mean ΔK;
   - a URANS/LES check would be the proper next step if the frontage signal matters.

## Recommendation for P2 (directions)

Mesh independence of ΔK(1.5 m) is not reached even at Mf.

**Proposed approach:**
- Screen the five remaining directions (−60, −30, +30, +60, 180) on **Mm**, with 1000 iterations and output every 10. That is about 20 h each, against about 56 h on Mf.
- Apply a numerical-uncertainty band of ±0.06 on ΔK, from this comparison: a direction "reproduces" the observed library-side excess only if ΔK(1.5 m) > +0.06 on Mm.
- Confirm on Mf only the representative directions chosen for P3.
