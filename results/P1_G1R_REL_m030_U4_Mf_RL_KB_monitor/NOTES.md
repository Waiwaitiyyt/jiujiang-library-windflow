# δ = −30° (wind from 63.8° true, ENE): Mf with the key-feature core box, and the three-run mesh check

## Case

Case `P1_G1R_REL_m030_U4_Mf_RL_KB` (`build --core key`). Mesh: 7.77 M cells, 1.33 m core, 0.22 m first cell, 1.33 m spacing below 30 m.

- Sink layer: 0.47 m, as calibrated by P0 Mf.
- Run: 1000 iterations, field output every 20 iterations.
- Resources: 54.7 h wall time on 16 cpus, about 53 GB of RAM (about 4.5 GB free, no sustained paging).

Statistics are taken over the last 400 iterations (20 frames); K = Uh/U10.

## Checks

| Check | Result | Status |
|---|---|---|
| Mass balance | 9.00511e6 kg/s in = out; top 0 | pass |
| Window test (600–800 vs 800–1000) | L_front and F_edge pass at every height; L_front's largest difference is 0.002. O_across passes at 1.5–10 m; at 15 m it changes by −0.011. F_centre passes at 1.5–10 m; at 15 m it changes by −0.012. L_back fails at 1.5–10 m (up to 0.018). | converged for the decision patches |
| ΔK(1.5 m), 200-iteration windows | +0.136, +0.118, +0.110, +0.113, +0.112 | settled |

The flow at the frontage is steady. At 1.5 m the frame standard deviation is 0.003 for L_front and 0.002 for O_across.

## Results (Mf, key box)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 1.024 | 0.911 | 0.724 | 0.418 | 0.117* |
| 5 | 1.097 | 0.910 | 0.648 | 0.419 | 0.087* |
| 10 | 1.124 | 0.897 | 0.563 | 0.435 | 0.093* |
| 15 | 1.144 | 0.886* | 0.531 | 0.492* | 0.261 |

\* fails the window test.

- ΔK(1.5 m) = **+0.113**. The median is +0.113 and the 10th–90th percentile range is +0.108 to +0.117; every frame is positive.
- ΔK at 5, 10 and 15 m is +0.19, +0.23 and +0.26.
- ΔK_F(1.5 m) is +0.299; its minimum over the frames is +0.292.

## Three-run comparison at δ = −30

| | Mm, standard box | Mm, key box | Mf, key box | Mm→Mf change (key box) | Task book criterion |
|---|---|---|---|---|---|
| L_front 1.5 m | 0.985 | 0.846 | 1.024 | **+0.177** | < 0.05 fails |
| L_front 5 / 10 / 15 m | 1.104 / 1.138 / 1.159 | 1.066 / 1.130 / 1.153 | 1.097 / 1.124 / 1.144 | +0.031 / −0.006 / −0.009 | pass |
| O_across 1.5 / 5 / 10 / 15 m | 0.934 / 0.911 / 0.874 / 0.851 | 0.930 / 0.918 / 0.899 / 0.886 | 0.911 / 0.910 / 0.897 / 0.886 | −0.019 / −0.008 / −0.003 / −0.001 | pass |
| F_edge 1.5 / 5 / 10 / 15 m | 0.766 / 0.663 / 0.567 / 0.525 | 0.765 / 0.667 / 0.559 / 0.505 | 0.724 / 0.648 / 0.563 / 0.531 | −0.040 / −0.019 / +0.004 / +0.026 | pass |
| F_centre 1.5–10 m | 0.36–0.38 | 0.33–0.36 | 0.42–0.44 | +0.07 to +0.09 | fails |
| L_back | 0.10–0.24 | 0.33–0.59 | 0.09–0.26 | −0.21 to −0.44 | fails (unsteady wake) |
| **ΔK(1.5 m)** | **+0.051** | **−0.083** | **+0.113** | **+0.196**, sign changes | < 0.03, same sign: fails |
| ΔK 5 / 10 / 15 m | +0.19 / +0.26 / +0.31 | +0.15 / +0.23 / +0.27 | +0.19 / +0.23 / +0.26 | +0.04 / −0.00 / −0.01 | 10 and 15 m pass; 5 m misses (+0.039) |
| ΔK_F(1.5 m) | +0.219 | +0.082 | +0.299 | +0.217 | fails |

## Interpretation

**Opposite side of the road: mesh-independent.** O_across and F_edge change by at most 0.04 over all three runs. This holds at every height, and for both refinement level and refinement-box extent.

**Library side above 10 m: mesh-independent.** L_front changes by at most 0.01 at 10–15 m. The library side is faster than the opposite kerb there in all three runs: ΔK = +0.23 to +0.31 at 10–15 m, and +0.15 to +0.19 at 5 m.

**Library frontage at pedestrian height: not mesh-independent.** L_front at 1.5 m varies between 0.85 and 1.02 across the three runs, so ΔK(1.5 m) ranges from −0.08 to +0.11 and changes sign. This is the narrow near-ground street jet along the library's north face. The plan plots show how it reacts:
- With Mm in the key box, the 2 m core reaches only about 64 m upstream, and the jet arrives weakened (K 0.85).
- With Mf in the same box, the 1.33 m core and 0.22 m first cell resolve the ground layer well enough that the jet reaches the frontage at full strength (K 1.02), even with the short upstream fetch.
- With Mm in the standard box, the 2 m core covers about 134 m upstream, and the jet lies in between (K 0.99).

The finest resolution gives the largest pedestrian-level excess, +0.11, which is above the P2 threshold of +0.06. But the three runs are not monotone, so this cannot be claimed as a converged value.

## Overall statement for δ = −30 (ENE)

- The library side is windier than the opposite kerb at 5–15 m. This is robust, with ΔK about +0.15 to +0.31.
- At pedestrian height (1.5 m) the best available estimate is positive: +0.05 on Mm with the standard box, +0.11 on Mf. One run (Mm, key box) gives −0.08, however, so the sign is **not numerically resolved**. The ±0.06 band from δ = 0 underestimates the uncertainty here. The realistic spread is about ±0.1.
- The frontage exceeds the square edge (ΔK_F > 0) in all three runs, with ΔK_F between +0.08 and +0.30.

Resolving the pedestrian-level difference would need a fine mesh that also covers the long upstream street fetch. That means more than 9 M cells, which is beyond this 64 GB machine with Abaqus/CFD 6.14. The alternatives are an unsteady model or LES of the frontage jet, or a different solver.
