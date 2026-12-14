"""End-to-end check of the post-processing chain on SYNTHETIC exports (no CFD)."""
import csv
import os
import tempfile
import unittest

import _path  # noqa: F401
import analyze
from windlib.abl import drift_check, profile
from windlib.postproc import decompose

CASE = {"case_id": "SYN", "geometry_version": "G0_concept", "direction_type": "relative", "angle_deg": 0.0,
        "U10": 4.0, "z0": 0.3, "mesh_id": "M_coarse"}


def synthetic_export(p, speeds):
    """Write a STAR-style CSV with a uniform horizontal speed per patch."""
    with open(path_probes(), encoding="utf-8") as f, open(p, "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g)
        w.writerow(["X (m)", "Y (m)", "Z (m)", "Velocity[i] (m/s)", "Velocity[j] (m/s)", "Velocity[k] (m/s)"])
        for r in csv.DictReader(f):
            s = speeds.get(r["patch_id"], 2.0)
            w.writerow([r["x_m"], r["y_m"], r["z_agl_m"], -0.6 * s, 0.8 * s, 0.0])   # |Uh| = s


def path_probes():
    return os.path.join(_path.ROOT, "geometry", "probes", "probes_patches.csv")


@unittest.skipUnless(os.path.exists(path_probes()), "run scripts/build.py first")
class EndToEnd(unittest.TestCase):
    def test_patch_table_and_decomposition(self):
        with tempfile.TemporaryDirectory() as td:
            base, ref = os.path.join(td, "base.csv"), os.path.join(td, "ref.csv")
            synthetic_export(base, {"L_front": 3.2, "O_across": 0.8})
            synthetic_export(ref, {"L_front": 2.0, "O_across": 2.0})
            Kb = {r["patch_id"]: r["K"] for r in analyze.patch_table(CASE, base) if r["z_agl_m"] == 1.5}
            Kr = {r["patch_id"]: r["K"] for r in analyze.patch_table(CASE, ref) if r["z_agl_m"] == 1.5}
            d = decompose(Kb, Kr)
            self.assertAlmostEqual(d["DeltaK_BASE"], 0.60)
            self.assertAlmostEqual(d["A_library"], 0.30)
            self.assertAlmostEqual(d["S_opposite"], 0.30)

    def test_missing_export_points_give_na(self):
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, "empty.csv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("x,y,z,ux,uy,uz\n")
            rows = analyze.patch_table(CASE, p)
            self.assertTrue(all(r["K"] is None and r["status"] == "no_valid_points" for r in rows))


class Drift(unittest.TestCase):
    def test_exact_profile_passes_and_drift_fails(self):
        zs = (1.5, 5, 10, 15, 80)
        exact = [(z, profile(z, 4.0)[0], profile(z, 4.0)[1]) for z in zs]
        self.assertTrue(drift_check(exact, 4.0)["pass"])
        drifted = [(z, U * (0.93 if z == 1.5 else 1.0), k) for z, U, k in exact]
        self.assertFalse(drift_check(drifted, 4.0)["pass"])
        k_drift = [(z, U, k * 1.15) for z, U, k in exact]
        self.assertFalse(drift_check(k_drift, 4.0)["pass"])
        self.assertFalse(drift_check([], 4.0)["pass"])


if __name__ == "__main__":
    unittest.main()
