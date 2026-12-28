# P2 · direction δ = 180° (wind from 273.8° true, W), Mm

## Case

`P1_G1R_REL_p180_U4_Mm_RL` uses the same setup as the other Mm directions:

- G1R geometry, U10 = 4 m/s, z0 = 0.30 m, 0.70 m sink layer.
- The grid is rebuilt in the reversed wind frame: 4.32 M cells, 2 m core, 0.33 m first cell.
- 1000 iterations, field output every 10.

The result comes from the second attempt: 20 cpus, started 27 Dec 11:07, wall time 28.6 h. The first attempt (18 cpus) hung at iteration 11 with the PETSc 2.3.3 "Memory regions overlap" crash. The queue watchdog caught it, and its files are in `failed_cpus18_20261227_1107/`.

Statistics cover the last 400 iterations (40 frames); K = Uh/U10.

## Checks

| Check | Result | Status |
|---|---|---|
| Mass balance | 8.29203e6 kg/s in = out; top 0 | pass |
| Window test (600–800 vs 800–1000) | O_across, F_edge and F_centre pass at every height (\|Δ\| ≤ 0.004). L_front passes at 5–15 m; at 1.5 m it misses by a hair (+0.010). L_back fails at 5 m (+0.010) and 15 m (−0.016). | converged for the decision patches |
| ΔK(1.5 m), 100-iteration windows | −0.07, +0.16, −0.37, −0.44, then −0.52 / −0.49 / −0.48 / −0.49 / −0.47 / −0.48 from iteration 400 | settled |

## Flow character

The flow is **nearly steady**. There is a small ripple with a period of about 80 iterations: frame standard deviation 0.029 at L_front 1.5 m and 0.007 or less at O_across and F_edge.

`plan_z1p5.png` shows the pattern with the wind reversed, blowing along 庐山南路 from the west:

- A strong street jet runs down the road. Its fastest part sits in the northern half of the carriageway and over the square's southern edge (O_across K ≈ 0.78, F_edge K ≈ 0.73).
- The library frontage (L_front, y = 26–34 m) lies in the sheltered margin of the jet, downstream of the row of buildings west of the library, so K ≈ 0.31 at 1.5 m.
- The interior of the square (F_centre) is calm.

The reversal of δ = 0 does **not** mirror it. Along-street flow from the east puts both kerbs at K ≈ 0.85–0.94 (Mm). Flow from the west leaves the library side clearly slower.

## Results (last 400 iterations)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.305 ± 0.029 | 0.784 ± 0.007 | 0.731 ± 0.002 | 0.245 ± 0.001 | 0.338 ± 0.024 |
| 5 | 0.460 ± 0.019 | 0.818 ± 0.006 | 0.784 ± 0.003 | 0.211 ± 0.000 | 0.100 ± 0.013* |
| 10 | 0.655 ± 0.011 | 0.935 ± 0.004 | 0.831 ± 0.004 | 0.154 ± 0.000 | 0.171 ± 0.015 |
| 15 | 0.757 ± 0.008 | 1.020 ± 0.002 | 0.872 ± 0.006 | 0.066 ± 0.001 | 0.225 ± 0.017* |

\* fails the window test.

| Quantity | Value |
|---|---|
| ΔK(1.5 m) | mean −0.480, median −0.486, 10th–90th percentile −0.51 to −0.44, negative in 100 % of frames |
| ΔK at 5 / 10 / 15 m | −0.36 / −0.28 / −0.26 |
| ΔK_F(1.5 m) | mean −0.427, minimum −0.476 |

## Judgement against the P2 rule

This direction **does not reproduce** the library-side excess. The opposite kerb is faster by about 0.48 U10 at pedestrian level, and by 0.26–0.36 aloft. The flow is steady and the result is converged.
