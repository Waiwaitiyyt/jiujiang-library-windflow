"""Download the map data used for the G1 site model (network required).

  input/fetched/osm_map_<half>m.osm   OpenStreetMap API 0.6 /map extract (ODbL)
  input/fetched/esri_z<Z>.png         Esri World Imagery mosaic (visual reference only)
  input/fetched/esri_z<Z>.json        its Web-Mercator georeference

Both sources are WGS84 (no GCJ-02 offset), checked by overlay in build_g1.py.
Usage: <python> scripts/fetch_map.py [--zoom 18] [--half-size-m 850]
"""
import argparse
import io
import json
import math
import os
import subprocess
import sys
import time
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from windlib import path  # noqa: E402

CENTRE = (29.712561, 115.989531)      # screenshot status-bar coordinate (search point, not a control point)
UA = {"User-Agent": "wind-study/0.1 (UWA research; contact via repo)"}
SOURCES = {
    "esri": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    "bing": "https://ecn.t{s}.tiles.virtualearth.net/tiles/a{q}.jpeg?g=1",
    "google": "https://mt{s}.google.com/vt/lyrs=s&x={x}&y={y}&z={z}",
}


def quadkey(x, y, z):
    q = ""
    for i in range(z, 0, -1):
        d, m = 0, 1 << (i - 1)
        d += 1 if x & m else 0
        d += 2 if y & m else 0
        q += str(d)
    return q


def tile_url(src, x, y, z):
    return SOURCES[src].format(z=z, x=x, y=y, s=(x + y) % 4, q=quadkey(x, y, z))


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
                return r.read()
        except Exception as e:  # network hiccups: back off and retry
            if i == tries - 1:
                raise
            print("retry", url, e)
            time.sleep(2 * (i + 1))


def lonlat_to_tile(lon, lat, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def tile_to_lonlat(x, y, z):
    n = 2 ** z
    lon = x / n * 360.0 - 180.0
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * y / n))))
    return lon, lat


def fetch_osm(half_m):
    lat, lon = CENTRE
    dlat = half_m / 111320.0
    dlon = half_m / (111320.0 * math.cos(math.radians(lat)))
    bbox = "%.6f,%.6f,%.6f,%.6f" % (lon - dlon, lat - dlat, lon + dlon, lat + dlat)
    data = get("https://api.openstreetmap.org/api/0.6/map?bbox=" + bbox)
    p = path("input", "fetched", "osm_map_%dm.osm" % half_m)
    with open(p, "wb") as f:
        f.write(data)
    print("OSM", len(data), "bytes, bbox", bbox)
    return bbox


def fetch_imagery(src, z, half_m):
    from PIL import Image, features
    lat, lon = CENTRE
    dlat = half_m / 111320.0
    dlon = half_m / (111320.0 * math.cos(math.radians(lat)))
    x0, y0 = lonlat_to_tile(lon - dlon, lat + dlat, z)
    x1, y1 = lonlat_to_tile(lon + dlon, lat - dlat, z)
    tx0, ty0, tx1, ty1 = int(x0), int(y0), int(x1), int(y1)
    W, H = (tx1 - tx0 + 1) * 256, (ty1 - ty0 + 1) * 256
    img = Image.new("RGB", (W, H))
    cache = path("input", "fetched", "cache", "%s_z%d" % (src, z))
    os.makedirs(cache, exist_ok=True)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            cp = os.path.join(cache, "%d_%d.jpg" % (tx, ty))
            if not os.path.exists(cp):
                with open(cp, "wb") as f:
                    f.write(get(tile_url(src, tx, ty, z)))
    # Only STAR's bundled Pillow needs the Windows GDI+ fallback.
    ext = "jpg" if features.check("jpg") else "png"
    if ext == "png":
        subprocess.run(["powershell", "-NoProfile", "-File", path("scripts", "jpg_to_png.ps1"), "-Dir", cache], check=True)
    for ty in range(ty0, ty1 + 1):
        for tx in range(tx0, tx1 + 1):
            cp = os.path.join(cache, "%d_%d.%s" % (tx, ty, ext))
            with Image.open(cp) as tile:
                img.paste(tile.convert("RGB"), ((tx - tx0) * 256, (ty - ty0) * 256))
    out = path("input", "fetched", "%s_z%d.png" % (src, z))
    img.save(out)
    west, north = tile_to_lonlat(tx0, ty0, z)
    east, south = tile_to_lonlat(tx1 + 1, ty1 + 1, z)
    geo = {"zoom": z, "tile_x0": tx0, "tile_y0": ty0, "width_px": W, "height_px": H,
           "west": west, "north": north, "east": east, "south": south,
           "projection": "EPSG:3857 tiles; pixel (u,v) -> tile coords (tx0 + u/256, ty0 + v/256)",
           "source": "%s imagery tiles, fetched %s, visual reference only" % (src, time.strftime("%Y-%m-%d"))}
    with open(path("input", "fetched", "%s_z%d.json" % (src, z)), "w", encoding="utf-8") as f:
        json.dump(geo, f, indent=2)
    print("%s z%d mosaic %dx%d px" % (src, z, W, H))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--zoom", type=int, default=18)
    ap.add_argument("--half-size-m", type=float, default=850)
    ap.add_argument("--source", choices=sorted(SOURCES), default="esri")
    ap.add_argument("--skip-osm", action="store_true")
    a = ap.parse_args()
    os.makedirs(path("input", "fetched"), exist_ok=True)
    if not a.skip_osm:
        fetch_osm(a.half_size_m)
    fetch_imagery(a.source, a.zoom, a.half_size_m)


if __name__ == "__main__":
    main()
