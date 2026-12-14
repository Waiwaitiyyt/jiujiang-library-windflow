"""Build the G1 site model from fetched map data (no network needed).

Inputs : input/fetched/cmab_site.json (scripts/extract_cmab.py), input/fetched/osm_map_850m.osm
         and input/fetched/google_z18.png/.json (scripts/fetch_map.py), config/g1_inputs.json
Outputs: config/site_g1.json        same schema as site_g0.json (+ provenance per building)
         geometry/g1_report.md      frame, beta, height sources, checks
         geometry/g1_preview.png    footprints over imagery in the local frame
Local frame: origin = OSM library footprint centroid; +x along 庐山南路 towards ESE,
+y towards NNE (school / sports field), +z up. beta = true azimuth of +x.
"""
import json
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from windlib import path                                                     # noqa: E402
from windlib.osm import parse_osm, merc_px                                   # noqa: E402
from windlib.geometry import (signed_area, clean_ring, self_intersections, point_in_polygon,  # noqa: E402
                              polygons_overlap, ensure_ccw)


def load(*p):
    with open(path(*p), encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------- frame
class Frame:
    """WGS84 <-> local tangent-plane frame (equirectangular ENU, error < 0.05 % over 1 km)."""

    def __init__(self, lat0, lon0, beta_deg):
        self.lat0, self.lon0, self.beta = lat0, lon0, beta_deg
        phi = math.radians(lat0)
        # metres per degree on WGS84 at lat0
        self.ky = 111132.954 - 559.822 * math.cos(2 * phi) + 1.175 * math.cos(4 * phi)
        self.kx = 111412.84 * math.cos(phi) - 93.5 * math.cos(3 * phi)
        b = math.radians(beta_deg)
        self.ex = (math.sin(b), math.cos(b))          # +x in (E, N)
        self.ey = (-math.cos(b), math.sin(b))         # +y = +x rotated 90 deg CCW

    def enu(self, lat, lon):
        return (lon - self.lon0) * self.kx, (lat - self.lat0) * self.ky

    def local(self, lat, lon):
        e, n = self.enu(lat, lon)
        return e * self.ex[0] + n * self.ex[1], e * self.ey[0] + n * self.ey[1]

    def enu_from_local(self, x, y):
        return x * self.ex[0] + y * self.ey[0], x * self.ex[1] + y * self.ey[1]


def centroid(poly):
    A = signed_area(poly)
    cx = cy = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        c = x1 * y2 - x2 * y1
        cx += (x1 + x2) * c
        cy += (y1 + y2) * c
    return cx / (6 * A), cy / (6 * A)


def fit_direction(pts):
    """Principal direction (unit vector) of a 2-D point cloud."""
    mx = sum(p[0] for p in pts) / len(pts)
    my = sum(p[1] for p in pts) / len(pts)
    sxx = sum((p[0] - mx) ** 2 for p in pts)
    syy = sum((p[1] - my) ** 2 for p in pts)
    sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
    th = 0.5 * math.atan2(2 * sxy, sxx - syy)
    return (math.cos(th), math.sin(th)), (mx, my)


def covered_fraction(poly, others, step=2.0):
    """Fraction of poly's area (2 m sample grid) that lies inside any of the other footprints."""
    xs = [p[0] for p in poly]
    ys = [p[1] for p in poly]
    near = [o for o in others if min(p[0] for p in o) < max(xs) and max(p[0] for p in o) > min(xs)
            and min(p[1] for p in o) < max(ys) and max(p[1] for p in o) > min(ys)]
    n = hit = 0
    y = min(ys) + step / 2
    while y < max(ys):
        x = min(xs) + step / 2
        while x < max(xs):
            if point_in_polygon((x, y), poly):
                n += 1
                hit += any(point_in_polygon((x, y), o) for o in near)
            x += step
        y += step
    return hit / n if n else 1.0


def douglas_peucker(pts, tol):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    L = math.hypot(x2 - x1, y2 - y1) or 1e-12
    dmax, idx = 0.0, 0
    for i in range(1, len(pts) - 1):
        d = abs((x2 - x1) * (y1 - pts[i][1]) - (x1 - pts[i][0]) * (y2 - y1)) / L
        if d > dmax:
            dmax, idx = d, i
    if dmax <= tol:
        return [pts[0], pts[-1]]
    return douglas_peucker(pts[:idx + 1], tol)[:-1] + douglas_peucker(pts[idx:], tol)


def simplify_ring(ring, tol):
    """Closed-ring simplification anchored at the two mutually farthest-ish vertices."""
    n = len(ring)
    if n <= 4:
        return ring
    far = max(range(n), key=lambda i: (ring[i][0] - ring[0][0]) ** 2 + (ring[i][1] - ring[0][1]) ** 2)
    a = douglas_peucker(ring[:far + 1], tol)
    b = douglas_peucker(ring[far:] + [ring[0]], tol)
    out = a[:-1] + b[:-1]
    return out if len(out) >= 3 else ring


# ---------------------------------------------------------------- main
def main():
    gi = load("config", "g1_inputs.json")
    cm = load("input", "fetched", "cmab_site.json")
    _, ways, _ = parse_osm(path("input", "fetched", "osm_map_850m.osm"))

    lib = [w for w in ways if w["id"] == gi["library_osm_way"]][0]
    lib_ll = lib["latlon"][:-1]
    tmp = Frame(lib_ll[0][0], lib_ll[0][1], 90.0)
    lib_enu = [tmp.enu(*p) for p in lib_ll]
    ce, cn = centroid(lib_enu)
    lat0 = lib_ll[0][0] + cn / tmp.ky
    lon0 = lib_ll[0][1] + ce / tmp.kx

    # road axis -> beta
    f0 = Frame(lat0, lon0, 90.0)
    road_pts = []
    for w in ways:
        if w["tags"].get("name") == gi["road_name"] and w["tags"].get("highway"):
            road_pts += [p for p in (f0.enu(*q) for q in w["latlon"]) if abs(p[0]) <= gi["road_fit_half_length_m"]]
    (dx, dy), _ = fit_direction(road_pts)
    if dx < 0:
        dx, dy = -dx, -dy                         # point +x towards the east side
    beta = math.degrees(math.atan2(dx, dy)) % 360.0
    F = Frame(lat0, lon0, beta)
    road_local = [F.local(*f0_inv(f0, p)) for p in road_pts]
    road_y = statistics.median(p[1] for p in road_local)
    road_resid = max(abs(p[1] - road_y) for p in road_local)

    lib_poly = ensure_ccw([F.local(*p) for p in lib_ll])

    # OSM storeys
    osm_levels = []
    for w in ways:
        t = w["tags"]
        if "building" in t and t.get("building:levels", "").isdigit() and w["closed"]:
            osm_levels.append((ensure_ccw([F.local(*p) for p in w["latlon"][:-1]]), int(t["building:levels"])))

    ov = gi["height_overrides"]
    towers = set(ov["towers_cmab_merged_ids"])
    cands = []
    for b in cm["buildings"]:
        mid = int(b["merged_id"])
        for ring in b["rings_latlon"]:
            poly = [F.local(la, lo) for la, lo in ring]
            poly = clean_ring(poly)
            if signed_area(poly) > 0:          # shapefile outer rings are clockwise; CCW = hole
                continue
            poly = ensure_ccw(simplify_ring(ensure_ccw(poly), gi["simplify_tolerance_m"]))
            A = abs(signed_area(poly))
            if A < gi["min_footprint_m2"]:
                continue
            cands.append({"cmab_id": mid, "poly": poly, "area": A, "c": centroid(poly), "cmab_h": b["Height"],
                          "function": b["Function"], "age": b["Age"]})

    # OSM footprints that CMAB missed (centroid not inside any CMAB footprint and no large overlap)
    for w in ways:
        t = w["tags"]
        if "building" not in t or not w["closed"] or w["id"] == gi["library_osm_way"]:
            continue
        poly = ensure_ccw(simplify_ring(ensure_ccw(clean_ring([F.local(*p) for p in w["latlon"]])), gi["simplify_tolerance_m"]))
        A = abs(signed_area(poly))
        c0 = centroid(poly)
        if A < gi["min_footprint_m2"] or covered_fraction(poly, [c["poly"] for c in cands if c["cmab_id"] > 0]) > 0.5:
            continue
        cands.append({"cmab_id": -int(w["id"]), "poly": poly, "area": A, "c": c0, "cmab_h": None,
                      "function": "OSM building=%s" % t["building"], "age": None})

    # heights
    have = [(c["c"], c["cmab_h"]) for c in cands if c["cmab_h"]]
    for c in cands:
        src = "CMAB"
        h = c["cmab_h"]
        lv = [n for poly, n in osm_levels if point_in_polygon(c["c"], poly)]
        if c["cmab_id"] in towers:
            h, src = ov["towers_h_m"], "override: towers (shadow + 26-storey hint)"
        elif lv:
            h, src = lv[0] * gi["default_storey_m"], "OSM building:levels=%d" % lv[0]
        elif not h:
            near = [hh for (p, hh) in have if math.hypot(p[0] - c["c"][0], p[1] - c["c"][1]) < 80]
            h, src = (statistics.median(near), "fill: median of %d neighbours" % len(near)) if near else (18.0, "fill: default 6 storeys")
        c["h"], c["h_src"] = round(float(h), 1), src

    # explicit set: near ring + tall buildings further out; drop CMAB pieces replaced by the OSM library
    R, R2, Hmin = gi["explicit_radius_m"], gi["tall_building_radius_m"], gi["tall_building_min_h_m"]
    keep = []
    for c in cands:
        d = math.hypot(*c["c"])
        if point_in_polygon(c["c"], lib_poly) or (polygons_overlap(c["poly"], lib_poly) and c["area"] < 1500):
            continue
        if d <= R or (d <= R2 and c["h"] >= Hmin):
            keep.append(c)
    keep.sort(key=lambda c: (round(c["c"][1], -1), c["c"][0]))
    buildings = [{"id": "LIB", "group": "library", "h": ov["library_h_m"], "xy": [[round(x, 2), round(y, 2)] for x, y in lib_poly],
                  "h_src": "override: library (%s)" % ov["library_evidence"], "source": "OSM way %s" % gi["library_osm_way"]}]
    for i, c in enumerate(keep):
        if c["cmab_id"] in towers:
            grp = "towers"
        elif road_y + 8 < c["c"][1] < road_y + 160 and abs(c["c"][0]) < 160:
            grp = "opposite"
        else:
            grp = "context"
        buildings.append({"id": "B%04d" % i if grp != "towers" else "T%d" % c["cmab_id"], "group": grp, "h": c["h"],
                          "xy": [[round(x, 2), round(y, 2)] for x, y in c["poly"]], "h_src": c["h_src"],
                          "source": ("CMAB merged_id %d (%s, age %s)" % (c["cmab_id"], c["function"], c["age"])
                                     if c["cmab_id"] > 0 else "OSM way %d (%s)" % (-c["cmab_id"], c["function"]))})

    # checks
    bad_si = [b["id"] for b in buildings if self_intersections([tuple(p) for p in b["xy"]])]
    site = {"model": "G1_cmab_osm", "units": "m",
            "axis_x_azimuth_deg_true": round(beta, 2),
            "origin_wgs84": [round(lat0, 7), round(lon0, 7)],
            "road_centreline_y_m": round(road_y, 2),
            "buildings": buildings,
            "patches_xy_minmax": {k: v for k, v in gi["patches_rel"].items() if not k.startswith("_")},
            "heights_agl_m": [1.5, 5, 10, 15],
            "provenance": {"footprints": cm["meta"]["citation"] + "; library footprint OSM (ODbL)",
                           "frame": "origin = OSM library centroid; x along 庐山南路 (PCA of OSM centreline points within +/-%d m)" % gi["road_fit_half_length_m"]}}
    with open(path("config", "site_g1.json"), "w", encoding="utf-8") as f:
        json.dump(site, f, ensure_ascii=False, indent=1)

    hs = [b["h"] for b in buildings]
    src_count = {}
    for b in buildings:
        k = b["h_src"].split(":")[0] if not b["h_src"].startswith("OSM") else "OSM levels"
        src_count[k] = src_count.get(k, 0) + 1
    rep = ["# G1 site model (generated by scripts/build_g1.py)", "",
           "- Origin (OSM library centroid, WGS84): %.7f, %.7f" % (lat0, lon0),
           "- beta (true azimuth of +x, along 庐山南路): **%.2f deg**; road-point scatter about the fitted axis %.1f m (dual carriageway)" % (beta, road_resid),
           "- Road centreline y = %.1f m" % road_y,
           "- Explicit buildings: %d (radius %g m, plus H >= %g m within %g m); height range %.1f-%.1f m" % (len(buildings), R, Hmin, R2, min(hs), max(hs)),
           "- Height sources: %s" % src_count,
           "- Self-intersecting footprints after simplification: %s" % (bad_si or "none"),
           "- Screenshot coordinate (29.712561, 115.989531) in this frame: (%.1f, %.1f) m - it was the cursor, not the library" % F.local(29.712561, 115.989531),
           ""]
    with open(path("geometry", "g1_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(rep))
    print("\n".join(rep))
    preview(site, F)


def f0_inv(f0, p):
    """ENU (frame with beta=90) back to lat/lon."""
    return f0.lat0 + p[1] / f0.ky, f0.lon0 + p[0] / f0.kx


def preview(site, F, src="google", z=18, half=330):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Polygon as MPoly, Rectangle
    from matplotlib.transforms import Affine2D
    geo = load("input", "fetched", "%s_z%d.json" % (src, z))
    img = plt.imread(path("input", "fetched", "%s_z%d.png" % (src, z)))
    # pixel -> local affine (Mercator is conformal; scale constant over the area)
    ox, oy = geo["tile_x0"] * 256, geo["tile_y0"] * 256
    p0 = merc_px(F.lat0, F.lon0, z)
    mpp = 156543.03392 * math.cos(math.radians(F.lat0)) / 2 ** z
    # pixel (u,v) -> ENU: e = (u+ox-p0x)*mpp, n = -(v+oy-p0y)*mpp ; ENU -> local by rotation
    ex, ey = F.ex, F.ey
    a11, a12 = ex[0] * mpp, -ex[1] * mpp
    a21, a22 = ey[0] * mpp, -ey[1] * mpp
    t1 = (ox - p0[0]) * a11 + (oy - p0[1]) * a12
    t2 = (ox - p0[0]) * a21 + (oy - p0[1]) * a22
    tr = Affine2D.from_values(a11, a21, a12, a22, t1, t2)
    fig, ax = plt.subplots(figsize=(14, 14), dpi=100)
    ax.imshow(img, transform=tr + ax.transData, interpolation="bilinear")
    cmap = plt.get_cmap("plasma")
    for bld in site["buildings"]:
        col = {"library": "cyan", "towers": "red", "opposite": "lime"}.get(bld["group"], cmap(min(bld["h"], 80) / 80))
        ax.add_patch(MPoly(bld["xy"], closed=True, fill=False, ec=col, lw=1.4 if bld["group"] != "context" else 0.8))
        if bld["group"] != "context" or bld["h"] >= 40:
            cx = sum(p[0] for p in bld["xy"]) / len(bld["xy"])
            cy = sum(p[1] for p in bld["xy"]) / len(bld["xy"])
            ax.text(cx, cy, "%s\n%.0f m" % (bld["id"], bld["h"]), color=col, fontsize=7, ha="center", va="center", weight="bold")
    ax.axhline(site["road_centreline_y_m"], color="w", ls="--", lw=0.8)
    for pid, r in site["patches_xy_minmax"].items():
        if r[1] > r[0] and r[3] > r[2]:
            ax.add_patch(Rectangle((r[0], r[2]), r[1] - r[0], r[3] - r[2], fill=False, ec="yellow", lw=2))
            ax.text(r[1] + 2, r[3], pid, color="yellow", fontsize=9, weight="bold")
    ax.set_xlim(-half, half)
    ax.set_ylim(-half, half)
    ax.set_aspect("equal")
    ax.grid(alpha=0.3)
    ax.set_xlabel("x local (m) - along 庐山南路, +x = azimuth %.1f deg" % F.beta)
    ax.set_ylabel("y local (m)")
    ax.set_title("G1: CMAB/OSM footprints over Google imagery (cyan library, red towers 78 m, lime opposite group)")
    fig.tight_layout()
    fig.savefig(path("geometry", "g1_preview.png"), metadata={"Software": None})
    plt.close(fig)


if __name__ == "__main__":
    main()
