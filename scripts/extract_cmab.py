"""Clip the CMAB building dataset (Zhang, Zhao & Long 2025, Sci Data 12:430,
doi:10.6084/m9.figshare.27992417) to the study area.

Input : input/fetched/cache/cmab/jiangxi.zip (figshare file 53795066, 374 MB, not in git)
Output: input/fetched/cmab_site.json  - footprints (WGS84 lat/lon) + height/floor attributes
Usage : <python> scripts/extract_cmab.py [--half-size-m 900]
"""
import argparse
import json
import math
import os
import sys
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from windlib import path                                    # noqa: E402
from windlib.shapefile_min import read_dbf, iter_polygons   # noqa: E402

CITY_FILE = "processed_778_20210722_all"   # natural city whose bbox contains the site
CENTRE = (29.712561, 115.989531)
R = 6378137.0
KEEP = ["merged_id", "Height", "Function", "Age", "Quality", "Structure", "Style"]


def to3857(lat, lon):
    return R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def to_latlon(x, y):
    return math.degrees(2 * math.atan(math.exp(y / R)) - math.pi / 2), math.degrees(x / R)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--half-size-m", type=float, default=900)
    a = ap.parse_args()
    z = zipfile.ZipFile(path("input", "fetched", "cache", "cmab", "jiangxi.zip"))
    names = {i.filename.rsplit(".", 1)[-1]: i for i in z.infolist() if CITY_FILE in i.filename}
    X, Y = to3857(*CENTRE)
    k = 1 / math.cos(math.radians(CENTRE[0]))      # Web-Mercator scale factor
    h = a.half_size_m * k
    dbf = read_dbf(z.read(names["dbf"]))
    out = []
    for idx, bb, rings in iter_polygons(z.read(names["shp"])):
        if bb[2] < X - h or bb[0] > X + h or bb[3] < Y - h or bb[1] > Y + h:
            continue
        rec = {key: dbf[idx].get(key) for key in KEEP}
        rec["rings_latlon"] = [[[round(v, 8) for v in to_latlon(x, y)] for x, y in ring] for ring in rings]
        out.append(rec)
    meta = {"source": "CMAB v7 (figshare 27992417), file %s, clipped +/- %g m around %s" % (CITY_FILE, a.half_size_m, CENTRE),
            "citation": "Zhang Y., Zhao H., Long Y. (2025) CMAB: A Multi-Attribute Building Dataset of China. Scientific Data 12, 430",
            "note": "Height is an ML prediction (m); footprints from imagery segmentation; WGS84 via EPSG:3857",
            "n_buildings": len(out)}
    with open(path("input", "fetched", "cmab_site.json"), "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "buildings": out}, f, ensure_ascii=False)
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
