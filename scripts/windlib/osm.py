"""OpenStreetMap XML parsing and WGS84 -> UTM 50N / Web-Mercator conversion."""
import math
import xml.etree.ElementTree as ET

# ---------------------------------------------------------------- projections
_A, _F = 6378137.0, 1 / 298.257223563
_K0 = 0.9996


def utm_zone50n(lat, lon, lon0=117.0):
    """WGS84 -> UTM zone 50N (EPSG:32650) easting/northing in metres
    (Krueger series, mm-level accuracy inside the zone)."""
    n = _F / (2 - _F)
    A = _A / (1 + n) * (1 + n ** 2 / 4 + n ** 4 / 64)
    al = [n / 2 - 2 * n ** 2 / 3 + 5 * n ** 3 / 16, 13 * n ** 2 / 48 - 3 * n ** 3 / 5, 61 * n ** 3 / 240]
    phi, lam = math.radians(lat), math.radians(lon - lon0)
    e = math.sqrt(_F * (2 - _F))
    t = math.sinh(math.atanh(math.sin(phi)) - e * math.atanh(e * math.sin(phi)))
    xi = math.atan2(t, math.cos(lam))
    eta = math.atanh(math.sin(lam) / math.sqrt(1 + t * t))
    E = eta + sum(al[j] * math.cos(2 * (j + 1) * xi) * math.sinh(2 * (j + 1) * eta) for j in range(3))
    N = xi + sum(al[j] * math.sin(2 * (j + 1) * xi) * math.cosh(2 * (j + 1) * eta) for j in range(3))
    return 500000.0 + _K0 * A * E, _K0 * A * N


def grid_convergence_deg(lat, lon, lon0=117.0):
    """Angle from grid north to true north (approx.), degrees."""
    return math.degrees(math.atan(math.tan(math.radians(lon - lon0)) * math.sin(math.radians(lat))))


def merc_px(lat, lon, z):
    """WGS84 -> global Web-Mercator pixel coordinates at zoom z (256 px tiles)."""
    n = 256 * 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


# ---------------------------------------------------------------- OSM
def parse_osm(path):
    root = ET.parse(path).getroot()
    nodes = {n.get("id"): (float(n.get("lat")), float(n.get("lon"))) for n in root.findall("node")}
    ways = []
    for w in root.findall("way"):
        refs = [nd.get("ref") for nd in w.findall("nd")]
        if not all(r in nodes for r in refs):
            continue
        tags = {t.get("k"): t.get("v") for t in w.findall("tag")}
        ways.append({"id": w.get("id"), "tags": tags, "latlon": [nodes[r] for r in refs],
                     "closed": len(refs) > 3 and refs[0] == refs[-1]})
    rels = []
    wmap = {w["id"]: w for w in ways}
    for r in root.findall("relation"):
        tags = {t.get("k"): t.get("v") for t in r.findall("tag")}
        members = [(m.get("type"), m.get("ref"), m.get("role")) for m in r.findall("member")]
        rels.append({"id": r.get("id"), "tags": tags,
                     "outer": [wmap[ref] for t, ref, role in members if t == "way" and role == "outer" and ref in wmap],
                     "inner": [wmap[ref] for t, ref, role in members if t == "way" and role == "inner" and ref in wmap]})
    return nodes, ways, rels
