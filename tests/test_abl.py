import unittest
from math import log

import _path  # noqa: F401
from windlib.abl import u_star, profile, inlet_table, z_levels, ks_from_z0
from windlib.transforms import relative_to_local


class ABL(unittest.TestCase):
    def test_reference_numbers(self):
        # task book 4.3: u* ~ 0.4638, k ~ 0.7170, eps(10) ~ 0.02362, U(1.5) ~ 2.027, U(80) ~ 6.323
        self.assertAlmostEqual(u_star(4.0), 0.4638, places=4)
        U, k, eps = profile(10.0, 4.0)
        self.assertAlmostEqual(U, 4.0, places=12)            # back-substitution at zref
        self.assertAlmostEqual(k, 0.7170, places=4)
        self.assertAlmostEqual(eps, 0.02362, places=5)
        self.assertAlmostEqual(profile(1.5, 4.0)[0], 2.027, places=3)
        self.assertAlmostEqual(profile(80.0, 4.0)[0], 6.323, places=3)

    def test_ground_and_scaling(self):
        self.assertEqual(profile(0.0, 4.0)[0], 0.0)
        for z in (1.5, 10, 300):
            self.assertAlmostEqual(profile(z, 6.0)[0] / profile(z, 2.0)[0], 3.0)
        with self.assertRaises(ValueError):
            profile(-1.0, 4.0)

    def test_equilibrium_identity(self):
        # eps = u*^3/(kappa (z+z0)) and nu_t = Cmu k^2/eps = kappa u* (z+z0)
        us = u_star(4.0)
        for z in (0.5, 10, 200):
            U, k, eps = profile(z, 4.0)
            self.assertAlmostEqual(0.09 * k * k / eps, 0.41 * us * (z + 0.30), places=12)

    def test_inlet_vector(self):
        d = relative_to_local(-30)
        rows = inlet_table(560.0, d, 4.0)
        self.assertEqual(rows[0][0], 0.0)
        self.assertEqual(rows[-1][0], 560.0)
        zs = [r[0] for r in rows]
        self.assertTrue(all(b > a for a, b in zip(zs, zs[1:])))
        for z, ux, uy, uz, U, k, eps in rows:
            self.assertAlmostEqual((ux * ux + uy * uy) ** 0.5, U, places=12)
            self.assertEqual(uz, 0.0)

    def test_ks_conversion(self):
        self.assertAlmostEqual(ks_from_z0(0.30, 0.5), 5.8758, places=4)
        self.assertAlmostEqual(ks_from_z0(0.01, 1.0), 0.09793, places=6)


if __name__ == "__main__":
    unittest.main()
