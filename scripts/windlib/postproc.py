"""Probe grids, common fluid mask, patch means and the cross-road decomposition
(task book 7.1). Missing data is None and is written as 'NA', never 0."""
import csv
import re
from math import sqrt, floor

from .geometry import point_in_polygon

NA = None
RESULT_COLUMNS = ["case_id", "geometry_version", "direction_type", "angle_deg", "U10", "z0",
                  "mesh_id", "patch_id", "z_agl_m", "Uh_mean", "Uh_p90_space", "K", "w_mean",
                  "valid_fraction", "mass_error", "status"]


# ---------------------------------------------------------------- probe layout
def patch_points(rect, spacing):
    """Cell-centred regular grid inside [xmin,xmax,ymin,ymax]; every point
    represents the same area spacing**2, so plain means are area-weighted."""
    xmin, xmax, ymin, ymax = rect
    nx = int(round((xmax - xmin) / spacing))
    ny = int(round((ymax - ymin) / spacing))
    if nx < 1 or ny < 1:
        raise ValueError("patch smaller than one sample spacing: %r" % (rect,))
    dx, dy = (xmax - xmin) / nx, (ymax - ymin) / ny
    return [(xmin + (i + 0.5) * dx, ymin + (j + 0.5) * dy) for j in range(ny) for i in range(nx)]


def inside_solid(x, y, z, buildings):
    return any(b.get("z0", 0) <= z < float(b["h"]) and
               point_in_polygon((x, y), b["upper"] if z >= b.get("shoulder", float("inf")) else b["xy"])
               for b in buildings)


def common_valid(points_xyz, building_sets):
    """A point is valid only if it is in the fluid for EVERY compared case."""
    return [not any(inside_solid(x, y, z, bs) for bs in building_sets) for (x, y, z) in points_xyz]


def section_points(x, y0, y1, dy, z):
    n = int(round((y1 - y0) / dy))
    return [(x, y0 + i * dy, z) for i in range(n + 1)]


# ---------------------------------------------------------------- statistics
def horizontal_speed(u):
    return sqrt(u[0] ** 2 + u[1] ** 2)


def percentile(vals, q):
    """Linear interpolation (numpy default) percentile, q in [0, 100]."""
    if not vals:
        return NA
    s = sorted(vals)
    pos = (len(s) - 1) * q / 100.0
    lo = int(floor(pos))
    hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def patch_stats(velocities, valid):
    """velocities: list of (Ux,Uy,Uz) or None; valid: common-mask booleans.
    Returns dict with Uh_mean, Uh_p90_space, w_mean, valid_fraction."""
    n = len(velocities)
    uh, w = [], []
    for u, ok in zip(velocities, valid):
        if ok and u is not None:
            uh.append(horizontal_speed(u))
            w.append(u[2])
    if n == 0 or not uh:
        return {"Uh_mean": NA, "Uh_p90_space": NA, "w_mean": NA, "valid_fraction": 0.0 if n else NA}
    return {"Uh_mean": sum(uh) / len(uh), "Uh_p90_space": percentile(uh, 90),
            "w_mean": sum(w) / len(w), "valid_fraction": len(uh) / n}


def K(mean_uh, U10):
    if mean_uh is NA or U10 in (None, 0):
        return NA
    return mean_uh / U10


def _sub(a, b):
    return NA if a is NA or b is NA else a - b


def decompose(K_base, K_ref, lib="L_front", opp="O_across", field_edge="F_edge"):
    """DeltaK(BASE) = DeltaK(REF) + A_library + S_opposite.
    K_base / K_ref: dict patch_id -> K (or None)."""
    dk_base = _sub(K_base.get(lib), K_base.get(opp))
    dk_ref = _sub(K_ref.get(lib), K_ref.get(opp))
    A = _sub(K_base.get(lib), K_ref.get(lib))
    S = _sub(K_ref.get(opp), K_base.get(opp))
    resid = NA if NA in (dk_base, dk_ref, A, S) else dk_base - (dk_ref + A + S)
    return {"DeltaK_BASE": dk_base, "DeltaK_REF": dk_ref, "A_library": A, "S_opposite": S,
            "DeltaK_F_BASE": _sub(K_base.get(lib), K_base.get(field_edge)), "identity_residual": resid}


def interaction(dk_base, dk_remove, dk_open_opp, dk_combined):
    """I = DeltaK(BASE) - DeltaK(REMOVE) - DeltaK(OPEN_OPP) + DeltaK(COMBINED)."""
    if NA in (dk_base, dk_remove, dk_open_opp, dk_combined):
        return NA
    return dk_base - dk_remove - dk_open_opp + dk_combined


def fmt(v, nd=6):
    if v is NA:
        return "NA"
    if isinstance(v, float):
        return ("%." + str(nd) + "g") % v
    return str(v)


# ---------------------------------------------------------------- solver export ingestion
_ALIASES = {
    "x": [r"^x$", r"^x\s*\(m\)$", r"^points?:0$", r"^position\[x\]"],
    "y": [r"^y$", r"^y\s*\(m\)$", r"^points?:1$", r"^position\[y\]"],
    "z": [r"^z$", r"^z\s*\(m\)$", r"^points?:2$", r"^position\[z\]"],
    "Ux": [r"^ux$", r"^u$", r"velocity\[i\]", r"^velocity:0$", r"^u_x$"],
    "Uy": [r"^uy$", r"^v$", r"velocity\[j\]", r"^velocity:1$", r"^u_y$"],
    "Uz": [r"^uz$", r"^w$", r"velocity\[k\]", r"^velocity:2$", r"^u_z$"],
}


def _map_columns(header):
    out = {}
    for key, pats in _ALIASES.items():
        for i, h in enumerate(header):
            if any(re.search(p, h.strip().lower()) for p in pats):
                out[key] = i
                break
    missing = [k for k in _ALIASES if k not in out]
    if missing:
        raise ValueError("velocity table lacks columns %s; header=%s" % (missing, header))
    return out


def read_velocity_table(path):
    """CSV exported from the solver at the probe points, any column order.
    Velocity must be in the LOCAL frame (m/s) - rotate before calling if not."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    cols = _map_columns(rows[0])
    table = {}
    for r in rows[1:]:
        if not r:
            continue
        key = tuple(round(float(r[cols[c]]), 3) for c in ("x", "y", "z"))
        table[key] = tuple(float(r[cols[c]]) for c in ("Ux", "Uy", "Uz"))
    return table


def match(points_xyz, table):
    """Velocities for each probe (None if the solver did not return the point)."""
    return [table.get((round(x, 3), round(y, 3), round(z, 3))) for (x, y, z) in points_xyz]
