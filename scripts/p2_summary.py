"""P2 direction screen: collect window statistics of every direction case and plot DeltaK
against wind-from direction.

Reads results/<case>_monitor/monitor.json (written by abaqus_cfd.py monitor) and
cases/<case>/case_meta.json; writes results/P2_direction_screen/summary.json and dK_vs_direction.png.
Statistics are over the last 400 iterations (the last 40 frames at output every 10).
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from windlib import path  # noqa: E402

CASES = [  # (case id, label)
    ("P1_G1R_REL_m060_U4_Mm_RL", "-60"),
    ("P1_G1R_REL_m030_U4_Mm_RL", "-30"),
    ("P1_G1R_REL_p000_U4_Mm_RL", "0"),
    ("P1_G1R_REL_p030_U4_Mm_RL", "+30"),
    ("P1_G1R_REL_p060_U4_Mm_RL", "+60"),
    ("P1_G1R_REL_p180_U4_Mm_RL", "180"),
]
MF_REF = ("P1_G1R_REL_p000_U4_Mf_RL", "0 (Mf)")
HEIGHTS = ("1.5", "5", "10", "15")
BAND = 0.06  # three-level mesh spread of DeltaK(1.5 m) at delta = 0
NLAST = 40


def stats(case_id):
    m = json.load(open(path("results", case_id + "_monitor", "monitor.json")))
    meta = json.load(open(path("cases", case_id, "case_meta.json")))
    S = {k: np.array(v, float)[-NLAST:] for k, v in m["series"].items()}
    out = {"case_id": case_id, "delta_deg": meta["delta_deg"],
           "wind_from_true_deg": round(meta["wind_from_true_deg"], 1),
           "window_test_failures": [f'{r["patch_id"]}@{r["z_agl_m"]}' for r in m["rows"] if not r["pass"]]}
    for z in HEIGHTS:
        d = S["L_front@" + z] - S["O_across@" + z]
        out["dK_" + z] = {"mean": round(float(d.mean()), 3), "median": round(float(np.median(d)), 3),
                          "p10": round(float(np.percentile(d, 10)), 3), "p90": round(float(np.percentile(d, 90)), 3)}
    f = S["L_front@1.5"] - S["F_edge@1.5"]
    out["dKF_1.5"] = {"mean": round(float(f.mean()), 3), "min": round(float(f.min()), 3)}
    out["L_front_std_1.5"] = round(float(S["L_front@1.5"].std()), 3)
    return out


def figure(rows, mf, fn):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid, surf = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
    c15, c10 = "#2a78d6", "#eb6834"  # categorical slots 1 and 2 of the reference palette
    fig, ax = plt.subplots(figsize=(8, 4.6), dpi=150, facecolor=surf)
    ax.set_facecolor(surf)
    ax.axhspan(-BAND, BAND, color="#f0efec", zorder=0)
    ax.axhline(0, color=ink2, lw=0.8, zorder=1)
    ax.axhline(BAND, color=ink2, lw=0.8, ls=(0, (4, 3)), zorder=1)
    ax.text(168, BAND + 0.012, "reproduces the excess above +0.06\n(grey: ±0.06 mesh band)", color=ink2, fontsize=8, va="bottom")
    rows = sorted(rows, key=lambda r: r["wind_from_true_deg"])
    main = [r for r in rows if r["delta_deg"] != 180]
    back = [r for r in rows if r["delta_deg"] == 180]
    for key, col, lab in (("dK_1.5", c15, "1.5 m"), ("dK_10", c10, "10 m")):
        x = [r["wind_from_true_deg"] for r in main]
        y = [r[key]["mean"] for r in main]
        ax.plot(x, y, color=col, lw=2, zorder=3, label="ΔK at " + lab)
        ax.scatter(x + [back[0]["wind_from_true_deg"]], y + [back[0][key]["mean"]], s=64, color=col,
                   edgecolor=surf, linewidth=2, zorder=4)
        ax.annotate(lab, (back[0]["wind_from_true_deg"], back[0][key]["mean"]), xytext=(8, 0),
                    textcoords="offset points", color=ink, fontsize=9, va="center")
    ax.scatter([mf["wind_from_true_deg"]], [mf["dK_1.5"]["mean"]], s=64, facecolor=surf, edgecolor=c15,
               linewidth=2, zorder=5, label="ΔK at 1.5 m, fine mesh Mf")
    for r in rows:
        ax.annotate("δ=%+g°" % r["delta_deg"] if r["delta_deg"] not in (0, 180) else "δ=%g°" % r["delta_deg"],
                    (r["wind_from_true_deg"], -0.66), ha="center", color=ink2, fontsize=8)
    ax.set_xlim(15, 300)
    ax.set_ylim(-0.7, 0.4)
    ax.set_xticks([34, 64, 94, 124, 154, 274])
    ax.set_xticklabels(["34° NE", "64° ENE", "94° E", "124° SE", "154° SSE", "274° W"])
    ax.set_xlabel("wind from (true)", color=ink2)
    ax.set_ylabel("ΔK = K(L_front) − K(O_across)", color=ink2)
    ax.grid(axis="y", color=grid, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(grid)
    ax.tick_params(colors=ink2, labelsize=8)
    ax.set_title("Library frontage minus opposite kerb, by wind direction (Mm, window means)",
                 color=ink, fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=8, loc="upper right", labelcolor=ink)
    fig.tight_layout()
    fig.savefig(fn, facecolor=surf)


def main():
    out_dir = path("results", "P2_direction_screen")
    os.makedirs(out_dir, exist_ok=True)
    rows = [stats(c) for c, _ in CASES]
    mf = stats(MF_REF[0])
    json.dump({"window_last_frames": NLAST, "band": BAND, "cases": rows, "mf_reference": mf},
              open(os.path.join(out_dir, "summary.json"), "w"), indent=1, ensure_ascii=False)
    figure(rows, mf, os.path.join(out_dir, "dK_vs_direction.png"))
    for r in rows + [mf]:
        print("%-28s from %5.1f  dK %s  dKF %+.3f  Lstd %.3f  fails %d" % (
            r["case_id"], r["wind_from_true_deg"],
            " ".join("%+.3f" % r["dK_" + z]["mean"] for z in HEIGHTS), r["dKF_1.5"]["mean"],
            r["L_front_std_1.5"], len(r["window_test_failures"])))


if __name__ == "__main__":
    main()
