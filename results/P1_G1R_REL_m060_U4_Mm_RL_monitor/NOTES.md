# P2 · direction δ = −60° (wind from 33.8° true, NE), Mm

Case `P1_G1R_REL_m060_U4_Mm_RL`. It uses the same setup as the other Mm directions:

- G1R geometry, U10 = 4 m/s, z0 = 0.30 m, 0.70 m sink layer.
- The grid is rebuilt in the rotated wind frame: 5.41 M cells, 2 m core, 0.33 m first cell.
- 1000 iterations, with field output every 10.
- Wall time was 31.8 h on 20 cpus.

The statistics cover the last 400 iterations (40 frames). K = Uh/U10.

## Checks

| Check | Result | Status |
|---|---|---|
| Mass balance | 9.79293e6 kg/s in = out; top 0 | pass |
| Window test (600–800 vs 800–1000) | L_front, F_edge and L_back pass at every height (\|Δ\| ≤ 0.007). O_across passes at 5–15 m. Three small fails: O_across 1.5 m (+0.014), F_centre 1.5 m (+0.018) and F_centre 5 m (+0.012). | nearly converged |
| ΔK(1.5 m), 100-iteration windows | Start-up: +0.15, +0.45, +0.18, −0.14. From iteration 400 on: +0.01, −0.03, −0.04, −0.04, −0.05, −0.06, a slow drift of about −0.01 per 100 iterations. | sign settled; magnitude still drifting slightly |

## Flow character

The flow is nearly steady. At 1.5 m the frame-to-frame standard deviation is ≤ 0.016 on every patch. There is a small ripple with a period of 70–90 iterations on O_across, F_centre and L_back.

`plan_z1p5.png` shows the pattern. With the wind from the NE, the approach flow comes from the stadium side of the road (+y, upper right in the plan) and blows across the road towards the library. The library's north face is its windward face.

- **L_front.** It sits in the deceleration zone in front of that face (K ≈ 0.38).
- **O_across.** It is only slightly faster (K ≈ 0.43), in the weak cross-road flow behind the square.
- **Fastest streams.** These run along the north-west edge of the square (towards F_centre) and through the gaps south of the library.
- **Both kerbs.** They are much calmer than at δ = 0 or δ = −30.

## Results (last 400 iterations)

| z (m) | L_front | O_across | F_edge | F_centre | L_back |
|---|---|---|---|---|---|
| 1.5 | 0.382 ± 0.012 | 0.428 ± 0.016* | 0.430 ± 0.006 | 0.660 ± 0.016* | 0.530 ± 0.016 |
| 5 | 0.395 ± 0.011 | 0.478 ± 0.010 | 0.379 ± 0.006 | 0.765 ± 0.012* | 0.556 ± 0.022 |
| 10 | 0.412 ± 0.009 | 0.599 ± 0.004 | 0.310 ± 0.005 | 0.881 ± 0.006 | 0.542 ± 0.025 |
| 15 | 0.466 ± 0.008 | 0.681 ± 0.006 | 0.276 ± 0.004 | 0.981 ± 0.004 | 0.593 ± 0.022 |

\* fails the window test (by ≤ 0.018).

| Quantity | Value |
|---|---|
| ΔK(1.5 m) | mean −0.046, median −0.048, 10th–90th percentile −0.070 to −0.021; negative in 100 % of frames |
| ΔK at 5 / 10 / 15 m | −0.08 / −0.19 / −0.22 |
| ΔK_F(1.5 m) | mean −0.048, minimum −0.070 |

## Judgement against the P2 rule

The direction **does not reproduce** the library-side excess.

- At 1.5 m the two kerbs differ by less than the ±0.06 mesh band. The sign is consistently negative: the opposite kerb is marginally faster.
- At 5–15 m the opposite side is clearly faster, by 0.08 to 0.22.
- The frontage is also no faster than the square edge, with ΔK_F ≈ −0.05.

Wind from the NE therefore gives a calm, sheltered street on both sides. The library's frontage is its own windward stagnation face.
