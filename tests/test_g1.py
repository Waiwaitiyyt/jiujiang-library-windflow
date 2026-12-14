"""Offline acceptance checks for reviewed G1, including the actual export."""
import json
import math
import unittest

import _path  # noqa: F401
import build_g1 as g1
from windlib import path
from windlib.geometry import building_solid, mesh_checks, polygon_gap, resolve_buildings
from windlib.postproc import inside_solid

SITE = g1.load("config", "site_g1.json")
BS = {b["id"]: b for b in SITE["buildings"]}
REVIEW = g1.load("config", "g1_review.json")
INPUTS = g1.load("config", "g1_inputs.json")


class ReviewedSite(unittest.TestCase):
    def test_frame(self):
        _, ways, _ = g1.parse_osm(path("input", "fetched", "osm_map_850m.osm"))
        frame, roads = g1.road_frame(INPUTS, ways, SITE["origin_wgs84"])
        self.assertAlmostEqual(frame.beta, SITE["axis_x_azimuth_deg_true"], places=3)
        self.assertAlmostEqual(SITE["road_centreline_y_m"], sum(r["y"] for r in roads)/2, delta=.01)
        self.assertLess(min(r["y"] for r in roads), SITE["road_centreline_y_m"]-4)
        self.assertGreater(max(r["y"] for r in roads), SITE["road_centreline_y_m"]+4)
        reg, arrows = g1.registration(REVIEW)
        self.assertEqual(reg, SITE["registration"])
        self.assertLess(reg["holdout"]["rms_m"], 1.5)
        self.assertEqual(arrows, SITE["arrow_segments_xy"])

    def test_review_consistency(self):
        self.assertEqual(SITE["provenance"]["inputs_hash"], g1.digest([INPUTS, REVIEW]))
        self.assertTrue(set(REVIEW["removed"]).isdisjoint(BS))
        self.assertTrue(set(REVIEW["add"]).issubset(BS))
        for group, key in [("towers", "tower_ids"), ("opposite", "opposite")]:
            self.assertEqual({k for k, b in BS.items() if b["group"] == group}, set(REVIEW[key]))
            kept = resolve_buildings(SITE, {"remove_groups": [group]})
            self.assertEqual(set(BS) - {b["id"] for b in kept}, set(REVIEW[key]))
        self.assertEqual(len(REVIEW["tower_ids"]), 5)

    def test_open_land_and_no_collisions(self):
        report = g1.validate(SITE)
        self.assertTrue(report["ok"])
        self.assertTrue(all(not p["overlaps_buildings"] for p in report["patches"]))
        p = SITE["patches_xy_minmax"]
        self.assertEqual(p["L_front"][:2], p["O_across"][:2])
        self.assertLess(p["L_front"][3], SITE["road_centreline_y_m"])
        self.assertGreater(p["O_across"][2], SITE["road_centreline_y_m"])
        self.assertGreater(polygon_gap(BS["T11519"]["xy"], BS["T11517"]["xy"]), 10)
        self.assertFalse(inside_solid(-253, 172, 1.5, BS.values()))  # pool
        self.assertFalse(inside_solid(78, 232, 1.5, BS.values()))  # courtyard

    def test_elevated_decks_and_stepped_roof(self):
        for x, y in [(-62, 58), (15, 89)]:
            self.assertFalse(inside_solid(x, y, 1.5, BS.values()))
            self.assertTrue(inside_solid(x, y, 5.5, BS.values()))
        self.assertTrue(inside_solid(0, 9, 20, BS.values()))
        self.assertFalse(inside_solid(-30, 9, 20, BS.values()))
        self.assertTrue(inside_solid(-30, 9, 12, BS.values()))

    def test_stl_and_viewer_use_same_closed_solids(self):
        with open(path("geometry", "g1_view.html"), encoding="utf-8") as f:
            payload = json.loads(f.read().split("const data=", 1)[1].split(";\n", 1)[0])
        triangles = payload.pop("triangles")
        self.assertEqual(payload, SITE)
        exported = {}
        with open(path("geometry", "stl", "G1_BASE.stl"), encoding="ascii") as f:
            for line in f:
                tokens = line.split()
                if tokens[0] == "solid":
                    key = tokens[1]
                    self.assertNotIn(key, exported)
                    exported[key] = []
                elif tokens[0] == "vertex":
                    exported[key].append(tuple(map(float, tokens[1:])))
        self.assertEqual(list(exported), list(BS))
        self.assertEqual(len(triangles), len(BS))
        for (key, b), view in zip(BS.items(), triangles):
            pts = exported[key]
            tri = [tuple(pts[i:i+3]) for i in range(0, len(pts), 3)]
            expected, vol = building_solid(b)
            self.assertEqual(tri, expected)
            self.assertEqual(tri, [tuple(map(tuple, t)) for t in view])
            checks = mesh_checks(tri)
            self.assertTrue(math.isclose(checks["signed_volume_m3"], vol, rel_tol=1e-7))
            for k in ("open_edges", "nonmanifold_edges", "degenerate_triangles"):
                self.assertEqual(checks[k], 0, key)
