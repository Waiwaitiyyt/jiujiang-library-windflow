# P1 · G1R base case, along-street wind (δ = 0) — coarse pilot

> **Superseded for ΔK.** The continuation runs show that L_front oscillates with a period of about 50 iterations (K 0.60–1.01 at 1.5 m). The iteration-1500 snapshot below caught a dip. Use the window statistics in `../P1_G1R_REL_p000_U4_Mc_RL_WS2_monitor/NOTES.md`: ΔK(1.5 m) mean −0.045, median +0.033, so the sign is not resolved; ΔK_F +0.22, which is robust.

Case `P1_G1R_REL_p000_U4_Mc_RL`. Geometry: reviewed G1 (bd84a0d), 117 solids, voxelised. Wind from 93.8° true (ESE, along 庐山南路, blowing towards −x), U10 = 4 m/s, z0 = 0.30 m. Abaqus/CFD 6.14 steady RNG k-ε, 2.57 M cells (Mc: 3 m core, first cell 0.5 m), 1500 iterations on 16 cores, 8.1 h wall time. Inflow emulates the unresolved upstream roughness with a 1.06 m momentum-sink layer outside the explicit block; P0 on the same grid passed.

## Checks against task book 6.2

| Check | Result | Status |
|---|---|---|
| Mass balance | inflow 8.29209e6 kg/s = outflow; top 0 | pass |
| Residuals | V_x 4.0e-5 → 2.4e-6 still falling; V_y ≈ 1.6e-3, V_z ≈ 9.8e-4, ε ≈ 6.8e-4 flat since ~iteration 300 | not fully converged |
| Patch stability | Field output every 250 iterations only, so the 200-iteration window test is not available. Snapshot proxy, iteration 1250 → 1500: O_across, F_edge, and L_front at 10–15 m change by ≤ 0.005 in K (pass); L_front at 1.5 m changes by 0.018 and at 5 m by 0.012; F_centre (up to 0.11) and L_back (up to 0.09) oscillate | **fail** for L_front low levels, F_centre and L_back |
| Mesh / domain sensitivity | not run | open |
| Repeatability | not run | open |

## Results (iteration 1500; K = Uh / U10, area-mean over each patch, all points valid)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.775 | 0.874 | 0.622 | 0.748* | 0.283* |
| 5 | 0.853 | 0.849 | 0.521 | 0.838* | 0.241* |
| 10 | 1.029 | 0.823 | 0.546 | 0.924* | 0.205* |
| 15 | 1.136 | 0.883 | 0.691 | 1.000* | 0.155* |

\* not stable between snapshots; do not interpret.

- ΔK(1.5 m) = K(L_front) − K(O_across) = −0.098. Snapshots at iterations 750/1000/1250/1500: −0.082 / −0.070 / −0.081 / −0.098. The sign is stable; the magnitude is uncertain by about ±0.015.
- ΔK_F(1.5 m) = K(L_front) − K(F_edge) = +0.153.
- At 10–15 m the order reverses: L_front exceeds O_across by 0.21–0.25.

## What the flow field shows (plan_z1p5.png, plan_z10.png)

For this direction, a near-ground jet leaves the corner of the 中基学府 tower block east of the library (around x ≈ 110–130 m), crosses 庐山南路 diagonally towards the north-west and reaches the north kerb near O_across. That is why the across-road patch is faster than the library front at 1.5 m. Higher up (10 m) the street channels a strong along-road stream, and the library side is the faster side.

So for wind exactly along the street from the ESE, this coarse model does **not** reproduce "library side windier than across the road" at pedestrian height; it does at 10–15 m. Other directions (P2 screening) are needed before drawing conclusions about the observation.

## Limitations

Coarse mesh: the 3 m core resolves the 8 m patches with only ~3 cells across. Roof heights snap to cell faces (towers model 63.6 / 75.6 m instead of 66 / 78 m). Ground inside the block is smooth (no rough-wall function in Abaqus/CFD). Trees are not modelled. All inputs are unverified on site.
