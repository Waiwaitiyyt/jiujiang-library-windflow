"""Footprint polygons, extrusion to closed STL solids, and geometry checks
(task book 3.2). All lengths in metres; footprints are extruded from z = 0."""
import json
from math import hypot, sqrt

EPS = 1e-9


# ---------------------------------------------------------------- loading
def load_site(path):
    with open(path, encoding="utf-8") as f:
        site = json.load(f)
    if site.get("units") != "m":
        raise ValueError("site units must be 'm', got %r" % site.get("units"))
    return site


def clean_ring(xy):
    """Return the ring as a list of (x, y) tuples without a repeated closing point."""
    pts = [(float(p[0]), float(p[1])) for p in xy]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    return pts


# ---------------------------------------------------------------- 2-D primitives
def signed_area(poly):
    s = 0.0
    for i in range(len(poly)):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % len(poly)]
        s += x1 * y2 - x2 * y1
    return 0.5 * s


def ensure_ccw(poly):
    return list(poly) if signed_area(poly) > 0 else list(reversed(poly))


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _on_segment(p, a, b):
    return (min(a[0], b[0]) - EPS <= p[0] <= max(a[0], b[0]) + EPS and
            min(a[1], b[1]) - EPS <= p[1] <= max(a[1], b[1]) + EPS)


def segments_intersect(p1, p2, q1, q2):
    """True if closed segments p1p2 and q1q2 share at least one point."""
    d1, d2 = _cross(q1, q2, p1), _cross(q1, q2, p2)
    d3, d4 = _cross(p1, p2, q1), _cross(p1, p2, q2)
    if ((d1 > EPS and d2 < -EPS) or (d1 < -EPS and d2 > EPS)) and \
       ((d3 > EPS and d4 < -EPS) or (d3 < -EPS and d4 > EPS)):
        return True
    return ((abs(d1) <= EPS and _on_segment(p1, q1, q2)) or
            (abs(d2) <= EPS and _on_segment(p2, q1, q2)) or
            (abs(d3) <= EPS and _on_segment(q1, p1, p2)) or
            (abs(d4) <= EPS and _on_segment(q2, p1, p2)))


def point_segment_distance(p, a, b):
    ax, ay = b[0] - a[0], b[1] - a[1]
    L2 = ax * ax + ay * ay
    t = 0.0 if L2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * ax + (p[1] - a[1]) * ay) / L2))
    return hypot(p[0] - a[0] - t * ax, p[1] - a[1] - t * ay)


def segment_distance(p1, p2, q1, q2):
    if segments_intersect(p1, p2, q1, q2):
        return 0.0
    return min(point_segment_distance(p1, q1, q2), point_segment_distance(p2, q1, q2),
               point_segment_distance(q1, p1, p2), point_segment_distance(q2, p1, p2))


def point_in_polygon(p, poly):
    """Strict-ish interior test (ray casting). Points on an edge count as inside,
    so that probes touching a wall are rejected rather than silently kept."""
    n = len(poly)
    for i in range(n):
        if point_segment_distance(p, poly[i], poly[(i + 1) % n]) <= 1e-7:
            return True
    inside = False
    x, y = p
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            xin = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xin:
                inside = not inside
    return inside


def edges(poly):
    return [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]


def self_intersections(poly):
    """Pairs of non-adjacent edge indices that touch or cross."""
    n, bad = len(poly), []
    E = edges(poly)
    for i in range(n):
        for j in range(i + 1, n):
            if j == i + 1 or (i == 0 and j == n - 1):
                continue
            if segments_intersect(E[i][0], E[i][1], E[j][0], E[j][1]):
                bad.append((i, j))
    return bad


def duplicate_vertices(poly, tol=1e-6):
    n = len(poly)
    return [(i, j) for i in range(n) for j in range(i + 1, n)
            if hypot(poly[i][0] - poly[j][0], poly[i][1] - poly[j][1]) <= tol]


def polygons_overlap(a, b):
    for p1, p2 in edges(a):
        for q1, q2 in edges(b):
            if segments_intersect(p1, p2, q1, q2):
                return True
    return point_in_polygon(a[0], b) or point_in_polygon(b[0], a)


def polygon_gap(a, b):
    """Minimum clear horizontal distance between two footprints (0 if touching)."""
    if polygons_overlap(a, b):
        return 0.0
    return min(segment_distance(p1, p2, q1, q2) for p1, p2 in edges(a) for q1, q2 in edges(b))


def rect_polygon(r):
    """[xmin, xmax, ymin, ymax] -> CCW polygon."""
    xmin, xmax, ymin, ymax = r
    return [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax)]


# ---------------------------------------------------------------- triangulation and extrusion
def _point_in_triangle(p, a, b, c):
    return _cross(a, b, p) >= -EPS and _cross(b, c, p) >= -EPS and _cross(c, a, p) >= -EPS


