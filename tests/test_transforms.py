import unittest
from math import sqrt

import _path  # noqa: F401
from windlib.transforms import (wind_to_local, relative_to_local, relative_case_tag, wrap_deg,
                                px_to_local, local_to_px, to_wind_frame, from_wind_frame)


def close(a, b, tol=1e-4):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


class WindDirection(unittest.TestCase):
    def test_beta90_cardinal(self):
        self.assertTrue(close(wind_to_local(0, 90), (0, -1, 0)))        # north wind
        self.assertTrue(close(wind_to_local(90, 90), (-1, 0, 0)))       # east wind
        self.assertTrue(close(wind_to_local(45, 90), (-0.7071, -0.7071, 0)))  # north-east wind

    def test_theta_equals_beta(self):
        for beta in (-170, -45, 0, 13.7, 90, 179, 270, 359.9):
            self.assertTrue(close(wind_to_local(beta, beta), (-1, 0, 0), 1e-12))

    def test_unit_length(self):
        for theta in range(0, 360, 7):
            for beta in (0, 33, 90, 211):
                v = wind_to_local(theta, beta)
                self.assertAlmostEqual(sqrt(sum(c * c for c in v)), 1.0, places=12)

    def test_wrap_across_zero(self):
        # theta 350 and -10 are the same wind; beta 5 vs 365 too
        self.assertTrue(close(wind_to_local(350, 5), wind_to_local(-10, 365), 1e-12))
        self.assertEqual(wrap_deg(-180), 180.0)
        self.assertEqual(wrap_deg(540), 180.0)
        self.assertAlmostEqual(wrap_deg(359), -1.0)

    def test_relative_meaning(self):
        # delta = 0: blows from the right of the screenshot to the left along the street
        self.assertTrue(close(relative_to_local(0), (-1, 0, 0)))
        # delta = -45: from local upper-right (+x,+y) towards lower-left
        self.assertTrue(close(relative_to_local(-45), (-0.7071, -0.7071, 0)))
        self.assertTrue(close(relative_to_local(180), (1, 0, 0)))

    def test_case_tags(self):
        self.assertEqual(relative_case_tag(-45), "REL_m045")
        self.assertEqual(relative_case_tag(0), "REL_p000")
        self.assertEqual(relative_case_tag(180), "REL_p180")
        self.assertEqual(relative_case_tag(-180), "REL_p180")
        self.assertEqual(relative_case_tag(315), "REL_m045")
        with self.assertRaises(ValueError):
            relative_case_tag(12.5)


class Frames(unittest.TestCase):
    def test_pixel_roundtrip_and_scale(self):
        for x, y in ((0, 0), (108, 31), (-40, 32), (171, -49), (-82.5, 179)):
            u, v = local_to_px(x, y)
            self.assertTrue(close(px_to_local(u, v), (x, y), 1e-9))
        self.assertTrue(close(px_to_local(911, 627), (0, 0)))
        # 208 px anywhere = 100 m
        a, b = px_to_local(0, 0), px_to_local(208, 0)
        self.assertAlmostEqual(sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2), 100.0, places=6)

    def test_pixel_frame_is_right_handed(self):
        # +y (towards the field) must be 90 deg counter-clockwise from +x on the ground,
        # i.e. on screen (v down) the cross product flips sign
        ox, oy = local_to_px(0, 0)
        xu, xv = local_to_px(1, 0)
        yu, yv = local_to_px(0, 1)
        screen_cross = (xu - ox) * (yv - oy) - (xv - oy) * (yu - ox)
        self.assertLess(screen_cross, 0)

    def test_wind_frame_roundtrip(self):
        d = relative_to_local(-30)
        for p in ((10, 5), (-37, 23), (0, 0)):
            s, n = to_wind_frame(p[0], p[1], d)
            self.assertTrue(close(from_wind_frame(s, n, d), p, 1e-12))
        s, n = to_wind_frame(-1, 0, relative_to_local(0))
        self.assertAlmostEqual(s, 1.0)   # downstream of origin for delta = 0
        self.assertAlmostEqual(n, 0.0)


if __name__ == "__main__":
    unittest.main()
