"""Rebuild reviewed G1 geometry from CMAB + OSM or re-export the checked-in model.
See README for usage. No network, image codecs or solver needed.
"""
import argparse
import hashlib
import json
import math
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from windlib import path  # noqa: E402
from windlib.osm import parse_osm, grid_convergence_deg  # noqa: E402
from windlib.geometry import (signed_area, clean_ring, check_site, building_solid,  # noqa: E402
                              point_in_polygon, polygons_overlap, ensure_ccw,
                              polygon_gap, write_stl_ascii)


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
def baseline(gi, ways):
    cm = load("input", "fetched", "cmab_site.json")

    lib = [w for w in ways if w["id"] == gi["library_osm_way"]][0]
    lib_ll = lib["latlon"][:-1]
    tmp = Frame(lib_ll[0][0], lib_ll[0][1], 90.0)
    lib_enu = [tmp.enu(*p) for p in lib_ll]
    ce, cn = centroid(lib_enu)
    lat0 = lib_ll[0][0] + cn / tmp.ky
    lon0 = lib_ll[0][1] + ce / tmp.kx

    # Preserve the legacy frame through selection and sorting to keep B IDs stable.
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
    road_local = [F.local(lat0 + n/f0.ky, lon0 + e/f0.kx) for e, n in road_pts]
    road_y = statistics.median(p[1] for p in road_local)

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

    # Initial OSM candidates. The subsequent site review resolves partial duplicates.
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

    return buildings, F


def road_frame(gi, ways, origin):
    """Fit each carriageway independently. Average their directions and intercepts."""
    enu = Frame(*origin, 90)
    lines = []
    for w in ways:
        if w["tags"].get("name") != gi["road_name"] or not w["tags"].get("highway"):
            continue
        points = [p for p in (enu.enu(*q) for q in w["latlon"]) if abs(p[0]) <= gi["road_fit_half_length_m"]]
        if len(points) >= 2:
            (dx, dy), centre = fit_direction(points)
            lines.append((math.degrees(math.atan2(dx, dy)) % 180, centre, points))
    if len(lines) != 2:
        raise ValueError("Recheck OSM carriageway segmentation")
    beta = statistics.mean(line[0] for line in lines)
    frame = Frame(*origin, beta)
    def project(p, axis):
        return p[0]*axis[0] + p[1]*axis[1]
    info = []
    for bearing, centre, points in lines:
        slope = math.tan(math.radians(beta-bearing))
        intercept = project(centre, frame.ey) - slope*project(centre, frame.ex)
        err = [project(p, frame.ey) - slope*project(p, frame.ex) - intercept for p in points]
        info.append(dict(beta=round(bearing, 3), y=round(intercept, 3), n=len(points),
                         rms_m=round(math.sqrt(statistics.mean(v*v for v in err)), 3)))
    return frame, info


