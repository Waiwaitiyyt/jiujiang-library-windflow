"""Computational domain sizing, blockage and cell-count estimates (task book 5)."""
from .transforms import to_wind_frame, from_wind_frame


def envelope_in_wind_frame(buildings, flow_vec):
    s, n = [], []
    for b in buildings:
        for (x, y) in b["xy"]:
            si, ni = to_wind_frame(x, y, flow_vec)
            s.append(si)
            n.append(ni)
    return min(s), max(s), min(n), max(n)


def domain_box(buildings, flow_vec, H, upstream=5, downstream=15, lateral=5, top=5, h_roof=None):
    """Wind-aligned box: upstream*H before the first building, downstream*H behind
    the last one, lateral*H each side, top*H above the highest roof."""
    smin, smax, nmin, nmax = envelope_in_wind_frame(buildings, flow_vec)
    h_roof = max(float(b["h"]) for b in buildings) if h_roof is None else h_roof
    box = {"s": [smin - upstream * H, smax + downstream * H],
           "n": [nmin - lateral * H, nmax + lateral * H],
           "z": [0.0, h_roof + top * H]}
    box["L"] = box["s"][1] - box["s"][0]
    box["W"] = box["n"][1] - box["n"][0]
    box["Ht"] = box["z"][1]
    box["volume_m3"] = box["L"] * box["W"] * box["Ht"]
    box["corners_local_xy"] = [from_wind_frame(s, n, flow_vec) for s, n in
                               ((box["s"][0], box["n"][0]), (box["s"][1], box["n"][0]),
                                (box["s"][1], box["n"][1]), (box["s"][0], box["n"][1]))]
    return box


def frontal_area(buildings, flow_vec, dn=0.25):
    """Union of the windward projections (all buildings stand on z = 0, so the
    union area is the integral over n of the tallest building covering n)."""
    spans = []
    for b in buildings:
        ns = [to_wind_frame(x, y, flow_vec)[1] for (x, y) in b["xy"]]
        spans.append((min(ns), max(ns), float(b["h"])))
    if not spans:
        return 0.0
    lo, hi = min(s[0] for s in spans), max(s[1] for s in spans)
    area, n = 0.0, lo + dn / 2
    while n < hi:
        hmax = max((h for a, c, h in spans if a <= n <= c), default=0.0)
        area += hmax * dn
        n += dn
    return area


def blockage(buildings, flow_vec, box):
    return frontal_area(buildings, flow_vec) / (box["W"] * box["Ht"])


def box_volume(b):
    return (b[1] - b[0]) * (b[3] - b[2]) * (b[5] - b[4])


def box_inside(inner, outer):
    return all(outer[2 * i] <= inner[2 * i] and inner[2 * i + 1] <= outer[2 * i + 1] for i in range(3))


def cell_estimate(zones, domain_volume, spacing_scale=1.0):
    """zones: list ordered fine -> coarse, each {"id", "box" [x0,x1,y0,y1,z0,z1] or
    None for the remaining far field, "dx_range" [fine, coarse]}. Boxes must be
    nested. Returns per-zone exclusive volume and [N_low, N_high] using
    N = V / dx**3 at the coarse / fine end of each spacing range."""
    out, inner_vol = [], 0.0
    prev_box = None
    for z in zones:
        if z["box"] is None:
            V = domain_volume - inner_vol
        else:
            if prev_box is not None and not box_inside(prev_box, z["box"]):
                raise ValueError("refinement box %s does not contain the previous one" % z["id"])
            V = box_volume(z["box"]) - inner_vol
            prev_box = z["box"]
        if V < 0:
            raise ValueError("negative exclusive volume in zone %s" % z["id"])
        fine, coarse = (d * spacing_scale for d in z["dx_range"])
        out.append({"id": z["id"], "exclusive_volume_m3": V, "dx_m": [fine, coarse],
                    "N_low": V / coarse ** 3, "N_high": V / fine ** 3})
        inner_vol += V
    return out
