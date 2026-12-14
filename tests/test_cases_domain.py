import json
import unittest

import _path  # noqa: F401
from windlib import path
from windlib.geometry import load_site, resolve_buildings
from windlib.cases import expand, check_pairs
from windlib.domain import domain_box, frontal_area, cell_estimate
from windlib.transforms import relative_to_local

SITE = load_site(path("config", "site_g0.json"))
with open(path("config", "cases.json"), encoding="utf-8") as f:
    CFG = json.load(f)


class Cases(unittest.TestCase):
    def setUp(self):
        self.cases = expand(CFG)

    def test_p0_p1_present(self):
        ids = [c["case_id"] for c in self.cases]
        self.assertIn("P0_EMPTY_REL_p000_U4_Mc", ids)
        self.assertIn("P1_BASE_REL_p000_U4_Mc", ids)

    def test_p2_directions(self):
        p2 = [c["dir_tag"] for c in self.cases if c["phase"] == "P2"]
        self.assertEqual(p2, ["REL_m060", "REL_m030", "REL_p000", "REL_p030", "REL_p060", "REL_p180"])
        reuse = [c for c in self.cases if c["phase"] == "P2" and c.get("reuse_of")]
        self.assertEqual([c["reuse_of"] for c in reuse], ["P1_BASE_REL_p000_U4_Mc"])

    def test_no_true_north_names_while_uncalibrated(self):
        self.assertFalse(any("TRUE_" in c["case_id"] or "NE" in c["dir_tag"] for c in self.cases))

    def test_ablation_pairs_single_factor(self):
        rep = check_pairs(SITE, CFG, self.cases)
        for r in rep:
            self.assertTrue(r["ok"], r)
            self.assertGreater(r["matched_case_pairs"], 0, r["pair"])

    def test_ablation_check_catches_extra_change(self):
        bad = json.loads(json.dumps(CFG))
        bad["variants"]["REMOVE"]["remove_ids"] = ["S1"]     # removes more than declared
        rep = {r["pair"]: r for r in check_pairs(SITE, bad, expand(bad))}
        self.assertFalse(rep["BASE vs REMOVE"]["ok"])
        cases = expand(CFG)
        for c in cases:
            if c["geometry_key"] == "LOW":
                c["z0"] = 0.1                                   # setting drift
        rep = {r["pair"]: r for r in check_pairs(SITE, CFG, cases)}
        self.assertFalse(rep["BASE vs LOW"]["ok"])

    def test_tree_deferred(self):
        self.assertTrue(all(c["status"] == "deferred" for c in self.cases if c["geometry_key"] == "TREE"))


class Domain(unittest.TestCase):
    def test_task_book_example(self):
        # H = 80 m, 500 m x 500 m block -> 2100 x 1300 x 480 m and > 1.3e9 cells at 1 m
        block = [{"h": 80, "xy": [(0, 0), (500, 0), (500, 500), (0, 500)]}]
        box = domain_box(block, relative_to_local(180), 80.0)
        self.assertAlmostEqual(box["L"], 2100)
        self.assertAlmostEqual(box["W"], 1300)
        self.assertAlmostEqual(box["Ht"], 480)
        self.assertGreater(box["volume_m3"] / 1.0 ** 3, 1.3e9)

    def test_frontal_area_union(self):
        # two 10 m wide blocks one behind the other: union counts the taller only
        b = [{"h": 20, "xy": [(0, 0), (10, 0), (10, 10), (0, 10)]},
             {"h": 30, "xy": [(30, 0), (40, 0), (40, 10), (30, 10)]}]
        self.assertAlmostEqual(frontal_area(b, relative_to_local(0)), 300.0, places=6)
        self.assertAlmostEqual(frontal_area(b, relative_to_local(90)), 500.0, places=6)

    def test_cell_estimate_nested(self):
        z = [{"id": "a", "box": [0, 10, 0, 10, 0, 10], "dx_range": [1, 2]},
             {"id": "b", "box": None, "dx_range": [5, 10]}]
        est = cell_estimate(z, 10000.0)
        self.assertAlmostEqual(est[0]["N_high"], 1000)
        self.assertAlmostEqual(est[1]["exclusive_volume_m3"], 9000)
        with self.assertRaises(ValueError):
            cell_estimate([{"id": "a", "box": [0, 10, 0, 10, 0, 10], "dx_range": [1, 2]},
                           {"id": "b", "box": [5, 20, 0, 20, 0, 20], "dx_range": [2, 4]}], 1e5)

    def test_g0_blockage_below_3pct(self):
        blds = resolve_buildings(SITE, {"scale_heights": {"groups": ["towers", "library", "opposite"], "factor": 1.2}})
        for d in (-60, -30, 0, 30, 60, 180):
            v = relative_to_local(d)
            box = domain_box(blds, v, 93.6)
            self.assertLess(frontal_area(blds, v) / (box["W"] * box["Ht"]), 0.03)


if __name__ == "__main__":
    unittest.main()
