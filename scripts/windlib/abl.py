"""Neutral equilibrium ABL inlet profile (task book 4.3, Richards & Hoxey form).

Natural logarithm, z = height above ground, zero displacement height d = 0.
These numbers are for implementation / dimension checks only; they are NOT a
measured profile.
"""
from math import log, sqrt


def u_star(Uref, zref=10.0, z0=0.30, kappa=0.41):
    return kappa * Uref / log((zref + z0) / z0)


def profile(z, Uref, zref=10.0, z0=0.30, kappa=0.41, Cmu=0.09):
    """Return (U, k, eps) at height z (m)."""
    if z < 0:
        raise ValueError("z must be >= 0 (height above ground)")
    us = u_star(Uref, zref, z0, kappa)
    U = us / kappa * log((z + z0) / z0)
    k = us ** 2 / sqrt(Cmu)
    eps = us ** 3 / (kappa * (z + z0))
    return U, k, eps


def z_levels(z_top, first=0.25, growth=1.12, max_dz=10.0):
    """Monotone sample heights for an inlet table, dense near the ground."""
    zs, z, dz = [0.0], 0.0, first
    while z < z_top:
        z = min(z + dz, z_top)
        zs.append(round(z, 6))
        dz = min(dz * growth, max_dz)
    return zs


def inlet_table(z_top, flow_vec, Uref, **abl):
    """Rows of (z, Ux, Uy, Uz, U, k, eps) in the LOCAL frame."""
    rows = []
    for z in z_levels(z_top):
        U, k, eps = profile(z, Uref, **abl)
        rows.append((z, U * flow_vec[0], U * flow_vec[1], U * flow_vec[2], U, k, eps))
    return rows


def drift_check(samples, Uref, U_tol=0.05, k_tol=0.10, **abl):
    """P0 acceptance: samples = [(z, U_sim, k_sim)] taken in the core region of the
    empty domain. Returns per-height relative errors and an overall pass flag."""
    rows, ok = [], True
    for z, U, k in samples:
        Ut, kt, _ = profile(z, Uref, **abl)
        eU = (U - Ut) / Ut if Ut else None
        ek = None if k is None else (k - kt) / kt
        good = eU is not None and abs(eU) <= U_tol and (ek is None or abs(ek) <= k_tol)
        ok = ok and good
        rows.append({"z_m": z, "U_target": Ut, "U_sim": U, "U_rel_err": eU,
                     "k_target": kt, "k_sim": k, "k_rel_err": ek, "pass": good})
    return {"rows": rows, "pass": ok and bool(rows)}


def ks_from_z0(z0, Cs, E=9.793):
    """Equivalent sand-grain roughness for sand-grain-type rough wall functions
    (Blocken et al. 2007): ks = E * z0 / Cs. E and Cs are BACKEND constants that
    must be confirmed in the STAR-CCM+ 18.02 documentation before use."""
    return E * z0 / Cs