def triangulate(poly):
    """Ear clipping for a simple CCW polygon -> list of index triples (CCW)."""
    idx = list(range(len(poly)))
    tris = []
    while len(idx) > 3:
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if _cross(a, b, c) <= EPS:
                continue
            if any(_point_in_triangle(poly[j], a, b, c) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            raise ValueError("ear clipping failed: polygon not simple or not CCW")
    tris.append(tuple(idx))
    return tris


def extrude(poly, h, z0=0.0):
    """Closed prism with outward normals. Returns list of triangles ((x,y,z) x3)."""
    poly = ensure_ccw(poly)
    top, bot = z0 + h, z0
    tris = []
    for i0, i1, i2 in triangulate(poly):
        a, b, c = poly[i0], poly[i1], poly[i2]
        tris.append(((a[0], a[1], top), (b[0], b[1], top), (c[0], c[1], top)))   # +z
        tris.append(((a[0], a[1], bot), (c[0], c[1], bot), (b[0], b[1], bot)))   # -z
    for (p, q) in edges(poly):
        A, B = (p[0], p[1], bot), (q[0], q[1], bot)
        C, D = (q[0], q[1], top), (p[0], p[1], top)
        tris.append((A, B, C))
        tris.append((A, C, D))
    return tris


def building_solid(b):
    """h is the top elevation above grade. A deck has z0 > 0.

    For the library, split the terrace with two links from the west
    facade (vertices 0,1) to the upper roof's west edge (-1,0).
    Both rings are CCW. Remove the shared caps so no internal faces remain.
    """
    base = clean_ring(b["xy"])
    h, z = b["h"], b.get("z0", 0)
    if not 0 <= z < h:
        raise ValueError("invalid elevations for " + b["id"])
    if "upper" not in b:
        return extrude(base, h-z, z), abs(signed_area(base)) * (h-z)
    upper = clean_ring(b["upper"])
    ledge = b["shoulder"]
    if not z < ledge < h or not all(point_in_polygon(p, base) for p in upper):
        raise ValueError("invalid stepped building " + b["id"])
    west = base[:2] + [upper[0], upper[-1]]
    rest = base[1:] + [base[0]] + upper[::-1]
    tris = [t for t in extrude(base, ledge-z, z) + extrude(upper, h-ledge, ledge)
            if not all(p[2] == ledge for p in t)]
    for ring in (west, rest):
        if signed_area(ring) <= 0 or self_intersections(ring):
            raise ValueError("invalid terrace split " + b["id"])
        for tri in triangulate(ring):
            tris.append(tuple((*ring[i], ledge) for i in tri))
    return tris, signed_area(base)*(ledge-z) + signed_area(upper)*(h-ledge)


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross3(u, v):
    return (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])


def tri_normal(t):
    n = _cross3(_sub(t[1], t[0]), _sub(t[2], t[0]))
    L = sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
    return (0.0, 0.0, 0.0) if L == 0 else (n[0] / L, n[1] / L, n[2] / L)


def mesh_checks(tris):
    """Closedness / orientation checks of a triangle soup.
    open_edges: directed edges without an opposite partner (holes or flipped faces).
    signed_volume > 0 means outward-facing normals."""
    key = lambda p: (round(p[0], 9), round(p[1], 9), round(p[2], 9))
    directed = {}
    degenerate = 0
    vol = 0.0
    for t in tris:
        a, b, c = (key(p) for p in t)
        if len({a, b, c}) < 3 or tri_normal(t) == (0.0, 0.0, 0.0):
            degenerate += 1
        for e in ((a, b), (b, c), (c, a)):
            directed[e] = directed.get(e, 0) + 1
        vol += (t[0][0] * (t[1][1] * t[2][2] - t[1][2] * t[2][1])
                - t[0][1] * (t[1][0] * t[2][2] - t[1][2] * t[2][0])
                + t[0][2] * (t[1][0] * t[2][1] - t[1][1] * t[2][0])) / 6.0
    open_edges = sum(1 for (a, b), n in directed.items() if directed.get((b, a), 0) != n)
    nonmanifold = sum(1 for n in directed.values() if n > 1)
    return {"triangles": len(tris), "open_edges": open_edges, "nonmanifold_edges": nonmanifold,
            "degenerate_triangles": degenerate, "signed_volume_m3": vol}


def write_stl_ascii(path, solids):
    """solids: list of (name, triangles). One 'solid' block per object ID so the
    importer can keep separate part surfaces."""
    with open(path, "w", encoding="ascii", newline="\n") as f:
        for name, tris in solids:
            f.write("solid %s\n" % name)
            for t in tris:
                n = tri_normal(t)
                f.write("  facet normal %.6e %.6e %.6e\n    outer loop\n" % n)
                for p in t:
                    f.write("      vertex %.6f %.6f %.6f\n" % p)
                f.write("    endloop\n  endfacet\n")
            f.write("endsolid %s\n" % name)


