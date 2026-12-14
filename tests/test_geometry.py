import unittest

import _path  # noqa: F401
from windlib import path
from windlib.geometry import (load_site, check_site, extrude, mesh_checks, triangulate, signed_area,
                              self_intersections, point_in_polygon, polygon_gap, resolve_buildings)

SITE = load_site(path("config", "site_g0.json"))


class Primitives(unittest.TestCase):
    def test_closed_prism_outward(self):
        sq = [(0, 0), (10, 0), (10, 5), (0, 5)]
        for ring in (sq, list(reversed(sq))):          # either winding in, CCW out
            m = mesh_checks(extrude(ring, 3.0))
            self.assertEqual(m["open_edges"], 0)
            self.assertEqual(m["nonmanifold_edges"], 0)
            self.assertAlmostEqual(m["signed_volume_m3"], 150.0, places=9)

    def test_flipped_face_detected(self):
        tris = extrude([(0, 0), (1, 0), (1, 1), (0, 1)], 1.0)
        a, b, c = tris[0]
        tris[0] = (a, c, b)
        self.assertGreater(mesh_checks(tris)["open_edges"], 0)

    def test_missing_face_detected(self):
        tris = extrude([(0, 0), (1, 0), (1, 1), (0, 1)], 1.0)[:-1]
        self.assertGreater(mesh_checks(tris)["open_edges"], 0)

    def test_concave_triangulation(self):
        L = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)]
        tris = triangulate(L)
        self.assertEqual(len(tris), 4)
        area = sum(abs(signed_area([L[i] for i in t])) for t in tris)
        self.assertAlmostEqual(area, signed_area(L))

    def test_self_intersection_detected(self):
        bow = [(0, 0), (2, 2), (2, 0), (0, 2)]
        self.assertTrue(self_intersections(bow))
        self.assertFalse(self_intersections([(0, 0), (2, 0), (2, 2), (0, 2)]))

    def test_point_on_edge_is_solid(self):
        sq = [(0, 0), (2, 0), (2, 2), (0, 2)]
        self.assertTrue(point_in_polygon((2, 1), sq))
        self.assertTrue(point_in_polygon((1, 1), sq))
        self.assertFalse(point_in_polygon((2.01, 1), sq))

    def test_gap(self):
        a = [(0, 0), (1, 0), (1, 1), (0, 1)]
        b = [(3, 0), (4, 0), (4, 1), (3, 1)]
        self.assertAlmostEqual(polygon_gap(a, b), 2.0)


class SiteG0(unittest.TestCase):
    def test_g0_checks_pass(self):
        rep = check_site(SITE)
        self.assertTrue(rep["ok"], rep["errors"])
        self.assertEqual([b["id"] for b in rep["buildings"]], ["LIB", "T1", "T2", "T3", "S1"])
        # bounding box in metres, not millimetres
        bb = rep["bbox"]
        self.assertTrue(100 < bb[1] - bb[0] < 1000 and bb[5] == 78)

    def test_patches_in_fluid(self):
        rep = check_site(SITE)
        self.assertTrue(all(not p["overlaps_buildings"] for p in rep["patches"]))
        lf = [p for p in rep["patches"] if p["id"] == "L_front"][0]["centre"]
        oa = [p for p in rep["patches"] if p["id"] == "O_across"][0]["centre"]
        self.assertAlmostEqual(oa[1] - lf[1], 51.0)          # ~51 m across the road
        self.assertTrue(lf[1] < 62 < oa[1])                  # road centreline between them

    def test_mm_guard(self):
        bad = dict(SITE, buildings=[dict(b, xy=[[p[0] * 1000, p[1] * 1000] for p in b["xy"]])
                                    for b in SITE["buildings"]])
        self.assertFalse(check_site(bad)["ok"])

    def test_variants(self):
        low = {b["id"]: b["h"] for b in resolve_buildings(SITE, {"set_height": {"groups": ["towers"], "to_id_height": "LIB"}})}
        self.assertEqual(low, {"LIB": 27, "T1": 27.0, "T2": 27.0, "T3": 27.0, "S1": 16})
        rem = [b["id"] for b in resolve_buildings(SITE, {"remove_groups": ["towers"], "remove_ids": ["S1"]})]
        self.assertEqual(rem, ["LIB"])
        self.assertEqual(resolve_buildings(SITE, {"remove_all": True}), [])
        # the source data must not be mutated
        self.assertEqual(SITE["buildings"][1]["h"], 78)


if __name__ == "__main__":
    unittest.main()
