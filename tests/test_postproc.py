"""Synthetic numbers below are invented test values, NOT Jiujiang results."""
import os
import tempfile
import unittest

import _path  # noqa: F401
from windlib.postproc import (patch_points, patch_stats, K, decompose, interaction, common_valid,
                              percentile, read_velocity_table, match, fmt, NA)

U10 = 4.0


def uniform(n, speed, w=0.0):
    return [(speed, 0.0, w)] * n


class Decomposition(unittest.TestCase):
    def test_task_book_case(self):
        base = {"L_front": K(3.2, U10), "O_across": K(0.8, U10)}
        ref = {"L_front": K(2.0, U10), "O_across": K(2.0, U10)}
        d = decompose(base, ref)
        self.assertAlmostEqual(d["DeltaK_BASE"], 0.60)
        self.assertAlmostEqual(d["A_library"], 0.30)
        self.assertAlmostEqual(d["S_opposite"], 0.30)
        self.assertAlmostEqual(d["DeltaK_REF"], 0.0)
        self.assertAlmostEqual(d["identity_residual"], 0.0, places=12)

    def test_both_calm(self):
        d = decompose({"L_front": 0.0, "O_across": 0.0}, {"L_front": 0.5, "O_across": 0.5})
        self.assertEqual(d["DeltaK_BASE"], 0.0)           # zero is a value, not NA
        self.assertAlmostEqual(d["A_library"], -0.5)
        self.assertAlmostEqual(d["S_opposite"], 0.5)

    def test_opposite_near_zero(self):
        d = decompose({"L_front": 0.6, "O_across": 1e-6}, {"L_front": 0.5, "O_across": 0.5})
        self.assertAlmostEqual(d["DeltaK_BASE"], 0.599999)
        self.assertAlmostEqual(d["identity_residual"], 0.0, places=12)

    def test_ref_asymmetric(self):
        d = decompose({"L_front": 0.7, "O_across": 0.3}, {"L_front": 0.6, "O_across": 0.45})
        self.assertAlmostEqual(d["DeltaK_REF"], 0.15)
        self.assertAlmostEqual(d["A_library"], 0.1)
        self.assertAlmostEqual(d["S_opposite"], 0.15)
        self.assertAlmostEqual(d["DeltaK_BASE"], d["DeltaK_REF"] + d["A_library"] + d["S_opposite"])

    def test_both_sides_slower_but_library_relatively_faster(self):
        d = decompose({"L_front": 0.4, "O_across": 0.2}, {"L_front": 0.5, "O_across": 0.5})
        self.assertGreater(d["DeltaK_BASE"], 0)
        self.assertLess(d["A_library"], 0)                # no absolute acceleration

    def test_missing_is_na_not_zero(self):
        d = decompose({"L_front": 0.8, "O_across": NA}, {"L_front": 0.5, "O_across": 0.5})
        self.assertIs(d["DeltaK_BASE"], NA)
        self.assertIs(d["S_opposite"], NA)
        self.assertIs(d["identity_residual"], NA)
        self.assertAlmostEqual(d["A_library"], 0.3)
        self.assertEqual(fmt(d["DeltaK_BASE"]), "NA")
        self.assertIs(K(NA, U10), NA)

    def test_interaction(self):
        self.assertAlmostEqual(interaction(0.6, 0.3, 0.4, 0.1), 0.0)
        self.assertAlmostEqual(interaction(0.6, 0.3, 0.4, 0.3), 0.2)
        self.assertIs(interaction(0.6, NA, 0.4, 0.1), NA)


class PatchStats(unittest.TestCase):
    def test_grid_is_equal_area(self):
        pts = patch_points([-25, 0, 29, 37], 1.0)
        self.assertEqual(len(pts), 200)
        self.assertAlmostEqual(min(p[0] for p in pts), -24.5)
        self.assertAlmostEqual(max(p[1] for p in pts), 36.5)

    def test_no_valid_points(self):
        s = patch_stats(uniform(4, 3.0), [False] * 4)
        self.assertIs(s["Uh_mean"], NA)
        self.assertEqual(s["valid_fraction"], 0.0)
        self.assertIs(patch_stats([], [])["valid_fraction"], NA)

    def test_missing_solver_points_and_mask(self):
        vel = [(3.0, 4.0, 1.0), None, (0.0, 0.0, -1.0), (6.0, 8.0, 0.0)]
        s = patch_stats(vel, [True, True, True, False])
        self.assertAlmostEqual(s["Uh_mean"], 2.5)            # (5 + 0) / 2
        self.assertAlmostEqual(s["w_mean"], 0.0)
        self.assertAlmostEqual(s["valid_fraction"], 0.5)

    def test_common_mask(self):
        box = {"h": 10, "xy": [(0, 0), (2, 0), (2, 2), (0, 2)]}
        pts = [(1, 1, 1.5), (1, 1, 12.0), (5, 5, 1.5)]
        self.assertEqual(common_valid(pts, [[], [box]]), [False, True, True])

    def test_percentile(self):
        self.assertAlmostEqual(percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 90), 9.1)
        self.assertIs(percentile([], 90), NA)

    def test_read_star_style_table(self):
        fd, p = tempfile.mkstemp(suffix=".csv")
        os.close(fd)
        try:
            with open(p, "w", encoding="utf-8") as f:
                f.write('"Velocity[i] (m/s)","Velocity[j] (m/s)","Velocity[k] (m/s)","X (m)","Y (m)","Z (m)"\n')
                f.write("1.0,2.0,0.1,-24.5,29.5,1.5\n")
            t = read_velocity_table(p)
            got = match([(-24.5, 29.5, 1.5), (-23.5, 29.5, 1.5)], t)
            self.assertEqual(got[0], (1.0, 2.0, 0.1))
            self.assertIsNone(got[1])
        finally:
            os.remove(p)


if __name__ == "__main__":
    unittest.main()