# ---------------------------------------------------------------- variant resolution
def resolve_buildings(site, variant):
    """Apply a geometry variant from config/cases.json to the site buildings.
    variant = {"remove_ids": [...], "remove_groups": [...],
               "set_height": {"groups"/"ids": ..., "to_id_height"/"value": ...}}
    Returns list of dicts {id, group, h, xy} (footprints unchanged)."""
    blds = [dict(b, xy=clean_ring(b["xy"])) for b in site["buildings"]]
    if variant.get("remove_all"):
        return []
    rm_ids = set(variant.get("remove_ids", []))
    rm_groups = set(variant.get("remove_groups", []))
    blds = [b for b in blds if b["id"] not in rm_ids and b["group"] not in rm_groups]
    sh = variant.get("set_height")
    if sh:
        if "to_id_height" in sh:
            ref = [b for b in site["buildings"] if b["id"] == sh["to_id_height"]]
            if not ref:
                raise KeyError(sh["to_id_height"])
            value = float(ref[0]["h"])
        else:
            value = float(sh["value"])
        for b in blds:
            if b["group"] in sh.get("groups", []) or b["id"] in sh.get("ids", []):
                b["h"] = value
    scale = variant.get("scale_heights")
    if scale:
        for b in blds:
            if b["group"] in scale.get("groups", []) or b["id"] in scale.get("ids", []):
                b["h"] = float(b["h"]) * float(scale["factor"])
    return blds


def check_site(site, mm_guard=(1.0, 5000.0), pair_limit=None):
    """All 2-D/3-D checks required by task book 3.2. Returns a report dict."""
    rep = {"buildings": [], "pairs": [], "patches": [], "bbox": None, "errors": [], "warnings": []}
    blds = [dict(b, xy=clean_ring(b["xy"])) for b in site["buildings"]]
    ids = [b["id"] for b in blds]
    if len(set(ids)) != len(ids):
        rep["errors"].append("duplicate building IDs")
    xs, ys, zs = [], [], [0.0]
    for b in blds:
        poly = b["xy"]
        A = signed_area(poly)
        dup = duplicate_vertices(poly)
        si = self_intersections(poly)
        tris, expect_vol = building_solid(b)
        mc = mesh_checks(tris)
        r = {"id": b["id"], "group": b["group"], "h_m": b["h"], "n_vertices": len(poly),
             "area_m2": round(abs(A), 3), "input_winding": "CCW" if A > 0 else "CW",
             "duplicate_vertices": dup, "self_intersections": si, **mc,
             "volume_matches_area_x_h": abs(mc["signed_volume_m3"] - expect_vol) <= 1e-6 * max(1.0, expect_vol)}
        rep["buildings"].append(r)
        if abs(A) <= 1.0:
            rep["errors"].append("%s: footprint area <= 1 m2" % b["id"])
        if dup:
            rep["errors"].append("%s: duplicate vertices %s" % (b["id"], dup))
        if si:
            rep["errors"].append("%s: self-intersecting edges %s" % (b["id"], si))
        if mc["open_edges"] or mc["nonmanifold_edges"] or mc["degenerate_triangles"]:
            rep["errors"].append("%s: surface not closed/manifold" % b["id"])
        if mc["signed_volume_m3"] <= 0 or not r["volume_matches_area_x_h"]:
            rep["errors"].append("%s: normals not outward or volume mismatch" % b["id"])
        if A < 0:
            rep["warnings"].append("%s: input ring is CW; reoriented to CCW for extrusion" % b["id"])
        xs += [p[0] for p in poly]
        ys += [p[1] for p in poly]
        zs.append(float(b["h"]))
    bounds = [(min(x), max(x), min(y), max(y)) for x, y in (zip(*b["xy"]) for b in blds)]
    for i in range(len(blds)):
        for j in range(i + 1, len(blds)):
            a, b = blds[i], blds[j]
            if pair_limit is not None:
                l, r, d, u = bounds[i]
                L, R, D, U = bounds[j]
                if max(l-R, L-r, d-U, D-u) > pair_limit:
                    continue  # separated bounding boxes prove no collision
            gap = polygon_gap(a["xy"], b["xy"])
            ov = gap == 0
            rep["pairs"].append({"a": a["id"], "b": b["id"], "overlap": ov, "min_gap_m": round(gap, 3)})
            if ov:
                rep["errors"].append("%s and %s interpenetrate" % (a["id"], b["id"]))
    for pid, r in site.get("patches_xy_minmax", {}).items():
        if not (r[0] < r[1] and r[2] < r[3]):
            rep["errors"].append("patch %s: bad [xmin,xmax,ymin,ymax]" % pid)
            continue
        hits = [b["id"] for b in blds if polygons_overlap(rect_polygon(r), b["xy"])]
        rep["patches"].append({"id": pid, "rect": r, "size_m": [r[1] - r[0], r[3] - r[2]],
                               "centre": [(r[0] + r[1]) / 2, (r[2] + r[3]) / 2], "overlaps_buildings": hits})
        if hits:
            rep["warnings"].append("patch %s overlaps footprints %s (points there will be invalid)" % (pid, hits))
    bbox = [min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)]
    rep["bbox"] = bbox
    ext = max(bbox[1] - bbox[0], bbox[3] - bbox[2], bbox[5] - bbox[4])
    if not (mm_guard[0] <= ext <= mm_guard[1]):
        rep["errors"].append("bounding-box extent %.3g m outside plausible range %s (mm/m mix-up?)" % (ext, mm_guard))
    rep["ok"] = not rep["errors"]
    return rep
