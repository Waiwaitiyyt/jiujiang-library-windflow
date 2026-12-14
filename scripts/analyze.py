"""Post-processing CLI for LATER rounds (task book 6.2 / 7.1). Not used this round.

Each command reads solver exports and writes ONE new folder under results/;
it refuses to overwrite anything that already exists.

  patches    probe velocities -> per-patch / per-height table (result columns of 7.2 item 6)
  decompose  BASE + REF tables -> DeltaK, A_library, S_opposite (+ optional I)
  abl-drift  empty-domain profile export -> P0 drift check (U <= 5 %, k <= 10 %)

Velocity exports must be CSV with x, y, z and the three velocity components in
the LOCAL frame (STAR-style headers such as "Velocity[i] (m/s)" are accepted).
"""
import argparse
import csv
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from windlib import path                                                   # noqa: E402
from windlib.abl import drift_check                                        # noqa: E402
from windlib.postproc import (RESULT_COLUMNS, read_velocity_table, match, patch_stats, K,  # noqa: E402
                              decompose, interaction, fmt, NA)


def new_out_dir(name):
    d = path("results", name)
    if os.path.exists(d):
        sys.exit("ABORT: %s exists - results are never overwritten" % d)
    os.makedirs(d)
    return d


def load_probes():
    groups = {}
    with open(path("geometry", "probes", "probes_patches.csv"), encoding="utf-8") as f:
        for r in csv.DictReader(f):
            key = (r["patch_id"], float(r["z_agl_m"]))
            groups.setdefault(key, []).append(((float(r["x_m"]), float(r["y_m"]), float(r["z_agl_m"])), r["valid_common"] == "1"))
    return groups


def patch_table(case, velocity_csv, mass_error=None):
    """Rows (dicts with RESULT_COLUMNS) for one case."""
    table = read_velocity_table(velocity_csv)
    rows = []
    for (pid, z), items in sorted(load_probes().items()):
        pts = [p for p, _ in items]
        st = patch_stats(match(pts, table), [ok for _, ok in items])
        rows.append({"case_id": case["case_id"], "geometry_version": case["geometry_version"],
                     "direction_type": case["direction_type"], "angle_deg": case["angle_deg"], "U10": case["U10"],
                     "z0": case["z0"], "mesh_id": case["mesh_id"], "patch_id": pid, "z_agl_m": z,
                     "Uh_mean": st["Uh_mean"], "Uh_p90_space": st["Uh_p90_space"], "K": K(st["Uh_mean"], case["U10"]),
                     "w_mean": st["w_mean"], "valid_fraction": st["valid_fraction"], "mass_error": mass_error,
                     "status": "ok" if st["Uh_mean"] is not NA else "no_valid_points"})
    return rows


def write_rows(p, rows, cols):
    with open(p, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(cols)
        for r in rows:
            w.writerow([fmt(r.get(c)) if r.get(c) is None or isinstance(r.get(c), float) else r.get(c) for c in cols])


def read_K(table_csv, z):
    out = {}
    with open(table_csv, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if abs(float(r["z_agl_m"]) - z) < 1e-9:
                out[r["patch_id"]] = NA if r["K"] == "NA" else float(r["K"])
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("patches")
    a.add_argument("--case-id", required=True)
    a.add_argument("--velocity-csv", required=True)
    a.add_argument("--mass-error", type=float, default=None, help="|net mass flow| / inflow, from the solver report")
    b = sub.add_parser("decompose")
    b.add_argument("--base-table", required=True)
    b.add_argument("--ref-table", required=True)
    b.add_argument("--z", type=float, default=1.5)
    b.add_argument("--name", required=True)
    b.add_argument("--dk", nargs=4, type=float, metavar=("BASE", "REMOVE", "OPEN_OPP", "COMBINED"), help="optional DeltaK values for I")
    c = sub.add_parser("abl-drift")
    c.add_argument("--profile-csv", required=True, help="columns z_m,U_m_s,k_m2_s2 sampled in the core of the empty domain")
    c.add_argument("--case-id", required=True)
    args = ap.parse_args(argv)

    if args.cmd == "patches":
        with open(path("cases", "manifest.json"), encoding="utf-8") as f:
            case = {c["case_id"]: c for c in json.load(f)}[args.case_id]
        rows = patch_table(case, args.velocity_csv, args.mass_error)
        d = new_out_dir(args.case_id)
        write_rows(os.path.join(d, "patch_table.csv"), rows, RESULT_COLUMNS)
        print("wrote", os.path.join(d, "patch_table.csv"))
    elif args.cmd == "decompose":
        res = decompose(read_K(args.base_table, args.z), read_K(args.ref_table, args.z))
        if args.dk:
            res["I_interaction"] = interaction(*args.dk)
        d = new_out_dir("decomposition_" + args.name)
        with open(os.path.join(d, "decomposition.json"), "w", encoding="utf-8") as f:
            json.dump({k: ("NA" if v is NA else v) for k, v in res.items()}, f, indent=2)
        print(json.dumps({k: fmt(v) for k, v in res.items()}, indent=2))
    elif args.cmd == "abl-drift":
        with open(path("config", "flow.json"), encoding="utf-8") as f:
            abl = json.load(f)["abl"]
        with open(args.profile_csv, encoding="utf-8") as f:
            samples = [(float(r["z_m"]), float(r["U_m_s"]), float(r["k_m2_s2"]) if r.get("k_m2_s2") else None)
                       for r in csv.DictReader(f)]
        rep = drift_check(samples, abl["Uref_m_s"], zref=abl["zref_m"], z0=abl["z0_m"], kappa=abl["kappa"], Cmu=abl["Cmu"])
        d = new_out_dir("abl_drift_" + args.case_id)
        with open(os.path.join(d, "abl_drift.json"), "w", encoding="utf-8") as f:
            json.dump(rep, f, indent=2)
        print("P0 drift check:", "PASS" if rep["pass"] else "FAIL")
        return 0 if rep["pass"] else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
