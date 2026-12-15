# P1 · G1R base case (δ = 0, Mc) — iteration convergence

Case `P1_G1R_REL_p000_U4_Mc_RL_WS2`. The case continues the base case on the same Mc grid (2.57 M cells) and runs 1000 more iterations. The total is about 2860 iterations since the cold start:

- cold start: 1500 iterations;
- `_WS`: 360 iterations, from the cold-start iteration 1500 (interim monitor in `../P1_G1R_REL_p000_U4_Mc_RL_WS_monitor`);
- `_WS2`: 1000 iterations, from the `_WS` iteration 360.

Fields were written every 10 iterations, so the monitor has 101 frames. Wall time was 8.1 h on 16 cores.

The pressure smoother is ILU/BCGS. The original ICC smoother of PETSc 2.3.3 crashed one MPI rank and hung the job twice. Velocity, k and ε are carried over between warm starts, but pressure is not, so each restart has a short transient at its start.

## Checks against task book 6.2

| Check | Result | Status |
|---|---|---|
| Mass balance | inflow 8.29209e6 kg/s = outflow; top 0 | pass |
| Residuals (iteration 1000) | V_x 2.5e-6; V_y 1.6e-3; V_z 9.3e-4; ε 6.4e-4; flat | plateau, set by the oscillation below |
| Window test: last two 200-iteration windows (600–800 vs 800–1000), \|Δ\| < 0.01 | L_front, O_across, F_edge pass at all four heights (largest \|Δ\| 0.006). F_centre fails at all heights (Δ 0.017–0.063). L_back fails at 5, 10 and 15 m (Δ 0.017–0.034). | **pass for the decision patches**; fail for F_centre and L_back |
| ΔK(1.5 m) window means | −0.042 (prev) → −0.048 (last); all five 200-iteration windows −0.038 to −0.048 | pass |
| ΔK_F(1.5 m) window means | +0.224 → +0.219; all windows +0.219 to +0.228 | pass |

## The flow does not settle: a periodic oscillation at the library frontage

The steady solver settles into a limit cycle instead of a fixed point (see `monitor.png`).

**L_front (all heights).**
- Regular oscillation with a period of about 50 iterations; the `_WS` monitor at 20-iteration sampling suggested about 60.
- At 1.5 m, K swings between 0.60 and 1.01. The swing is asymmetric: K stays near 0.95–1.0 most of the time and drops briefly to about 0.6.
- Over the last 400 iterations at 1.5 m: mean 0.836, median 0.902, standard deviation 0.147.
- The swing shrinks with height. Standard deviation is 0.098 at 5 m, 0.070 at 10 m and 0.087 at 15 m.

**O_across and F_edge.**
- Ripple at the same period, but small: standard deviation ≤ 0.011 and peak-to-peak ≤ 0.04.
- These two patches are converged in every practical sense.

**F_centre.**
- Slow wander over 100–200 iterations. At 1.5 m the window means run 0.68 → 0.70 → 0.71 → 0.64 → 0.70.
- This is wander, not a trend.

**L_back.**
- Noisy, standard deviation 0.03–0.05. It drifts downward at 5–10 m: at 10 m the window means fall from 0.20 to 0.13 over the run.
- L_back is in the library's lee wake, where steady RANS is least reliable.

The oscillation is phase-locked across L_front heights and appears weakly at O_across. This points to a shedding or flapping structure: the jet from the 中基学府 corner across the road, interacting with the library frontage. It is not a numerical drift. A steady RANS run cannot remove it. The defensible quantities are window statistics, not a final-iteration snapshot.

## Results: last 400 iterations (40 frames; K = Uh/U10, area mean)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.836 ± 0.147 (0.60–1.01) | 0.881 ± 0.011 | 0.614 ± 0.011 | 0.667 ± 0.044* | 0.235 ± 0.046* |
| 5 | 0.907 ± 0.098 | 0.851 ± 0.010 | 0.521 ± 0.003 | 0.767 ± 0.044* | 0.188 ± 0.051* |
| 10 | 0.996 ± 0.070 | 0.828 ± 0.009 | 0.552 ± 0.008 | 0.885 ± 0.034* | 0.142 ± 0.033* |
| 15 | 1.056 ± 0.087 | 0.887 ± 0.006 | 0.696 ± 0.011 | 0.988 ± 0.019* | 0.184 ± 0.051* |

± is the frame-to-frame standard deviation over the window, not an error bar on the mean.

\* fails the window test; indicative only.

### Key differences at 1.5 m

**ΔK = K(L_front) − K(O_across).**
- Mean −0.045, median +0.033, 10th–90th percentile −0.28 to +0.13.
- 60 % of frames are positive.
- The window mean is stable at about −0.04, but its sign is not robust: the time-mean is negative only because of the short dips to 0.6.
- **Conclusion.** At pedestrian height the library frontage and the opposite kerb have practically the same wind speed in this case: |ΔK| ≲ 0.05, well inside the oscillation.
- The cold-start snapshot ΔK = −0.098 (iteration 1500, `../P1_G1R_REL_p000_U4_Mc_RL/NOTES.md`) caught a dip. The earlier statement there that "the sign is stable" is withdrawn.

**ΔK_F = K(L_front) − K(F_edge).**
- Mean +0.222 (standard deviation 0.157); the window means are stable.
- K(L_front) almost never falls below K(F_edge): its lowest frame is 0.60, against F_edge's 0.61.
- The library frontage is clearly windier than the square edge. This is robust.

**Above 10 m.** The library side is faster than the opposite side (L_front − O_across ≈ +0.17 at both 10 and 15 m), consistent with the cold-start result.

## Consequences for the next steps

- The Mc base case is iteration-converged for the decision metrics in the task-book sense, using window means. That holds only with ≥ 400 iterations of field output every 10 iterations.
- The finer-mesh (Mm) and direction (P2) runs therefore use the same protocol:
  - output every 10 iterations;
  - report window mean, median and spread;
  - never quote a single frame.
- Whether the frontage oscillation survives mesh refinement is the first thing to check on Mm. Its amplitude decides whether the ΔK sign can be resolved at all with steady RANS.

Files: `monitor.json` (per-frame series and window statistics), `monitor.png`, `../P1_G1R_REL_p000_U4_Mc_RL_WS2/` (post-processing of the final frame, iteration 1000, which is a snapshot near an L_front peak: K = 0.904).