def registration(review):
    """Least-squares similarity from screen (u,-v) to tangent plane (x,y)."""
    us, vs, xs, ys = zip(*review["fit"])
    u0, v0, x0, y0 = map(statistics.mean, (us, vs, xs, ys))
    pairs = [(complex(u-u0, v0-v), complex(x-x0, y-y0)) for u, v, x, y in review["fit"]]
    gain = sum(a.conjugate()*b for a, b in pairs) / sum(abs(a)**2 for a, b in pairs)
    shift = complex(x0, y0) - gain*complex(u0, -v0)
    def local(u, v):
        q = gain*complex(u, -v) + shift
        return [round(q.real, 2), round(q.imag, 2)]
    info = {"gain": [gain.real, gain.imag], "shift": [shift.real, shift.imag]}
    for key in ("fit", "holdout"):
        err = [abs(gain*complex(u, -v) + shift - complex(x, y)) for u, v, x, y in review[key]]
        info[key] = {"n": len(err), "rms_m": round(math.sqrt(statistics.mean(v*v for v in err)), 3),
                     "max_m": round(max(err), 3)}
    return info, [[local(*p) for p in segment] for segment in review["arrows_px"]]


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def reviewed(gi, review, ways, old, legacy):
    # Baseline B numbers are spatial ranks. Never apply a patch to a different set.
    if digest(old) != "7a8cb31245c698afda6e15c87bad7a72697a441e842a0a9027c9ed0f733fda37":
        raise ValueError("Baseline changed. Reconcile IDs with g1_review.json first.")
    frame, roads = road_frame(gi, ways, (legacy.lat0, legacy.lon0))
    lookup = {w["id"]: w for w in ways}
    def osm_ring(wid):
        way = lookup[wid]
        if not way["closed"]:
            raise ValueError("unclosed map feature " + wid)
        return ensure_ccw([[round(t, 2) for t in frame.local(*p)] for p in way["latlon"][:-1]])
    def rotate(x, y):
        e, n = legacy.enu_from_local(x, y)
        return [round(e*a + n*b, 2) for a, b in (frame.ex, frame.ey)]
    buildings = []
    for base in old + [{"id": k} for k in review["add"]]:
        key = base["id"]
        if key in review["removed"]:
            continue
        edit = review["add"].get(key, review["edits"].get(key, {}))
        b = dict(base)
        b["group"] = ("towers" if key in review["tower_ids"] else "opposite" if key in review["opposite"]
                      else "library" if key == "LIB" else "bridge" if key == "BRIDGE" else "context")
        if "xy" in edit:
            b.update(xy=ensure_ccw(edit["xy"]), source="Google z19 / g1_review.json")
        else:
            b["xy"] = [rotate(*p) for p in b["xy"]]
        for field in ("name", "z0", "upper", "shoulder"):
            if field in edit:
                b[field] = edit[field]
        if "levels" in edit:
            low, b["h"], high = edit["levels"]
            b["h_src"] = edit["evidence"]
        else:
            # Screening envelopes only, not statistical confidence intervals.
            margin = 0.4 if b["h_src"].startswith("fill") else 0.2
            low, high = [round(b["h"]*(1+sign*margin), 1) for sign in (-1, 1)]
            if "xy" in edit:
                b["h_src"] += " (inherited from %s)" % base["source"]
        b.update(height_low=low, height_base=b["h"], height_high=high,
                 confidence="medium" if b["h_src"].startswith("OSM building:levels") else "low")
        buildings.append(b)
    ground = []
    for item in review["map"]:
        feature = dict(item)
        if "osm" in item:
            feature["xy"] = osm_ring(item["osm"])
        feature["xy"] = ensure_ccw(feature["xy"])
        ground.append(feature)
    reg, arrows = registration(review)
    return {"model": "G1_reviewed", "units": "m", "axis_x_azimuth_deg_true": round(frame.beta, 3),
            "origin_wgs84": [round(legacy.lat0, 7), round(legacy.lon0, 7)],
            "road_centreline_y_m": round(statistics.mean(r["y"] for r in roads), 2),
            "carriageways": roads, "registration": reg, "arrow_segments_xy": arrows,
            "imagery": {"origin_px": review["reference_origin_px"],
                        "m_per_px_enu": review["reference_m_per_px_enu"]},
            "buildings": buildings, "patches_xy_minmax": review["patches"], "heights_agl_m": [1.5, 5, 10, 15],
            "map_features": ground,
            "provenance": {"base": "CMAB (Zhang, Zhao & Long 2025) + © OpenStreetMap contributors (ODbL)",
                           "frame": "WGS84 tangent plane at original OSM library centroid, equal-weight carriageways",
                           "review": "config/g1_review.json", "inputs_hash": digest([gi, review])}}


def validate(site):
    result = check_site(site, pair_limit=3)
    if result["errors"] or result["warnings"]:
        raise ValueError(result["errors"] + result["warnings"])
    for b in site["buildings"]:
        if not b.get("z0", 0) < b["height_low"] <= b["h"] == b["height_base"] <= b["height_high"]:
            raise ValueError("height bounds " + b["id"])
        for f in site["map_features"]:
            if not b.get("z0") and polygons_overlap(b["xy"], f["xy"]):
                raise ValueError("%s conflicts with %s" % (b["id"], f["name"]))
    return result


