# δ = −30° (wind from 63.8° true, ENE), Mm with the key-feature core box: sensitivity to the refinement region

## Case

Case `P1_G1R_REL_m030_U4_Mm_RL_KB` (`build --core key`). It is identical to `P1_G1R_REL_m030_U4_Mm_RL` except for the extent of the 2 m core refinement region.

| | Standard box (`_Mm_RL`) | Key-feature box (`_Mm_RL_KB`) |
|---|---|---|
| Core region | bounding box of the rotated `core_local` rectangle | wind-aligned box around the library, T11519 and the five patches, plus 15 m |
| Core extent, streamwise s (wind blows towards −s) | −193 … +130 m | −126 … +59 m |
| Core extent, lateral n | −224 … +116 m | −205 … +94 m |
| Fine mesh upstream of L_front (s ≈ −4 m) | ≈ 134 m | ≈ 64 m |
| Cells | 5.23 M | 4.24 M |
| Field output | every 10 iterations | every 20 iterations |

Both cases ran 1000 iterations on 16 cpus; this one took 30.4 h of wall time. Statistics are taken over the last 400 iterations: 20 frames here, 40 for the standard box. K = Uh/U10.

## Checks

| Check | Result | Status |
|---|---|---|
| Mass balance | 9.00516e6 kg/s in = out; top 0 | pass |
| Window test (600–800 vs 800–1000) | L_front, O_across, F_edge and F_centre pass at every height (\|Δ\| ≤ 0.010). L_back fails at 5–15 m: it is unsteady, with frame standard deviation 0.08–0.11 and a period of about 100 iterations. | converged for the decision patches |
| ΔK(1.5 m), 200-iteration windows | +0.04, −0.07, −0.08, −0.09, −0.08 | settled |

## Comparison: key-feature box vs standard box (last-400-iteration means)

| Patch | z (m) | Standard box | Key box | Change |
|---|---|---|---|---|
| L_front | 1.5 | 0.985 | 0.846 | **−0.139** |
| L_front | 5 | 1.104 | 1.066 | −0.038 |
| L_front | 10 | 1.138 | 1.130 | −0.008 |
| L_front | 15 | 1.159 | 1.153 | −0.006 |
| O_across | 1.5 | 0.934 | 0.930 | −0.004 |
| O_across | 5 | 0.911 | 0.918 | +0.007 |
| O_across | 10 | 0.874 | 0.899 | +0.025 |
| O_across | 15 | 0.851 | 0.886 | +0.035 |
| F_edge | 1.5 / 15 | 0.766 / 0.525 | 0.765 / 0.505 | −0.001 / −0.020 |
| F_centre | 1.5 | 0.363 | 0.334 | −0.029 |
| L_back | 1.5–15 | 0.10–0.24 | 0.33–0.59 | +0.09 to +0.44 (unsteady wake) |

| Quantity | Standard box | Key box | Change |
|---|---|---|---|
| ΔK(1.5 m) | +0.051 (all frames > 0) | **−0.083** (all frames < 0; 10th–90th −0.091 to −0.076) | −0.134, **sign flips** |
| ΔK 5 / 10 / 15 m | +0.19 / +0.26 / +0.31 | +0.15 / +0.23 / +0.27 | −0.04 each |
| ΔK_F(1.5 m) | +0.219 | +0.082 | −0.137 |

## Interpretation

**One number moved.** Only L_front at pedestrian height (1.5 m) changed by more than 0.04. On the other side of the road, O_across and F_edge hold within 0.004 at 1.5 m and within 0.035 at all heights. L_front at 10–15 m holds within 0.01.

**Where the sensitivity sits.** The sensitivity is confined to the near-ground street jet along the library's north face (`plan_z1p5.png`). That jet is fed by the street flow approaching from the ENE, along 庐山南路.

**What the key box changed.** The key box cuts the 2 m resolution of that approach to about 64 m upstream of the frontage, against about 134 m in the standard box. Beyond that the mesh coarsens to 6 m. The near-ground street jet arriving at the frontage is therefore weaker in the key-box case: K = 0.85 instead of 0.99.

**Consequences:**
- At δ = −30, ΔK(1.5 m) depends on how far upstream along the street the fine mesh extends. Changing that extent alone moves ΔK by −0.13 and flips its sign. This is twice the ±0.06 band derived from the δ = 0 mesh study.
- At δ = −30 the pedestrian-level kerb difference is therefore **not resolved** by the present meshes. The aloft result (library side faster by 0.15–0.31 at 5–15 m) is robust to the change.
- The running `P1_G1R_REL_m030_U4_Mf_RL_KB` refines inside the same key box. It will show the mesh sensitivity *within* that box, but it cannot remove the upstream-extent effect.
- A fine run whose core also covers the longer upstream fetch would need more than 9 M cells at Mf (over 60 GB of RAM), which does not fit on this machine. The memory measured for Mf_RL_KB was 52.8 GB at 7.77 M cells.
