"""Abaqus/CFD 6.14 case generator for the G1 site (structured voxel hex mesh).

  build : cases/<case_id>/<case_id>.inp + grid.npz + case_meta.json
  post  : read <case_id>_fields.npz (written by abaqus_odb_extract.py) and produce
          patch tables (same columns as task book 7.2 item 6), vertical profiles
          and figures under results/<case_id>/ (never overwritten)

Mesh frame: X = streamwise s (inlet at X min), Y = crosswind n (left of the flow),
Z = height. s, n follow windlib.transforms.to_wind_frame for the local G1 frame.
Keyword syntax follows the Abaqus 6.14 sample decks (Steady_State_Keps_Energy.inp,
bfs_KEpsRNG_re3615.inp) because the keyword manual is not installed here.

Usage:
  python scripts/abaqus_cfd.py build --case P0 --level Mc
  python scripts/abaqus_cfd.py build --case P1 --level Mc --delta 0
  python scripts/abaqus_cfd.py post  --case-id <id>
"""
import argparse
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from windlib import path                                        # noqa: E402
from windlib.transforms import relative_to_local, to_wind_frame, relative_case_tag  # noqa: E402
from windlib.abl import u_star                                  # noqa: E402
from windlib.postproc import patch_points                       # noqa: E402


def load(*p):
    with open(path(*p), encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- 1-D grading
def grid_1d(lo, hi, seed, target, growth):
    """Node coordinates on [lo, hi]: start at `seed` with spacing target(seed) and
    march outwards; each spacing is min(previous * growth, target at the far end)."""
    def march(direction):
        end = hi if direction > 0 else lo
        sizes, t = [], seed
        d = target(seed)
        while (end - t) * direction > 1e-9:
            d = min(d * growth, target(t + direction * d * growth), target(t))
            sizes.append(d)
            t += direction * d
        # overshoot: rescale the outermost cells so the last node lands on `end`
        m = min(6, len(sizes))
        need = abs(end - seed) - sum(sizes[:-m])
        f = need / sum(sizes[-m:])
        sizes[-m:] = [s * f for s in sizes[-m:]]
        return list(seed + direction * np.cumsum(sizes))
    right = march(+1)
    left = march(-1)
    return np.array(sorted(left) + [seed] + right)


def region_target(intervals, far):
    """intervals: list of (a, b, d), finest first; spacing target at t."""
    def f(t):
        for a, b, d in intervals:
            if a <= t <= b:
                return d
        return far
    return f


def z_grid(top, lv, growth):
    z, d, sizes = 0.0, lv["dz0"], []
    while z < top - 1e-9:
        tgt = next((dz for zmax, dz in lv["dz_targets"] if z < zmax), lv["dz_far"])
        d = min(d * growth, tgt) if sizes else d
        sizes.append(d)
        z += d
    m = min(6, len(sizes))
    f = (top - sum(sizes[:-m])) / sum(sizes[-m:])
    sizes[-m:] = [s * f for s in sizes[-m:]]
    return np.concatenate([[0.0], np.cumsum(sizes)])


# ---------------------------------------------------------------- ablation variants
def ablation_variant(sn, blds, name, mcfg):
    """(wind-frame polygon, building) pairs of the solids present in variant `name`.

    Task book P3/P4: remove whole groups, or lower a group to the library height with
    footprints unchanged. Buildings are selected by their `group` in site_g1.json."""
    if name == "BASE":
        return list(zip(sn, blds))
    spec = mcfg["ablation_variants"][name]
    drop = set(spec.get("remove_groups", []))
    low = set(spec.get("lower_groups", []))
    h_lib = next(b["h"] for b in blds if b["group"] == "library")
    out = []
    for poly, b in zip(sn, blds):
        if b["group"] in drop:
            continue
        if b["group"] in low and b["h"] > h_lib:
            b = dict(b, h=h_lib)
            if "upper" in b and b["shoulder"] >= h_lib:
                b = {k: v for k, v in b.items() if k not in ("upper", "shoulder")}
        out.append((poly, b))
    return out


# ---------------------------------------------------------------- build
def build(args):
    mcfg = load("config", "abaqus_mesh.json")
    lv = mcfg["levels"][args.level]
    flow = load("config", "flow.json")
    a = flow["abl"]
    site = load("config", "site_g1.json")
    delta = args.delta
    v = relative_to_local(delta)

    blds = site["buildings"]
    sn = [[to_wind_frame(x, y, v) for x, y in b["xy"]] for b in blds]
    H = max(b["h"] for b in blds)
    S = [p[0] for poly in sn for p in poly]
    N = [p[1] for poly in sn for p in poly]
    # region boxes mapped to (s, n): core rectangle and the radius block
    if args.core == "key":
        # wind-aligned box around the key features only, so the core area does not grow with rotation
        kc = mcfg["core_key"]
        keep = set(kc["buildings"])
        corners = [p for poly, b in zip(sn, blds) if b["id"] in keep for p in poly]
        for x0, x1, y0, y1 in site["patches_xy_minmax"].values():
            corners += [to_wind_frame(x, y, v) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        mk = kc["margin_m"]
    else:
        cx0, cx1, cy0, cy1 = mcfg["core_local"]
        corners = [to_wind_frame(x, y, v) for x, y in ((cx0, cy0), (cx1, cy0), (cx1, cy1), (cx0, cy1))]
        mk = 0.0
    core_s = (min(c[0] for c in corners) - mk, max(c[0] for c in corners) + mk)
    core_n = (min(c[1] for c in corners) - mk, max(c[1] for c in corners) + mk)
    R = mcfg["block_radius_m"]
    m = mcfg["block_margin_m"]
    inner = [p for poly, b in zip(sn, blds) for p in poly
             if math.hypot(*np.mean(np.array(b["xy"]), axis=0)) <= R]
    blk_s = (min(p[0] for p in inner) - m, max(p[0] for p in inner) + m)
    blk_n = (min(p[1] for p in inner) - m, max(p[1] for p in inner) + m)
    out_s = (min(S) - m, max(S) + m)
    out_n = (min(N) - m, max(N) + m)

    s_lo, s_hi = min(S) - mcfg["upstream_H"] * H, max(S) + mcfg["downstream_H"] * H
    n_lo, n_hi = min(N) - mcfg["lateral_H"] * H, max(N) + mcfg["lateral_H"] * H
    z_top = H + mcfg["top_H"] * H
    g = mcfg["growth"]
    xs = grid_1d(s_lo, s_hi, 0.5 * sum(core_s), region_target(
        [(core_s[0], core_s[1], lv["core"]), (blk_s[0], blk_s[1], lv["block"]), (out_s[0], out_s[1], lv["outer"])], lv["far"]), g)
    if args.case == "P0":
        w = mcfg["p0_lateral_width_m"]
        ys = np.linspace(-w / 2, w / 2, mcfg["p0_lateral_cells"] + 1)
    else:
        ys = grid_1d(n_lo, n_hi, 0.5 * sum(core_n), region_target(
            [(core_n[0], core_n[1], lv["core"]), (blk_n[0], blk_n[1], lv["block"]), (out_n[0], out_n[1], lv["outer"])], lv["far"]), g)
    zs = z_grid(z_top, lv, g)
    nx, ny, nz = len(xs) - 1, len(ys) - 1, len(zs) - 1

    # solid mask (cell centre inside footprint and below roof)
    solid = np.zeros((nx, ny, nz), bool)
    if args.case != "P0":
        from matplotlib.path import Path
        xc = 0.5 * (xs[1:] + xs[:-1])
        yc = 0.5 * (ys[1:] + ys[:-1])
        zc = 0.5 * (zs[1:] + zs[:-1])
        XX, YY = np.meshgrid(xc, yc, indexing="ij")
        P = np.column_stack([XX.ravel(), YY.ravel()])
        def footprint_cols(poly):
            pa = np.array(poly)
            sel = (P[:, 0] >= pa[:, 0].min()) & (P[:, 0] <= pa[:, 0].max()) & (P[:, 1] >= pa[:, 1].min()) & (P[:, 1] <= pa[:, 1].max())
            inside = np.zeros(len(P), bool)
            if sel.any():
                inside[sel] = Path(pa).contains_points(P[sel])
            return inside.reshape(nx, ny)

        # vertical extent follows windlib.geometry.building_solid: decks/lintels
        # occupy z0 <= z < h (open underneath); a stepped building is the base
        # footprint up to `shoulder` plus the `upper` footprint up to h
        # ablation variants change only the solid mask; grid, refinement boxes and the
        # roughness-sink zone above were derived from the full BASE geometry
        for poly, b in ablation_variant(sn, blds, args.variant, mcfg):
            z_lo = b.get("z0", 0.0)
            if "upper" in b:
                upper_sn = [to_wind_frame(x, y, v) for x, y in b["upper"]]
                layers = [(poly, z_lo, b["shoulder"]), (upper_sn, b["shoulder"], b["h"])]
            else:
                layers = [(poly, z_lo, b["h"])]
            for ring, z0_, z1_ in layers:
                col = footprint_cols(ring)
                if col.any():
                    kk = (zc >= z0_) & (zc < z1_)
                    solid[col[:, :, None] & kk[None, None, :]] = True
    fluid = ~solid
    if args.dry:
        print(json.dumps({"level": args.level, "grid": [nx, ny, nz], "cells_total": int(nx * ny * nz), "cells_fluid": int(fluid.sum()),
                          "est_RAM_GB_at_7kB_per_cell": round(fluid.sum() * 7e3 / 1e9, 1), "dz_first": float(zs[1])}))
        return

    geo_tag = {"G1_reviewed": "G1R", "G1_cmab_osm": "G1"}.get(site["model"], site["model"])
    if args.variant != "BASE":
        geo_tag += "_" + args.variant
    case_id = "%s_%s_%s_U%s_%s%s" % (args.case, geo_tag, relative_case_tag(delta), ("%g" % a["Uref_m_s"]).replace(".", "p"), args.level, "" if args.no_rough else "_RL") + (("_" + args.tag) if args.tag else "")
    d = path("cases", case_id)
    if os.path.exists(d) and any(f.endswith((".odb", ".sta", ".msg", ".npz")) and not f == "grid.npz" for f in os.listdir(d)):
        sys.exit("ABORT: %s already holds solver output" % d)
    os.makedirs(d, exist_ok=True)

    # ABL inflow per Z layer (cell-centre height), k with the solver's own Cmu
    us = u_star(a["Uref_m_s"], a["zref_m"], a["z0_m"], a["kappa"])
    cmu = mcfg["solver"]["Cmu_model"]
    zc = 0.5 * (zs[1:] + zs[:-1])
    U = us / a["kappa"] * np.log((zc + a["z0_m"]) / a["z0_m"])
    k = us ** 2 / math.sqrt(cmu) * np.ones_like(zc)
    eps = us ** 3 / (a["kappa"] * (zc + a["z0_m"]))
    Utop = us / a["kappa"] * math.log((z_top + a["z0_m"]) / a["z0_m"])

    # unresolved-roughness momentum sink (see config rough_layer)
    rl = dict(mcfg["rough_layer"])
    rl["h_m"] = lv.get("rough_h_m", rl["h_m"])                         # P0-calibrated per mesh level
    if args.rough_h is not None:
        rl["h_m"] = args.rough_h
    rough = np.zeros_like(fluid)
    bx = 0.0
    if not args.no_rough:
        nk = int(np.argmin(np.abs(zs[1:] - rl["h_m"]))) + 1          # cell layers whose top is nearest h_m (same physical depth on every level)
        depth = float(zs[nk])
        if args.case == "P0":
            cols = np.ones((nx, ny), bool)
        else:
            xc_ = 0.5 * (xs[1:] + xs[:-1])
            yc_ = 0.5 * (ys[1:] + ys[:-1])
            cols = ~((xc_[:, None] >= out_s[0]) & (xc_[:, None] <= out_s[1]) & (yc_[None, :] >= out_n[0]) & (yc_[None, :] <= out_n[1]))
        rough[:, :, :nk] = cols[:, :, None]
        rough &= fluid
        rho = flow["fluid"]["rho_kg_m3"]
        f_vol = (rho * us ** 2 - rl["tau_smooth_Pa"]) / depth
        bx = -(f_vol / rho if rl["dload_is_per_unit_mass"] else f_vol)
    init = None
    if args.init_from:
        sd = path("cases", args.init_from)
        sg = np.load(os.path.join(sd, "grid.npz"))
        if not all(np.array_equal(sg[n_], arr) for n_, arr in (("xs", xs), ("ys", ys), ("zs", zs), ("solid", solid))):
            sys.exit("ABORT: grid of %s differs - warm start needs an identical mesh" % args.init_from)
        sf = np.load(os.path.join(sd, args.init_from + (args.init_fields or "_fields.npz")))
        init = {"V": dict(zip(sf["labels"].tolist(), sf["V"].tolist())),
                "TURBKE": dict(zip(sf["labels_k"].tolist(), sf["TURBKE"].tolist())),
                "TURBEPS": dict(zip(sf["labels_e"].tolist(), sf["TURBEPS"].tolist()))}
    write_inp(os.path.join(d, case_id + ".inp"), case_id, xs, ys, zs, fluid, U, k, eps, Utop, flow, mcfg, args.case, rough, bx,
              init=init, iters=args.iters, out_freq=args.out_freq, lean=args.lean_output)
    np.savez_compressed(os.path.join(d, "grid.npz"), xs=xs, ys=ys, zs=zs, solid=solid)
    meta = {"case_id": case_id, "case": args.case, "level": args.level, "delta_deg": delta, "flow_vector_local": v,
            "beta_deg_true": site["axis_x_azimuth_deg_true"],
            "wind_from_true_deg": (site["axis_x_azimuth_deg_true"] + delta) % 360,
            "H_m": H, "domain_s": [s_lo, s_hi], "domain_n": [float(ys[0]), float(ys[-1])], "z_top": z_top,
            "cells_total": int(nx * ny * nz), "cells_fluid": int(fluid.sum()), "grid": [nx, ny, nz],
            "dx_min": float(np.diff(xs).min()), "dy_min": float(np.diff(ys).min()), "dz_min": float(np.diff(zs).min()),
            "core_region": args.core, "core_s": [round(core_s[0], 2), round(core_s[1], 2)], "core_n": [round(core_n[0], 2), round(core_n[1], 2)],
            "u_star": us, "U_top": Utop, "Cmu_model": cmu, "rough_layer_BX": bx, "rough_cells": int(rough.sum()),
            "variant": args.variant, "lean_output": bool(args.lean_output),
            "notes": ["RNG k-eps (Abaqus/CFD has no standard k-eps); k = u*^2/sqrt(Cmu_RNG)",
                      "smooth walls: Abaqus/CFD 6.14 has no rough-wall function (z0 only enters via the inlet profile)",
                      "top: prescribed U(z_top) and zero vertical velocity; sides: symmetry (zero normal velocity)",
                      "P0 uses a 40 m wide, 4-cell slab with symmetry sides: same streamwise and vertical grid as P1"]}
    with open(os.path.join(d, "case_meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)
    if args.lean_output:
        # the deck *Includes this elset; the same labels serve abaqus_odb_extract.py ... monitor
        labels = sorted({lab for pts in patch_stencils(case_id).values() for p in pts if p for lab, _ in p})
        np.save(os.path.join(d, "monitor_labels.npy"), np.array(labels, dtype=np.int64))
        with open(os.path.join(d, "monitor_elset.inp"), "w") as f:
            f.write("*Elset, elset=MONITOR\n" + _fmt_ids(np.array(labels)))
    print(json.dumps({k_: meta[k_] for k_ in ("case_id", "cells_total", "cells_fluid", "grid", "dx_min", "dz_min", "z_top", "wind_from_true_deg")}, indent=1))


def _fmt_ids(ids, per=16):
    ids = list(ids)
    return "\n".join(", ".join(str(i) for i in ids[j:j + per]) for j in range(0, len(ids), per)) + "\n"


def write_inp(fn, case_id, xs, ys, zs, fluid, U, k, eps, Utop, flow, mcfg, case, rough, bx, init=None, iters=None, out_freq=None,
              lean=False):
    nx, ny, nz = fluid.shape
    sol = mcfg["solver"]
    NX1, NY1 = nx + 1, ny + 1
    nid = lambda i, j, kk: 1 + i + NX1 * (j + NY1 * kk)                    # noqa: E731
    I, J, K = np.nonzero(fluid)
    eid = 1 + I + nx * (J + ny * K)
    used = np.zeros((nx + 1, ny + 1, nz + 1), bool)
    for di in (0, 1):
        for dj in (0, 1):
            for dk in (0, 1):
                used[I + di, J + dj, K + dk] = True
    UI, UJ, UK = np.nonzero(used)
    with open(fn, "w", newline="\n") as f:
        f.write("*Heading\n Jiujiang library street wind - %s (generated by scripts/abaqus_cfd.py)\n" % case_id)
        f.write("*Preprint, echo=NO, model=NO, history=NO, contact=NO\n*Node\n")
        order = np.lexsort((UI, UJ, UK))
        UI, UJ, UK = UI[order], UJ[order], UK[order]
        ids = nid(UI, UJ, UK)
        X, Y, Z = xs[UI], ys[UJ], zs[UK]
        f.write("".join("%d, %.4f, %.4f, %.4f\n" % t for t in zip(ids, X, Y, Z)))
        f.write("*Element, type=C3D8R\n")
        o = np.argsort(eid)
        I, J, K, eid = I[o], J[o], K[o], eid[o]
        conn = np.column_stack([eid, nid(I, J, K), nid(I + 1, J, K), nid(I + 1, J + 1, K), nid(I, J + 1, K),
                                nid(I, J, K + 1), nid(I + 1, J, K + 1), nid(I + 1, J + 1, K + 1), nid(I, J + 1, K + 1)])
        f.write("".join("%d, %d, %d, %d, %d, %d, %d, %d, %d\n" % tuple(r) for r in conn))
        f.write("*Elset, elset=ALL\n")
        f.write(_fmt_ids(eid))
        # per-layer sets for initial conditions
        for kk in range(nz):
            f.write("*Elset, elset=L%03d\n" % kk)
            f.write(_fmt_ids(eid[K == kk]))
        if rough.any():
            f.write("*Elset, elset=ROUGH\n" + _fmt_ids(eid[rough[I, J, K]]))
        if lean:
            f.write("*Include, input=monitor_elset.inp\n")

        solid = ~fluid

        def neighbour_solid(di, dj, dk):
            ii, jj, kk2 = I + di, J + dj, K + dk
            inside = (ii >= 0) & (ii < nx) & (jj >= 0) & (jj < ny) & (kk2 >= 0) & (kk2 < nz)
            res = np.zeros(len(I), bool)
            res[inside] = solid[ii[inside], jj[inside], kk2[inside]]
            return res, ~inside

        faces = {"S1": (0, 0, -1), "S2": (0, 0, 1), "S3": (0, -1, 0), "S4": (1, 0, 0), "S5": (0, 1, 0), "S6": (-1, 0, 0)}
        wall_parts, bnd = [], {}
        for sname, (di, dj, dk) in faces.items():
            ns, outside = neighbour_solid(di, dj, dk)
            if ns.any():
                f.write("*Elset, elset=W_%s\n" % sname)
                f.write(_fmt_ids(eid[ns]))
                wall_parts.append(("W_" + sname, sname))
            bnd[sname] = outside
        # ground = bottom of domain
        f.write("*Elset, elset=G_S1\n" + _fmt_ids(eid[bnd["S1"]]))
        wall_parts.append(("G_S1", "S1"))
        f.write("*Surface, type=ELEMENT, name=WALLS\n" + "".join("%s, %s\n" % p for p in wall_parts))
        f.write("*Elset, elset=E_TOP\n" + _fmt_ids(eid[bnd["S2"]]))
        f.write("*Surface, type=ELEMENT, name=TOP\nE_TOP, S2\n")
        f.write("*Elset, elset=E_OUT\n" + _fmt_ids(eid[bnd["S4"]]))
        f.write("*Surface, type=ELEMENT, name=OUTLET\nE_OUT, S4\n")
        f.write("*Elset, elset=E_SNM\n" + _fmt_ids(eid[bnd["S3"]]))
        f.write("*Elset, elset=E_SNP\n" + _fmt_ids(eid[bnd["S5"]]))
        f.write("*Surface, type=ELEMENT, name=SIDES\nE_SNM, S3\nE_SNP, S5\n")
        inl = bnd["S6"]
        f.write("*Elset, elset=E_IN\n" + _fmt_ids(eid[inl]))
        f.write("*Surface, type=ELEMENT, name=INLET\nE_IN, S6\n")
        in_layers = []
        for kk in range(nz):
            selk = inl & (K == kk)
            if selk.any():
                f.write("*Elset, elset=EI%03d\n" % kk + _fmt_ids(eid[selk]))
                f.write("*Surface, type=ELEMENT, name=IN%03d\nEI%03d, S6\n" % (kk, kk))
                in_layers.append(kk)

        fl = flow["fluid"]
        f.write("*Fluid Section, elset=ALL\nAIR\n")
        f.write("*Material, name=AIR\n*Density\n%g,\n*Viscosity\n%g\n" % (fl["rho_kg_m3"], fl["rho_kg_m3"] * fl["nu_m2_s"]))
        f.write("*Initial Conditions, type=DENSITY, ELEMENT AVERAGE\nALL, %g\n" % fl["rho_kg_m3"])
        if init is None:
            f.write("*Initial Conditions, type=VELOCITY, ELEMENT AVERAGE\n")
            f.write("".join("L%03d, 1, %.5f\nL%03d, 2, 0.\nL%03d, 3, 0.\n" % (kk, U[kk], kk, kk) for kk in range(nz)))
            f.write("*Initial Conditions, type=TURBKE, ELEMENT AVERAGE\nALL, %.6g\n" % k[0])
            f.write("*Initial Conditions, type=TURBEPS, ELEMENT AVERAGE\n")
            f.write("".join("L%03d, %.6g\n" % (kk, eps[kk]) for kk in range(nz)))
        else:
            # warm start: element-by-element values from a finished run on the identical mesh.
            # Split into many keyword blocks: one huge block trips an internal .sim
            # dataset size assertion (SMASimDataset blockSz <= iosz) on 2.5 M elements.
            ids_all = eid.tolist()
            CH = 50000
            for c0 in range(0, len(ids_all), CH):
                part = ids_all[c0:c0 + CH]
                f.write("*Initial Conditions, type=VELOCITY, ELEMENT AVERAGE\n")
                f.write("".join("%d, 1, %.6g\n%d, 2, %.6g\n%d, 3, %.6g\n" % (e, vx, e, vy, e, vz)
                                for e in part for vx, vy, vz in [init["V"][e]]))
                f.write("*Initial Conditions, type=TURBKE, ELEMENT AVERAGE\n")
                f.write("".join("%d, %.6g\n" % (e, init["TURBKE"][e]) for e in part))
                f.write("*Initial Conditions, type=TURBEPS, ELEMENT AVERAGE\n")
                f.write("".join("%d, %.6g\n" % (e, init["TURBEPS"][e]) for e in part))

        f.write("*Step, name=RANS\n*CFD, INCOMPRESSIBLE NAVIER STOKES, STEADY STATE\n%d\n" % (iters or sol["max_iterations"][case]))
        f.write("*Momentum Equation Solver, type=ILUFGMRES, convergence=ON\n%s\n" % sol["momentum"])
        f.write("*Turbulence Equation Solver, type=ILUFGMRES, convergence=ON\n%s\n" % sol["turbulence_solver"])
        f.write("*Pressure Equation Solver, type=AMG, convergence=ON\n%s\n%s\n" % (sol["pressure"], sol["pressure_smoother"]))
        f.write("*Turbulence Model, type=%s\n" % sol["turbulence"])
        if rough.any():
            f.write("*Dload\nROUGH, BX, %.6g\n" % bx)
        f.write("*Fluid Boundary, type=SURFACE\n")
        for kk in in_layers:
            f.write("IN%03d, VELX, %.5f\nIN%03d, VELY, 0.\nIN%03d, VELZ, 0.\nIN%03d, TURBKE, %.6g\nIN%03d, TURBEPS, %.6g\n"
                    % (kk, U[kk], kk, kk, kk, k[kk], kk, eps[kk]))
        f.write("WALLS, VELX, 0.\nWALLS, VELY, 0.\nWALLS, VELZ, 0.\nWALLS, DIST, 0.\n")
        f.write("TOP, VELX, %.5f\nTOP, VELY, 0.\nTOP, VELZ, 0.\n" % Utop)
        f.write("SIDES, VELY, 0.\n")
        f.write("OUTLET, P, 0.\n")
        f.write("*Restart, write, frequency=0\n")
        if lean:
            # velocity at the monitor stencils only (elset from monitor_elset.inp); the full set once, at the last iteration
            f.write("*Output, field, frequency=%d\n*Element Output, elset=MONITOR\nV\n" % (out_freq or sol["output_frequency"]))
            f.write("*Output, field, frequency=%d\n*Element Output\nV, TURBKE, TURBEPS, TURBNU\n*Node Output\nPRESSURE\n"
                    % (iters or sol["max_iterations"][case]))
        else:
            f.write("*Output, field, frequency=%d\n*Element Output\nV, TURBKE, TURBEPS, TURBNU\n*Node Output\nPRESSURE\n" % (out_freq or sol["output_frequency"]))
        f.write("*Output, history, frequency=10\n*Surface Output, surface=INLET\nMASSFLOW\n*Surface Output, surface=OUTLET\nMASSFLOW\n")
        f.write("*Surface Output, surface=TOP\nMASSFLOW\n")
        f.write("*End Step\n")


# ---------------------------------------------------------------- post
def post(args):
    d = path("cases", args.case_id)
    meta = load("cases", args.case_id, "case_meta.json")
    g = np.load(os.path.join(d, "grid.npz"))
    fz = np.load(os.path.join(d, args.case_id + (args.fields_suffix or "_fields.npz")))
    xs, ys, zs, solid = g["xs"], g["ys"], g["zs"], g["solid"]
    nx, ny, nz = solid.shape
    lab = fz["labels"].astype(np.int64) - 1
    Vf = np.full((nx * ny * nz, 3), np.nan)
    Vf[lab] = fz["V"]
    Kf = np.full(nx * ny * nz, np.nan)
    if "TURBKE" in fz:
        Kf[fz["labels_k"].astype(np.int64) - 1] = fz["TURBKE"]
    V = Vf.reshape(nz, ny, nx, 3).transpose(2, 1, 0, 3)          # element id = 1 + i + nx*(j + ny*k)
    Kc = Kf.reshape(nz, ny, nx).transpose(2, 1, 0)
    xc, yc, zc = 0.5 * (xs[1:] + xs[:-1]), 0.5 * (ys[1:] + ys[:-1]), 0.5 * (zs[1:] + zs[:-1])
    out = path("results", args.case_id + (args.out_suffix or ""))
    if os.path.exists(out):
        sys.exit("ABORT: %s exists - results are never overwritten" % out)
    os.makedirs(out)
    U10 = load("config", "flow.json")["abl"]["Uref_m_s"]
    flowv = meta["flow_vector_local"]

    def cell(s, n, z):
        i = np.searchsorted(xs, s) - 1
        j = np.searchsorted(ys, n) - 1
        k = np.searchsorted(zs, z) - 1
        return i, j, k

    def sample(s, n, z):
        """Trilinear interpolation of cell-centre values; NaN if any stencil cell is solid."""
        out_v = []
        i = np.clip(np.searchsorted(xc, s) - 1, 0, nx - 2)
        j = np.clip(np.searchsorted(yc, n) - 1, 0, ny - 2) if ny > 1 else 0
        k = np.clip(np.searchsorted(zc, z) - 1, 0, nz - 2)
        tx = np.clip((s - xc[i]) / (xc[i + 1] - xc[i]), 0, 1)
        ty = np.clip((n - yc[j]) / (yc[j + 1] - yc[j]), 0, 1) if ny > 1 else 0.0
        tz = np.clip((z - zc[k]) / (zc[k + 1] - zc[k]), 0, 1)
        acc = np.zeros(3)
        for di, wx in ((0, 1 - tx), (1, tx)):
            for dj, wy in ((0, 1 - ty), (1, ty)):
                for dk, wz in ((0, 1 - tz), (1, tz)):
                    w = wx * wy * wz
                    if w == 0:
                        continue
                    val = V[i + di, min(j + dj, ny - 1), k + dk]
                    if np.isnan(val).any():
                        return None
                    acc += w * val
        return acc

    report = {"case_id": args.case_id}
    if meta["case"] == "P0":
        from windlib.abl import profile
        a = load("config", "flow.json")["abl"]
        rows = []
        for s_st in (meta["domain_s"][0] + 5.0, 0.0):
            for z in (1.5, 5, 10, 15, 80):
                v3 = sample(s_st, 0.0, z)
                Ut = profile(z, a["Uref_m_s"], a["zref_m"], a["z0_m"], a["kappa"])[0]
                i, j, k = cell(s_st, 0.0, z)
                kt = meta["u_star"] ** 2 / math.sqrt(meta["Cmu_model"])
                kv = float(Kc[i, min(j, ny - 1), k])
                rows.append({"station_s_m": s_st, "z_m": z, "U_target": Ut, "U_sim": float(v3[0]), "U_rel_err": float(v3[0] / Ut - 1),
                             "k_target": kt, "k_sim": kv, "k_rel_err": kv / kt - 1})
        core = [r for r in rows if r["station_s_m"] == 0.0]
        report["profile"] = rows
        report["P0_pass_U5pct_k10pct_core"] = all(abs(r["U_rel_err"]) <= 0.05 and abs(r["k_rel_err"]) <= 0.10 for r in core)
    else:
        site = load("config", "site_g1.json")
        rows = []
        for pid, rect in site["patches_xy_minmax"].items():
            for z in site["heights_agl_m"]:
                uh, w = [], []
                pts = patch_points(rect, 1.0)
                for (x, y) in pts:
                    s, n = to_wind_frame(x, y, flowv)
                    v3 = sample(s, n, z)
                    if v3 is None:
                        continue
                    uh.append(math.hypot(v3[0], v3[1]))
                    w.append(v3[2])
                vf = len(uh) / len(pts)
                rows.append({"case_id": args.case_id, "patch_id": pid, "z_agl_m": z,
                             "Uh_mean": float(np.mean(uh)) if uh else None,
                             "Uh_p90_space": float(np.percentile(uh, 90)) if uh else None,
                             "K": float(np.mean(uh)) / U10 if uh else None,
                             "w_mean": float(np.mean(w)) if w else None, "valid_fraction": vf})
        report["patches"] = rows
        get = lambda p: next((r["K"] for r in rows if r["patch_id"] == p and r["z_agl_m"] == 1.5), None)  # noqa: E731
        if get("L_front") is not None and get("O_across") is not None:
            report["DeltaK_1p5m"] = get("L_front") - get("O_across")
            report["DeltaK_F_1p5m"] = get("L_front") - get("F_edge") if get("F_edge") is not None else None
        if not args.no_figures:
            figures(out, meta, site, xs, ys, zs, xc, yc, zc, V, solid, U10)
    with open(os.path.join(out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    print(json.dumps(report, indent=1, ensure_ascii=False)[:4000])


# ---------------------------------------------------------------- iteration monitor (task book 6.2)
def patch_stencils(case_id):
    """For every patch / height / sample point: the 8 trilinear (element label, weight)
    pairs, or None when a stencil cell is solid (same rule as post)."""
    meta = load("cases", case_id, "case_meta.json")
    g = np.load(path("cases", case_id, "grid.npz"))
    xs, ys, zs, solid = g["xs"], g["ys"], g["zs"], g["solid"]
    nx, ny, nz = solid.shape
    xc, yc, zc = 0.5 * (xs[1:] + xs[:-1]), 0.5 * (ys[1:] + ys[:-1]), 0.5 * (zs[1:] + zs[:-1])
    site = load("config", "site_g1.json")
    out = {}
    for pid, rect in site["patches_xy_minmax"].items():
        for z in site["heights_agl_m"]:
            pts = []
            for (x, y) in patch_points(rect, 1.0):
                s, n = to_wind_frame(x, y, meta["flow_vector_local"])
                i = int(np.clip(np.searchsorted(xc, s) - 1, 0, nx - 2))
                j = int(np.clip(np.searchsorted(yc, n) - 1, 0, ny - 2))
                k = int(np.clip(np.searchsorted(zc, z) - 1, 0, nz - 2))
                tx = float(np.clip((s - xc[i]) / (xc[i + 1] - xc[i]), 0, 1))
                ty = float(np.clip((n - yc[j]) / (yc[j + 1] - yc[j]), 0, 1))
                tz = float(np.clip((z - zc[k]) / (zc[k + 1] - zc[k]), 0, 1))
                st = []
                for di, wx in ((0, 1 - tx), (1, tx)):
                    for dj, wy in ((0, 1 - ty), (1, ty)):
                        for dk, wz in ((0, 1 - tz), (1, tz)):
                            w = wx * wy * wz
                            if w > 0:
                                st.append((1 + (i + di) + nx * ((j + dj) + ny * (k + dk)), w, solid[i + di, j + dj, k + dk]))
                pts.append(None if any(sd for _, _, sd in st) else [(lab, w) for lab, w, _ in st])
            out[(pid, z)] = pts
    return out


def monitor(args):
    d = path("cases", args.case_id)
    st = patch_stencils(args.case_id)
    if args.prepare:
        labels = sorted({lab for pts in st.values() for p in pts if p for lab, _ in p})
        np.save(os.path.join(d, "monitor_labels.npy"), np.array(labels, dtype=np.int64))
        print("wrote %d monitor labels" % len(labels))
        return
    mz = np.load(os.path.join(d, args.case_id + "_monitor.npz"))
    labels, frames, V = mz["labels"], mz["frames"], mz["V"]           # V: (n_frames, n_labels, 3)
    pos = {int(l): i for i, l in enumerate(labels)}
    U10 = load("config", "flow.json")["abl"]["Uref_m_s"]
    series = {}
    for key, pts in st.items():
        ks = []
        for f in range(len(frames)):
            uh = [math.hypot(*sum(w * V[f, pos[lab], :2] for lab, w in p)) for p in pts if p]
            ks.append(float(np.mean(uh)) / U10 if uh else float("nan"))
        series[key] = np.array(ks)
    it = frames.astype(float)
    N, W = it.max(), args.window
    last = (it > N - W) & (it <= N)
    prev = (it > N - 2 * W) & (it <= N - W)
    rows, ok = [], True
    for (pid, z), ks in series.items():
        m1, m0 = float(ks[last].mean()), float(ks[prev].mean())
        sd = float(ks[last].std())
        passed = abs(m1 - m0) < args.tol
        ok &= passed
        rows.append({"patch_id": pid, "z_agl_m": z, "K_window_last": m1, "K_window_prev": m0, "diff": m1 - m0,
                     "std_last": sd, "min_last": float(ks[last].min()), "max_last": float(ks[last].max()), "pass": passed})
    dk = series[("L_front", 1.5)] - series[("O_across", 1.5)]
    dkf = series[("L_front", 1.5)] - series[("F_edge", 1.5)]
    rep = {"case_id": args.case_id, "frames": it.tolist(), "window": W, "tol_K": args.tol,
           "frames_in_last_window": int(last.sum()), "frames_in_prev_window": int(prev.sum()),
           "criterion": "|mean(last window) - mean(previous window)| < 0.01 U10 for every patch and height (task book 6.2)",
           "all_pass": bool(ok), "rows": rows,
           "DeltaK_1p5m": {"last": float(dk[last].mean()), "prev": float(dk[prev].mean()), "std_last": float(dk[last].std())},
           "DeltaK_F_1p5m": {"last": float(dkf[last].mean()), "prev": float(dkf[prev].mean()), "std_last": float(dkf[last].std())},
           "series": {"%s@%g" % k: v.tolist() for k, v in series.items()}}
    out = path("results", args.case_id + "_monitor")
    if os.path.exists(out):
        sys.exit("ABORT: %s exists - results are never overwritten" % out)
    os.makedirs(out)
    with open(os.path.join(out, "monitor.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, indent=1)
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axs = plt.subplots(2, 2, figsize=(13, 8), dpi=100, sharex=True)
    for ax, z in zip(axs.flat, (1.5, 5, 10, 15)):
        for pid in ("L_front", "O_across", "F_edge", "F_centre", "L_back"):
            ax.plot(it, series[(pid, z)], label=pid, lw=1.2)
        ax.axvspan(N - W, N, color="0.9")
        ax.axvspan(N - 2 * W, N - W, color="0.95")
        ax.set_title("z = %g m" % z)
        ax.set_ylabel("K = Uh / U10")
        ax.grid(alpha=0.3)
    axs[1, 0].set_xlabel("iteration")
    axs[1, 1].set_xlabel("iteration")
    axs[0, 0].legend(fontsize=8)
    fig.suptitle("%s: patch K vs iteration (shaded: last two %d-iteration windows)" % (args.case_id, W))
    fig.tight_layout()
    fig.savefig(os.path.join(out, "monitor.png"))
    plt.close(fig)
    print("all_pass=%s  DeltaK(1.5 m) last=%.4f prev=%.4f std=%.4f" % (ok, rep["DeltaK_1p5m"]["last"], rep["DeltaK_1p5m"]["prev"], rep["DeltaK_1p5m"]["std_last"]))
    for r in rows:
        print("%-9s %5g last %.4f prev %.4f diff %+.4f std %.4f %s" % (r["patch_id"], r["z_agl_m"], r["K_window_last"], r["K_window_prev"], r["diff"], r["std_last"], "" if r["pass"] else "FAIL"))


def figures(out, meta, site, xs, ys, zs, xc, yc, zc, V, solid, U10):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly, Rectangle
    flowv = meta["flow_vector_local"]
    # local-frame plan view: resample cell centres back to local x, y
    S, N = np.meshgrid(xc, yc, indexing="ij")
    X = S * flowv[0] - N * flowv[1]
    Y = S * flowv[1] + N * flowv[0]
    for z in (1.5, 10):
        k = int(np.searchsorted(zc, z))
        k = max(0, min(k, len(zc) - 1))
        Uh = np.hypot(V[:, :, k, 0], V[:, :, k, 1]) / U10
        fig, ax = plt.subplots(figsize=(12, 11), dpi=110)
        pc = ax.pcolormesh(X, Y, np.ma.masked_invalid(Uh), shading="nearest", cmap="viridis", vmin=0, vmax=1.6)
        fig.colorbar(pc, ax=ax, label="K = Uh / U10 at z = %.2f m (cell layer)" % zc[k])
        sub = (slice(None, None, 4), slice(None, None, 4))
        Ux = V[:, :, k, 0] * flowv[0] - V[:, :, k, 1] * flowv[1]
        Uy = V[:, :, k, 0] * flowv[1] + V[:, :, k, 1] * flowv[0]
        ax.quiver(X[sub], Y[sub], Ux[sub], Uy[sub], color="w", scale=60, width=0.0015)
        for b in site["buildings"]:
            ax.add_patch(MPoly(b["xy"], closed=True, fill=False, ec="k", lw=0.6))
        for pid, r in site["patches_xy_minmax"].items():
            ax.add_patch(Rectangle((r[0], r[2]), r[1] - r[0], r[3] - r[2], fill=False, ec="r", lw=1.5))
            ax.text(r[1] + 2, r[3], pid, color="r", fontsize=8)
        ax.set_xlim(-250, 250)
        ax.set_ylim(-200, 250)
        ax.set_aspect("equal")
        ax.set_title("%s  z=%.1f m  wind from %.0f deg true (delta=%g)" % (meta["case_id"], zc[k], meta["wind_from_true_deg"], meta["delta_deg"]))
        ax.set_xlabel("x local (m), along road")
        ax.set_ylabel("y local (m)")
        fig.tight_layout()
        fig.savefig(os.path.join(out, "plan_z%s.png" % ("%g" % z).replace(".", "p")))
        plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--case", choices=["P0", "P1"], required=True)
    b.add_argument("--level", default="Mc")
    b.add_argument("--delta", type=float, default=0.0)
    b.add_argument("--no-rough", action="store_true", help="omit the unresolved-roughness momentum sink")
    b.add_argument("--rough-h", type=float, default=None, help="override rough_layer.h_m")
    b.add_argument("--tag", default="", help="suffix for the case id (sensitivity variants)")
    b.add_argument("--variant", default="BASE", help="P3/P4 ablation geometry from config ablation_variants (BASE = reviewed G1)")
    b.add_argument("--lean-output", action="store_true",
                   help="write only V every --out-freq iterations and the full field set at the last iteration")
    b.add_argument("--core", choices=("box", "key"), default="box",
                   help="core refinement region: 'box' = core_local rectangle (its bounding box grows with rotation), "
                        "'key' = wind-aligned box around core_key buildings and all patches")
    b.add_argument("--init-from", default="", help="warm start from this case's final fields (identical mesh required)")
    b.add_argument("--iters", type=int, default=None, help="override max iterations")
    b.add_argument("--init-fields", default="", help="fields file suffix of the init case, e.g. _fields_f0360.npz")
    b.add_argument("--dry", action="store_true", help="only report grid size, write nothing")
    b.add_argument("--out-freq", type=int, default=None, help="override field-output frequency (iterations)")
    p = sub.add_parser("post")
    p.add_argument("--case-id", required=True)
    p.add_argument("--fields-suffix", default="", help="e.g. _fields_f1250.npz for an earlier ODB frame")
    p.add_argument("--out-suffix", default="", help="results folder suffix, e.g. _f1250")
    p.add_argument("--no-figures", action="store_true")
    m = sub.add_parser("monitor")
    m.add_argument("--case-id", required=True)
    m.add_argument("--prepare", action="store_true", help="write monitor_labels.npy for abaqus_odb_extract.py ... monitor")
    m.add_argument("--window", type=int, default=200)
    m.add_argument("--tol", type=float, default=0.01, help="K tolerance (= 0.01 U10)")
    a = ap.parse_args()
    {"build": build, "post": post, "monitor": monitor}[a.cmd](a)


if __name__ == "__main__":
    main()