def report(site, review, checks):
    bs = {b["id"]: b for b in site["buildings"]}
    def ids(group):
        return "、".join(k for k, b in bs.items() if b["group"] == group)
    reg = site["registration"]
    def gap(a, b):
        return polygon_gap(bs[a]["xy"], bs[b]["xy"])
    def digest_file(rel):
        with open(path(*rel.split("/")), "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    lat, lon = site["origin_wgs84"]
    frame = Frame(lat, lon, site["axis_x_azimuth_deg_true"])
    cur = frame.local(29.712561, 115.989531)
    lines = [
        "# 九江市图书馆街区 · G1 几何复核",
        "",
        "由 `scripts/build_g1.py` 生成。仅供冬季风环境机理筛查，尚无现场测量。"
        "打开 [交互地图](g1_view.html) 可切换三维、平面和截图叠合。[米制 STL](stl/G1_BASE.stl) 每个实体保留独立 ID。",
        "",
        "## 平面和方位",
        "",
        f"- 原点固定在旧 OSM 图书馆轮廓形心，WGS84 ({lat:.7f}, {lon:.7f})。"
        "修订后的建筑形心可偏离原点。采用椭球局部东、北米制坐标，+x 沿路向东略偏南，+y 朝学校，+z 向上。",
        f"- 两幅车道分别拟合后等权平均。+x 真方位角 {frame.beta:.3f}°，"
        f"道路中心 y = {site['road_centreline_y_m']:.2f} m。旧值 93.77°、62.74 m，混合节点中位数受北幅采样较多影响。",
        *[f"- OSM 单幅路轴 {r['n']} 点，方向 {r['beta']:.3f}°，截距 {r['y']:.2f} m，横向均方根残差 {r['rms_m']:.2f} m。"
          for r in site["carriageways"]],
        f"- UTM 50N 的近似子午线收敛角 {grid_convergence_deg(lat,lon):.2f}°。这里直接按真北旋转，无需再修正。"
        "可见铺装边缘约 y = 43 至 68 m，与矢量路轴相差数米，路轴不代表实测中央隔离带。",
        f"- 截图底栏坐标投影为 ({cur[0]:.1f}, {cur[1]:.1f}) m，距原点 {math.hypot(*cur):.1f} m。"
        "与光标位置解释相容，未用作控制点。",
        f"- 原图对 z19 采用相似变换，每像素 {math.hypot(*reg['gain']):.3f} m。"
        f"{reg['fit']['n']} 点拟合 RMS {reg['fit']['rms_m']:.2f} m，"
        f"{reg['holdout']['n']} 点留出 RMS {reg['holdout']['rms_m']:.2f} m，最大 {reg['holdout']['max_m']:.2f} m。"
        "影像可能同源，仅代表图间配准，无法证明绝对定位精度或楼脚误差。红箭头只复述观察者标记。",
        "",
        "## 模型变化",
        "",
        f"G0 为 5 个概念体，原 G1 有 133 个对象。复核撤销或合并 {len(review['removed'])} 个，"
        f"补入 {len(review['add'])} 个，现有 {len(bs)} 个实体。原筛选以形心 320 m 为主，"
        "另纳入 700 m 内估高至少 40 m 的候选。外围仅作背景，不能保证远端高层齐全。",
        "",
        "- 馆舍按主屋面和上部体量合为一个连续闭合实体，保留后凹角及斜翼。学校红顶楼保留内院，"
        "晨光教学楼与东邻分离。校门及天桥仅建架空部分，桥梯、柱、门禁不详。",
        "- 临街转角按连续楼体合并。西侧馆后楼 B0067 改归住宅组。五个体量依影像分组，"
        "编号并非开发商楼号。影长受拍摄时刻、地形和屋顶偏移影响，未用来反算绝对高度。",
        "- 原 7 对穿插涉及 B0034/35、B0036/42、B0042/43、B0047/48、B0064/65、B0114/15、B0125/27。"
        "逐项依据和旧 ID 保存在 [修订表](../config/g1_review.json)。",
        "- 地图层标出庐山南路、支路、球场、南门湖及露天池，供定位。平地假设不变，尚未划分求解器粗糙壁面。",
        f"- 塔楼组 {ids('towers')}。对面遮挡组 {ids('opposite')}。G0 算例和探针文件保持原版。",
        "",
        "|对象|低 / 基准 / 高 (m)|依据及假设|", "|---|---|---|"]
    for k, b in bs.items():
        if k in review["add"] or "levels" in review["edits"].get(k, {}):
            lines.append(f"|{b['name']} · {k}|{b['height_low']} / {b['h']} / {b['height_high']}|{b['h_src']}|")
    lines += ["", "其余 CMAB 估高及 OSM 层数换算值按 ±20% 筛查，邻域填补按 ±40%。"
              "区间用于敏感性分析，未按概率标定。h 是距地顶标高，架空件下缘为 z0。",
              "", "## 几何验证", "",
              f"- {len(bs)} 个实体，{sum(b['triangles'] for b in checks['buildings'])} 个三角面。"
              "轮廓自交、重复点、实体穿插、开口边、非流形边及退化面均为 0，法向及分层体积校验通过。",
              f"- 包围盒 [xmin, xmax, ymin, ymax, zmin, zmax] = {checks['bbox']} m。所有样区均无建筑投影侵入。",
              "- 划网格前需复核小于 2 m 的模型窄缝，包括 " + "、".join(
                  f"{p['a']}/{p['b']} {p['min_gap_m']:.2f} m" for p in checks['pairs'] if p['min_gap_m'] < 2),
              "", "|相邻体量|最小水平净宽 (m)|", "|---|---:|"]
    for a, b in [("LIB","T11519"),("LIB","B0076"),("LIB","B0067"),("T11519","T11517"),
                 ("T11517","T11514"),("T11514","T11513"),("B0067","T11517")]:
        lines.append(f"|{a} ↔ {b}|{gap(a,b):.1f}|")
    lines += ["", review["patch_note"], "", "|样区|x 范围 (m)|y 范围 (m)|", "|---|---|---|"]
    for name, (l, r, d, u) in site["patches_xy_minmax"].items():
        lines.append(f"|{name}|{l} 至 {r}|{d} 至 {u}|")
    lines += ["", "## 复核资料与限制", "",
              "优先核实中基学府分栋层数及裙房、馆舍退台与首层通透性、校门和树带遮挡。"
              "屋面偏移与墙脚遮蔽可能造成数米误差。场地版本按所见影像，不代表改造后现状。",
              "", "- [CMAB](https://doi.org/10.6084/m9.figshare.27992417)，Zhang、Zhao、Long，2025。江西包 53795066，"
              "SHA256 `869af40c3d6dc46475e5e6faeda34ad5a682637796d40ebf54aa0cb24deacc62`。",
              "- [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)，ODbL。"
              "本地 OSM 文件 SHA256 `" + digest_file("input/fetched/osm_map_850m.osm") + "`。",
              "- 用户截图标记 11/7/2023。Google 卫星 z19 于 " + review['date'] + " 复核，拍摄时刻未知，"
              "底图未随仓库分发。配准点和影像散列见修订表。",
              "- [图书馆项目公示转载](https://www.sohu.com/a/968838314_122434053)记录层数与建筑面积。"
              "[中基学府项目介绍](https://www.fangdaquan.vip/s_zhongjixuefu/)记录五栋。"
              "[房源列表](https://jiujiang.anjuke.com/sale/b1074-l2-o5/)可见 18 和 26 层，均不能逐栋定高。", ""]
    return "\n".join(lines)


def write_text(name, value):
    with open(path(name), "w", encoding="utf-8", newline="\n") as f:
        f.write(value)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from-site", action="store_true", help="export checked-in site without CMAB")
    args = ap.parse_args()
    gi, review = load("config", "g1_inputs.json"), load("config", "g1_review.json")
    if args.from_site:
        site = load("config", "site_g1.json")
        if site["provenance"]["inputs_hash"] != digest([gi, review]):
            raise ValueError("Inputs changed. Rebuild from CMAB.")
    else:
        _, ways, _ = parse_osm(path("input", "fetched", "osm_map_850m.osm"))
        site = reviewed(gi, review, ways, *baseline(gi, ways))
    checks = validate(site)
    solids = [(b["id"], building_solid(b)[0]) for b in site["buildings"]]
    with open(path("templates", "g1_view.html"), encoding="utf-8") as f:
        template = f.read()
    payload = dict(site, triangles=[tris for _, tris in solids])
    html = template.replace("__G1_DATA__", json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))
    if not args.from_site:
        write_text("config/site_g1.json", json.dumps(site, ensure_ascii=False, indent=1) + "\n")
    write_text("geometry/g1_report.md", report(site, review, checks))
    write_text("geometry/g1_view.html", html)
    write_stl_ascii(path("geometry", "stl", "G1_BASE.stl"), solids)
    print("G1 OK: %d solids, %d triangles" % (len(solids), sum(len(t) for _, t in solids)))


if __name__ == "__main__":
    main()
