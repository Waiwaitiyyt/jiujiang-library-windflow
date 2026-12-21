# P2 · direction δ = −30° (wind from 63.8° true, ENE), Mm

## Case setup

Case `P1_G1R_REL_m030_U4_Mm_RL`. It uses the same setup as the Mm base case `P1_G1R_REL_p000_U4_Mm_RL` and differs only in direction:

- G1R geometry, U10 = 4 m/s, z0 = 0.30 m, 0.70 m sink layer;
- grid rebuilt in the rotated wind frame: 5.23 M cells, 2 m core, 0.33 m first cell;
- 1000 iterations, field output every 10;
- wall time 35.3 h on 16 cores.

Statistics are taken over the last 400 iterations (40 frames); K = Uh/U10.

## Checks

| Check | Result | Status |
|---|---|---|
| Mass balance | 9.00516e6 kg/s in = out; top 0 | pass |
| Window test (600–800 vs 800–1000) | L_front, O_across, F_edge pass at every height (\|Δ\| ≤ 0.0013). F_centre still rising at 1.5–10 m (+0.010 to +0.014). L_back still rising at 1.5–10 m (+0.010 to +0.016). | pass for the decision patches |
| ΔK(1.5 m), 100-iteration windows | +0.149, +0.070, +0.121, +0.061, then +0.058 / +0.055 / +0.050 / +0.054 / +0.050 / +0.051 from iteration 400 | settled |

## Flow character

Unlike δ = 0, this direction gives an essentially **steady** solution at the library frontage.

| Patch, 1.5 m | Frame standard deviation | Note |
|---|---|---|
| L_front | 0.002 | K 0.982–0.989; at δ = 0 on Mm the standard deviation was 0.072 |
| O_across | 0.004 | |
| F_edge | 0.007 | |
| L_back | about 0.028 | small ripple |

`plan_z1p5.png` shows the reason. With the wind from ENE, the approach flow runs down 庐山南路 as a broad street jet that hugs the library's north face. The 中基学府 corner jet that crossed the road at δ = 0 now merges into the street flow instead of flapping across it. The stadium (F_centre) lies in the sheltered lee of the buildings to the north-east.

## Results (last 400 iterations)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.985 ± 0.002 | 0.934 ± 0.004 | 0.766 ± 0.007 | 0.363 ± 0.008* | 0.236 ± 0.028* |
| 5 | 1.104 ± 0.001 | 0.911 ± 0.003 | 0.663 ± 0.005 | 0.355 ± 0.008* | 0.175 ± 0.028* |
| 10 | 1.138 ± 0.001 | 0.874 ± 0.003 | 0.567 ± 0.005 | 0.377 ± 0.007* | 0.103 ± 0.022* |
| 15 | 1.159 ± 0.001 | 0.851 ± 0.003 | 0.525 ± 0.003 | 0.452 ± 0.008 | 0.150 ± 0.029 |

\* still relaxing (window test fail).

| Metric | Mean | Median | Spread over frames |
|---|---|---|---|
| ΔK(1.5 m) = K(L_front) − K(O_across) | +0.051 | +0.051 | 10th–90th percentile +0.045 to +0.058; positive in 100 % of frames |
| ΔK at 5 / 10 / 15 m | +0.19 / +0.26 / +0.31 | | |
| ΔK_F(1.5 m) = K(L_front) − K(F_edge) | +0.219 | | minimum +0.205 |

## Judgement against the P2 rule

The rule is that a direction reproduces the library-side excess only if ΔK(1.5 m) > +0.06. That threshold is the three-level mesh spread found at δ = 0.

- At **1.5 m: borderline, not met.** ΔK = +0.051 is positive in every frame and stable, but it lies just inside the ±0.06 numerical band.
- The threshold may be conservative for this direction. The ±0.06 band comes from δ = 0, where the frontage oscillates; here the flow is steady, so the mesh uncertainty is probably smaller. Confirming that needs an Mf run at δ = −30°.
- At **5–15 m: clearly met.** The library side is faster by 0.19–0.31.

Compared with δ = 0 on Mm (ΔK(1.5 m) +0.060, oscillating), ENE gives a similar pedestrian-level excess, but a steady one, and a much larger excess aloft. This direction is a strong candidate for P3 if the observed excess is confirmed for north-easterly winds.
