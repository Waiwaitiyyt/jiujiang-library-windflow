"""Offline build entry point (PREPARE_ONLY).

Regenerates every derived file from config/ and input/raw/:
  input/sources.csv, geometry/*, cases/manifest.*, cases/common/*, the P0/P1
  example case inputs, reports/*.
It never writes results/, never submits a job and never starts a solver or a
licensed program. Example case folders that already contain anything not
written by this script (e.g. a .sim file, logs, solution data) are left alone.

Usage:  <python> scripts/build.py            (from the project root or anywhere)
"""
import csv
import datetime
import hashlib
import io
import json
import os
import platform
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from windlib import ROOT, path                                  # noqa: E402
from windlib.geometry import (load_site, check_site, extrude, write_stl_ascii, resolve_buildings,
                              signed_area, clean_ring, rect_polygon, polygon_gap)  # noqa: E402
from windlib.transforms import (relative_to_local, flow_heading_local_deg, to_wind_frame,
                                from_wind_frame, local_to_px, IMAGE_SIZE_PX)  # noqa: E402
from windlib.abl import inlet_table, profile, u_star, ks_from_z0  # noqa: E402
from windlib.postproc import patch_points, common_valid, section_points  # noqa: E402
from windlib.cases import expand, check_pairs  # noqa: E402
from windlib.domain import domain_box, frontal_area, cell_estimate, box_volume  # noqa: E402

WRITTEN = []          # project-relative paths written in this run
SKIPPED = []
PROTECTED_TOP = ("results",)


def rel(p):
    return os.path.relpath(p, ROOT).replace("\\", "/")


def guard(p):
    r = rel(p)
    if r.split("/")[0] in PROTECTED_TOP or r.startswith(".."):
        raise RuntimeError("build.py must not write %s" % r)


def write_text(relpath, text):
    p = path(*relpath.split("/"))
    guard(p)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    WRITTEN.append(relpath)


def write_json(relpath, obj):
    write_text(relpath, json.dumps(obj, ensure_ascii=False, indent=2) + "\n")


def write_csv(relpath, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    write_text(relpath, buf.getvalue())


def load_json(*parts):
    with open(path(*parts), encoding="utf-8") as f:
        return json.load(f)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def r3(v):
    return round(v, 3)


# ---------------------------------------------------------------- sources
def webp_size(p):
    """Width/height from a WebP header without an image library."""
    with open(p, "rb") as f:
        b = f.read(40)
    if b[:4] != b"RIFF" or b[8:12] != b"WEBP":
        return None
    kind = b[12:16]
    if kind == b"VP8 ":
        return (int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF)
    if kind == b"VP8L":
        b0, b1, b2, b3 = b[21:25]
        return (1 + (b0 | (b1 & 0x3F) << 8), 1 + ((b1 >> 6) | (b2 << 2) | ((b3 & 0x0F) << 10)))
    if kind == b"VP8X":
        return (1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little"))
    return None


def build_sources():
    raw = path("input", "raw")
    rows = []
    site_img = os.path.join(raw, "site.webp")
    if os.path.exists(site_img):
        size = webp_size(site_img)
        rows.append(["SRC_SITE_IMG", "input/raw/site.webp", "Google Earth screenshot annotated by observer (two red arrows)",
                     "user upload", "imagery date string '11/7/2023' (verbatim)", "image pixels; local frame via config/site_meta.json",
                     "px (0.481 m/px approx)", sha256(site_img), os.path.getsize(site_img), "medium (layout) / low (dimensions)",
                     "decoded size %sx%s px; expected 1914x952" % size if size else "size not decoded"])
    png = os.path.join(raw, "site.png")
    if os.path.exists(png):
        rows.append(["SRC_SITE_PNG", "input/raw/site.png", "PNG copy of the screenshot (optional, for overlay)", "user",
                     "", "image pixels", "px", sha256(png), os.path.getsize(png), "as SRC_SITE_IMG", ""])
    tb = os.path.join(raw, "Jiujiang_Wind_CFD_taskbook_v1.0.md")
    if os.path.exists(tb):
        rows.append(["SRC_TASKBOOK", "input/raw/Jiujiang_Wind_CFD_taskbook_v1.0.md", "Pre-processing task book v1.0 (2026-12-14)",
                     "project lead", "2026-12-14", "local frame (section 3)", "SI", sha256(tb), os.path.getsize(tb), "authoritative for scope", ""])
    rows.append(["SRC_G0", "config/site_g0.json", "G0 concept footprints/heights, transcribed verbatim from task book 3.2",
                 "task book", "2026-12-14", "local frame, x not calibrated to north", "m", sha256(path("config", "site_g0.json")),
                 os.path.getsize(path("config", "site_g0.json")), "concept only - NOT survey data", ""])
    refs = [
        ("REF1", "https://jjsh.sinopec.com/jjsh/content_file/info/gsxx/tfhjyjya/2026/6/a529ac7d314d4cbb9a1a2dc5d3f4b717.pdf#page=59", "regional winter wind prior (N-NE)", "regional prior, not site data"),
        ("REF2", "https://www.sohu.com/a/968838314_122434053", "library address / 7 storeys", "height hint only"),
        ("REF3", "https://www.fangdaquan.vip/s_zhongjixuefu/", "adjacent 中基学府 location", "adjacency only"),
        ("REF4", "https://research.tue.nl/nl/publications/a-numerical-study-on-the-existence-of-the-venturi-effect-in-passa-2/", "Blocken et al. Venturi in passages", "method"),
        ("REF5", "https://doc.openfoam.com/2312/tools/processing/boundary-conditions/rtm/derived/atmospheric/atmBoundaryLayer/", "atmBoundaryLayer v2312", "method"),
        ("REF6", "https://www.sciencedirect.com/science/article/pii/S135223100600834X", "Blocken, Stathopoulos, Carmeliet 2007 ABL wall functions", "method"),
        ("REF7", "https://www.airshed.co.uk/wp-content/uploads/2018/03/COST-732-Best-Practice-Guideline-May-2007.pdf", "COST 732 BPG", "method"),
        ("REF8", "https://www.sciencedirect.com/science/article/pii/S0167610508000445", "AIJ guidelines 2008", "method"),
        ("REF9", "https://www.aij.or.jp/%20jpn/publish/cfdguide/index_e.htm", "AIJ benchmark data (Case A)", "not downloaded"),
    ]
    for rid, url, desc, conf in refs:
        rows.append([rid, url, desc, "web (not fetched this round)", "", "", "", "", "", conf, "listed from task book section 9"])
    write_csv("input/sources.csv", ["id", "path_or_url", "description", "origin", "date", "crs", "units",
                                    "sha256", "bytes", "confidence", "notes"], rows)


# ---------------------------------------------------------------- geometry
def build_geometry(site, meta, cfg):
    rep = check_site(site)
    hmeta = meta["building_heights"]
    rows = []
    for b in site["buildings"]:
        poly = clean_ring(b["xy"])
        A = abs(signed_area(poly))
        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)
        hm = hmeta.get(b["id"], {})
        rows.append([b["id"], b["group"], b["h"], hm.get("height_low", "NA"), hm.get("height_high", "NA"),
                     len(poly), r3(A), r3(A * b["h"]), r3(cx), r3(cy), hm.get("source", "NA"), hm.get("confidence", "NA")])
    write_csv("geometry/g0_objects.csv", ["id", "group", "h_base_m", "h_low_m", "h_high_m", "n_vertices", "area_m2",
                                         "volume_m3", "vertex_mean_x_m", "vertex_mean_y_m", "height_source", "confidence"], rows)

    # passages between footprints vs. local cell size
    z3 = [z for z in load_json("config", "mesh.json")["zones"] if z["id"] == "Z3_local"][0]
    passages = []
    for p in rep["pairs"]:
        if p["min_gap_m"] < 60:
            passages.append(dict(p, cells_at_dx=[r3(p["min_gap_m"] / d) for d in z3["dx_range"]],
                                 dx_m=z3["dx_range"], ok_10_cells_at_coarse_dx=p["min_gap_m"] / z3["dx_range"][1] >= 10))
    rep["passages_lt_60m"] = passages
    write_json("geometry/g0_check_report.json", rep)
    md = ["# G0 geometry check (generated)", "",
          "Overall: **%s**" % ("PASS" if rep["ok"] else "FAIL"), "",
          "| id | group | h (m) | vertices | area (m2) | winding in | open edges | non-manifold | degenerate | volume = area*h | self-intersections | duplicate vertices |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for b in rep["buildings"]:
        md.append("| %s | %s | %s | %d | %.1f | %s | %d | %d | %d | %s | %s | %s |" % (
            b["id"], b["group"], b["h_m"], b["n_vertices"], b["area_m2"], b["input_winding"], b["open_edges"],
            b["nonmanifold_edges"], b["degenerate_triangles"], b["volume_matches_area_x_h"],
            b["self_intersections"] or "none", b["duplicate_vertices"] or "none"))
    md += ["", "Bounding box [xmin,xmax,ymin,ymax,zmin,zmax] (m): %s" % rep["bbox"], "",
           "## Pairwise clearance", "", "| pair | overlap | min gap (m) |", "|---|---|---|"]
    md += ["| %s-%s | %s | %.2f |" % (p["a"], p["b"], p["overlap"], p["min_gap_m"]) for p in rep["pairs"]]
    md += ["", "## Gaps < 60 m vs Z3 local cell size %s m (target >= 10 cells across)" % z3["dx_range"], "",
           "| pair | gap (m) | cells at fine / coarse dx | >= 10 at coarse dx |", "|---|---|---|---|"]
    md += ["| %s-%s | %.2f | %s | %s |" % (p["a"], p["b"], p["min_gap_m"], p["cells_at_dx"], p["ok_10_cells_at_coarse_dx"]) for p in passages]
    md += ["", "## Patches", "", "| patch | rect [xmin,xmax,ymin,ymax] | size (m) | overlaps footprints |", "|---|---|---|---|"]
    md += ["| %s | %s | %s | %s |" % (p["id"], p["rect"], p["size_m"], p["overlaps_buildings"] or "none") for p in rep["patches"]]
    md += ["", "Errors: %s" % (rep["errors"] or "none"), "", "Warnings: %s" % (rep["warnings"] or "none"), "",
           "Note: G0 is a concept model for pipeline testing. It is NOT survey data."]
    write_text("geometry/g0_check_report.md", "\n".join(md) + "\n")

    # STL per geometry variant (one 'solid' per object ID)
    variants = {}
    for key, v in cfg["variants"].items():
        blds = resolve_buildings(site, v)
        variants[key] = blds
        if not blds:
            continue
        solids = [(b["id"], extrude(b["xy"], float(b["h"]))) for b in blds]
        p = path("geometry", "stl", "G0_%s.stl" % key)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        write_stl_ascii(p, solids)
        WRITTEN.append(rel(p))
    write_json("geometry/g0_variants.json", {k: [{"id": b["id"], "group": b["group"], "h": b["h"], "xy": b["xy"]} for b in v]
                                             for k, v in variants.items()})
    return rep, variants


# ---------------------------------------------------------------- probes
def build_probes(site, cfg, variants):
    pc = load_json("config", "probes.json")
    mask_sets = [variants[k] for k in pc["mask_case_variants"]]
    rows, xyz, summary = [], [], []
    for pid, rect in site["patches_xy_minmax"].items():
        pts2 = patch_points(rect, pc["patch_spacing_m"])
        for z in site["heights_agl_m"]:
            pts = [(x, y, z) for (x, y) in pts2]
            valid = common_valid(pts, mask_sets)
            summary.append([pid, z, len(pts), sum(valid), r3(sum(valid) / len(pts))])
            for i, ((x, y, zz), ok) in enumerate(zip(pts, valid)):
                pt_id = "%s_z%s_%04d" % (pid, ("%g" % z).replace(".", "p"), i)
                rows.append([pt_id, pid, zz, r3(x), r3(y), int(ok)])
                xyz.append([r3(x), r3(y), zz])
    write_csv("geometry/probes/probes_patches.csv", ["point_id", "patch_id", "z_agl_m", "x_m", "y_m", "valid_common"], rows)
    write_csv("geometry/probes/probes_patches_xyz.csv", ["X", "Y", "Z"], xyz)
    write_csv("geometry/probes/patch_valid_summary.csv", ["patch_id", "z_agl_m", "n_points", "n_valid", "valid_fraction"], summary)
    s = pc["sections"]
    srows = []
    for x in s["x_m"]:
        for z in site["heights_agl_m"]:
            pts = section_points(x, s["y_from_m"], s["y_to_m"], s["dy_m"], z)
            for (px, py, pz), ok in zip(pts, common_valid(pts, mask_sets)):
                srows.append(["SEC_x%s" % ("%g" % x).replace("-", "m"), pz, px, r3(py), int(ok)])
    write_csv("geometry/probes/probes_sections.csv", ["section_id", "z_agl_m", "x_m", "y_m", "valid_common"], srows)
    return summary


# ---------------------------------------------------------------- domain + resources
def standard_domain(blds, H, mcfg, factor=1.0, step=5):
    """Wind-aligned box size valid for ANY direction (0..355 deg), so the far-field
    mesh does not change between directions or between ablation variants."""
    d = mcfg["domain"]
    kw = dict(upstream=d["upstream_H"] * factor, downstream=d["downstream_H"] * factor,
              lateral=d["lateral_H"] * factor, top=d["top_H"] * factor, h_roof=H)
    Lmax = Wmax = 0.0
    worst_block = (0.0, None)
    for a in range(0, 360, step):
        v = relative_to_local(a)
        bx = domain_box(blds, v, H, **kw)
        Lmax, Wmax = max(Lmax, bx["L"]), max(Wmax, bx["W"])
    Ht = H + d["top_H"] * factor * H
    for a in range(0, 360, step):
        v = relative_to_local(a)
        bl = frontal_area(blds, v) / (Wmax * Ht)
        if bl > worst_block[0]:
            worst_block = (bl, a)
    return {"L": Lmax, "W": Wmax, "Ht": Ht, "volume_m3": Lmax * Wmax * Ht, "kw": kw,
            "worst_blockage": worst_block[0], "worst_blockage_delta_deg": worst_block[1]}


def place_domain(blds_envelope, delta, std):
    """Place the standard box for one direction: inlet 5H upstream of the first
    building of the (fixed) BASE envelope, centred laterally."""
    v = relative_to_local(delta)
    s, n = [], []
    for b in blds_envelope:
        for (x, y) in b["xy"]:
            si, ni = to_wind_frame(x, y, v)
            s.append(si)
            n.append(ni)
    H = std["kw"]["h_roof"]
    s0 = min(s) - std["kw"]["upstream"] * H
    nc = 0.5 * (min(n) + max(n))
    box = {"s": [s0, s0 + std["L"]], "n": [nc - std["W"] / 2, nc + std["W"] / 2], "z": [0.0, std["Ht"]]}
    box["corners_local_xy"] = [[r3(c) for c in from_wind_frame(si, ni, v)] for si, ni in
                               ((box["s"][0], box["n"][0]), (box["s"][1], box["n"][0]),
                                (box["s"][1], box["n"][1]), (box["s"][0], box["n"][1]))]
    box["flow_vector_local"] = [r3(c) for c in v]
    box["flow_heading_local_deg"] = r3(flow_heading_local_deg(v))
    box["downstream_clearance_m"] = r3(box["s"][1] - max(s))
    box["lateral_clearance_m"] = [r3(min(n) - box["n"][0]), r3(box["n"][1] - max(n))]
    box["L"], box["W"], box["Ht"] = std["L"], std["W"], std["Ht"]
    return box


def build_resources(site, meta, variants, mcfg):
    hh = meta["building_heights"]
    H = max(hh[b["id"]]["height_high"] for b in site["buildings"])
    base = variants["BASE"]
    high = [dict(b, h=hh[b["id"]]["height_high"]) for b in base]
    std = standard_domain(high, H, mcfg)
    big = standard_domain(high, H, mcfg, factor=1.5)
    zones = mcfg["zones"]
    levels = {}
    for lvl, scale in mcfg["levels"].items():
        est = cell_estimate(zones, std["volume_m3"], scale)
        nv_low = sum(e["N_low"] for e in est)
        nv_high = sum(e["N_high"] for e in est)
        # near-wall layers: ground of Z2 plus building surfaces at Z2 spacing
        z2 = [z for z in zones if z["id"] == "Z2_focus"][0]
        ground = (z2["box"][1] - z2["box"][0]) * (z2["box"][3] - z2["box"][2])
        surf = 0.0
        for b in base:
            poly = clean_ring(b["xy"])
            per = sum(((poly[i][0] - poly[i - 1][0]) ** 2 + (poly[i][1] - poly[i - 1][1]) ** 2) ** 0.5 for i in range(len(poly)))
            surf += per * b["h"] + abs(signed_area(poly))
        nl = mcfg["near_wall"]["prism_layers_range"]
        dxf, dxc = (d * scale for d in z2["dx_range"])
        prism = [(ground + surf) / dxc ** 2 * nl[0], (ground + surf) / dxf ** 2 * nl[1]]
        tf = mcfg["transition_factor_range"]
        levels[lvl] = {"spacing_scale": scale, "zones": [dict(e, N_low=round(e["N_low"]), N_high=round(e["N_high"])) for e in est],
                       "volume_cells": [round(nv_low), round(nv_high)], "near_wall_layer_cells": [round(prism[0]), round(prism[1])],
                       "transition_factor": tf,
                       "total_cells_range": [round((nv_low + prism[0]) * tf[0]), round((nv_high + prism[1]) * tf[1])]}
    deltas = load_json("config", "flow.json")["direction"]["screening_delta_deg"]
    placed = {str(d): place_domain(base, d, std) for d in deltas}
    blockage = {str(d): r3(frontal_area(high, relative_to_local(d)) / (std["W"] * std["Ht"])) for d in deltas}
    uniform_1m = std["volume_m3"]
    out = {
        "_note": "Design-stage ESTIMATE from N ~ sum(V_i / dx_i^3) over nested refinement boxes. Not a mesh. Memory and run time are 'TBD by pilot' (no RANS history for this backend on this machine).",
        "H_m": H, "H_rule": mcfg["domain"]["H_rule"],
        "domain_std": {"L_m": r3(std["L"]), "W_m": r3(std["W"]), "Ht_m": r3(std["Ht"]), "volume_m3": round(std["volume_m3"]),
                       "worst_blockage_any_direction": r3(std["worst_blockage"]), "worst_blockage_delta_deg": std["worst_blockage_delta_deg"],
                       "blockage_limit": mcfg["domain"]["blockage_max"]},
        "domain_x1p5": {"L_m": r3(big["L"]), "W_m": r3(big["W"]), "Ht_m": r3(big["Ht"]), "volume_m3": round(big["volume_m3"])},
        "domain_placement_by_delta": placed,
        "blockage_by_delta_high_heights": blockage,
        "uniform_1m_cells_if_no_coarsening": round(uniform_1m),
        "levels": levels,
        "memory_GB": "TBD by pilot (calibrate GB per million cells from P0/P1 peak memory)",
        "wall_time_per_100_iter": "TBD by pilot",
        "core_hours": "TBD by pilot",
        "storage": "TBD by pilot (expect .sim size to scale with cells; keep only final .sim + probe CSV)",
    }
    write_json("reports/resource_estimate.json", out)
    md = ["# Resource estimate (generated, design stage)", "",
          "H = %.1f m (%s)." % (H, mcfg["domain"]["H_rule"]),
          "Standard wind-aligned domain valid for any direction: **%.0f x %.0f x %.0f m** (L x W x H), volume %.3g m3." % (std["L"], std["W"], std["Ht"], std["volume_m3"]),
          "Worst blockage over 0-355 deg (height_high): %.2f %% at delta = %s deg (limit %.0f %%)." % (100 * std["worst_blockage"], std["worst_blockage_delta_deg"], 100 * mcfg["domain"]["blockage_max"]),
          "A uniform 1 m mesh of this box would need %.2e cells, so far-field coarsening is mandatory (this is NOT the planned mesh size)." % uniform_1m,
          "", "| level | volume cells (low-high) | near-wall layer cells | x transition | total range |", "|---|---|---|---|---|"]
    for lvl, L in levels.items():
        md.append("| %s | %.2fM - %.2fM | %.2fM - %.2fM | %s | **%.2fM - %.2fM** |" % (
            lvl, L["volume_cells"][0] / 1e6, L["volume_cells"][1] / 1e6, L["near_wall_layer_cells"][0] / 1e6,
            L["near_wall_layer_cells"][1] / 1e6, L["transition_factor"], L["total_cells_range"][0] / 1e6, L["total_cells_range"][1] / 1e6))
    md += ["", "Per-zone detail (M_medium):", "", "| zone | exclusive volume (m3) | dx (m) | N low | N high |", "|---|---|---|---|---|"]
    for e in levels["M_medium"]["zones"]:
        md.append("| %s | %.3g | %s | %.3g | %.3g |" % (e["id"], e["exclusive_volume_m3"], [round(x, 3) for x in e["dx_m"]], e["N_low"], e["N_high"]))
    md += ["", "Low bound = coarse end of every spacing range, fewest prism layers, x1.2; high bound = fine end, most layers, x1.6.",
           "Memory, wall time, core-hours and storage: **TBD by pilot** - no RANS run of this backend on this machine to calibrate against.", ""]
    write_text("reports/resource_estimate.md", "\n".join(md))
    return out, std


# ---------------------------------------------------------------- ABL tables
def build_abl(flow, z_top):
    a = flow["abl"]
    kw = dict(zref=a["zref_m"], z0=a["z0_m"], kappa=a["kappa"], Cmu=a["Cmu"])
    for U in [a["Uref_m_s"]] + a["Uref_checks_m_s"]:
        rows = [(r3(z), "%.6g" % Um, "%.6g" % k, "%.6g" % e)
                for z, _, _, _, Um, k, e in inlet_table(z_top, (1.0, 0.0, 0.0), U, **kw)]
        write_csv("cases/common/abl_profile_U%s.csv" % ("%g" % U).replace(".", "p"), ["z_m", "U_m_s", "k_m2_s2", "eps_m2_s3"], rows)
    us = u_star(a["Uref_m_s"], **{k: kw[k] for k in ("zref", "z0", "kappa")})
    chk = {"u_star": us, "k": profile(10, a["Uref_m_s"], **kw)[1], "eps_10m": profile(10, a["Uref_m_s"], **kw)[2],
           "U_1p5m": profile(1.5, a["Uref_m_s"], **kw)[0], "U_80m": profile(80, a["Uref_m_s"], **kw)[0],
           "U_zref_backsub": profile(a["zref_m"], a["Uref_m_s"], **kw)[0]}
    exp = a["expected_check_values"]
    chk_rows = {k: {"computed": round(v, 6), "task_book": exp.get(k), "ok": (abs(v - exp[k]) <= 5e-4 * max(1, abs(exp[k])) if k in exp else abs(v - a["Uref_m_s"]) < 1e-12)}
                for k, v in chk.items()}
    ks = {"Cs_0.5": ks_from_z0(a["z0_m"], 0.5), "Cs_1.0": ks_from_z0(a["z0_m"], 1.0)}
    write_json("reports/abl_selfcheck.json", {"checks": chk_rows, "ks_sandgrain_candidates_m_NOT_FOR_INPUT": ks,
                                              "note": "test values only, not a measured profile"})
    return chk_rows


# ---------------------------------------------------------------- cases
EXAMPLE_FILES = {"case.json", "case.properties", "inlet_local.csv", "README.txt"}


def foreign_files(d):
    """Files in an example case folder that build.py did not write (solver output etc.)."""
    return [f for f in os.listdir(d) if f not in EXAMPLE_FILES] if os.path.isdir(d) else []


def build_cases(site, cfg, flow, mcfg, std, variants):
    cases = expand(cfg)
    cols = ["case_id", "phase", "geometry_version", "geometry_key", "direction_type", "angle_deg", "dir_tag", "U10", "z0",
            "turbulence", "mesh_id", "domain_id", "trees", "status", "reuse_of", "purpose"]
    write_csv("cases/manifest.csv", cols, [[("NA" if c.get(k) is None else c.get(k, "")) for k in cols] for c in cases])
    write_json("cases/manifest.json", cases)
    pairs = check_pairs(site, cfg, cases)
    write_json("reports/ablation_check.json", pairs)
    md = ["# One-factor ablation check (generated)", "", "| pair | declared change | geometry diff | matched case pairs | setting differences | OK |", "|---|---|---|---|---|---|"]
    for p in pairs:
        g = p["geometry_diff"]
        gtxt = "; ".join("%s=%s" % (k, v) for k, v in g.items() if v)
        md.append("| %s | %s | %s | %d | %s | %s |" % (p["pair"], p["declared"], gtxt or "none", p["matched_case_pairs"],
                                                       p["setting_issues"] or "none", "PASS" if p["ok"] else "FAIL"))
    write_text("reports/ablation_check.md", "\n".join(md) + "\n")

    a = flow["abl"]
    for c in (c for c in cases if c["status"] == "example_input"):
        d = path("cases", c["case_id"])
        extra = foreign_files(d)
        if extra:
            SKIPPED.append("cases/%s left untouched (contains %s)" % (c["case_id"], extra))
            continue
        delta = c["angle_deg"]
        box = place_domain(variants["BASE"], delta, std)
        scale = mcfg["levels"][c["mesh_id"]]
        zones = [{"id": z["id"], "box": z["box"], "dx_m": [r3(x * scale) for x in z["dx_range"]]} for z in mcfg["zones"]]
        stl = "geometry/stl/G0_%s.stl" % c["geometry_key"] if variants[c["geometry_key"]] else None
        v = relative_to_local(delta)
        rows = [(r3(z), "%.6g" % ux, "%.6g" % uy, "%.6g" % uz, "%.6g" % k, "%.6g" % e)
                for z, ux, uy, uz, U, k, e in inlet_table(std["Ht"], v, c["U10"], zref=a["zref_m"], z0=c["z0"], kappa=a["kappa"], Cmu=a["Cmu"])]
        write_csv("cases/%s/inlet_local.csv" % c["case_id"], ["z_m", "Ux_m_s", "Uy_m_s", "Uz_m_s", "k_m2_s2", "eps_m2_s3"], rows)
        spec = {"TEMPLATE": "Example input generated by scripts/build.py. NOT meshed, NOT run. Backend macro: templates/starccm/BuildCase_TEMPLATE.java",
                "case": c, "geometry_stl": stl, "probes_xyz": "geometry/probes/probes_patches_xyz.csv",
                "inlet_table_local": "cases/%s/inlet_local.csv" % c["case_id"],
                "domain": box, "refinement_zones_local": zones,
                "near_wall": mcfg["near_wall"], "fluid": flow["fluid"], "abl": dict(a, z0_m=c["z0"]),
                "turbulence": "standard k-epsilon" if c["turbulence"] == "SKE" else "realizable k-epsilon",
                "boundaries": flow["boundaries"],
                "acceptance": "reports/checklist.md section P0/P1",
                "ground_roughness_note": load_json("config", "roughness.json")["known_conflict"]}
        write_json("cases/%s/case.json" % c["case_id"], spec)
        props = {"case_id": c["case_id"], "geometry_stl": stl or "", "inlet_csv": spec["inlet_table_local"],
                 "probes_csv": spec["probes_xyz"], "flow_heading_deg": box["flow_heading_local_deg"],
                 "domain_L": r3(box["L"]), "domain_W": r3(box["W"]), "domain_H": r3(box["Ht"]),
                 "rho": flow["fluid"]["rho_kg_m3"], "mu": flow["fluid"]["rho_kg_m3"] * flow["fluid"]["nu_m2_s"],
                 "U10": c["U10"], "z0": c["z0"], "turbulence": c["turbulence"],
                 "base_size": zones[-1]["dx_m"][0], "prism_layers": mcfg["near_wall"]["prism_layers_range"][0]}
        for i, (cx, cy) in enumerate(box["corners_local_xy"]):
            props["corner%d_x" % i], props["corner%d_y" % i] = cx, cy
        for z in zones:
            if z["box"]:
                props[z["id"] + "_box"] = ",".join("%g" % t for t in z["box"])
                props[z["id"] + "_dx"] = z["dx_m"][1]
        write_text("cases/%s/case.properties" % c["case_id"],
                   "# GENERATED by scripts/build.py - read by templates/starccm/BuildCase_TEMPLATE.java\n" +
                   "".join("%s=%s\n" % kv for kv in props.items()))
        write_text("cases/%s/README.txt" % c["case_id"],
                   "%s\nTEMPLATE / example input only. Not meshed, not run.\nPhase %s: %s\nStop rule: %s\n" % (
                       c["case_id"], c["phase"], c["purpose"],
                       [p for p in cfg["phases"] if p["phase"] == c["phase"]][0].get("stop_rule", "")))
    return cases, pairs


# ---------------------------------------------------------------- figures
def build_figures(site, cfg, std, variants):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib.patches import Polygon as MPoly, Rectangle
    except ImportError:
        SKIPPED.append("figures (matplotlib not available)")
        return
    meta = {"Software": None}
    hmax = max(b["h"] for b in site["buildings"])
    cmap = plt.get_cmap("viridis")

    fig, ax = plt.subplots(figsize=(11, 9), dpi=120)
    for b in site["buildings"]:
        poly = clean_ring(b["xy"])
        ax.add_patch(MPoly(poly, closed=True, fc=cmap(b["h"] / hmax), ec="k", lw=1.2, alpha=0.85))
        cx = sum(p[0] for p in poly) / len(poly)
        cy = sum(p[1] for p in poly) / len(poly)
        ax.text(cx, cy, "%s\nh=%g m" % (b["id"], b["h"]), ha="center", va="center", fontsize=9,
                color="w" if b["h"] / hmax < 0.6 else "k", weight="bold")
    for i, ((x0, y0), (x1, y1)) in enumerate(site["arrow_segments_xy"]):
        ax.annotate("", xy=(x1, y1), xytext=(x0, y0), arrowprops=dict(arrowstyle="-|>", color="red", lw=2.2, mutation_scale=18))
        ax.text(x0, y0 + 4, "observer arrow %s" % ("upper" if i == 0 else "lower"), color="red", fontsize=8)
    yc = load_json("config", "site_meta.json")["road_centreline_y_m"]
    ax.axhline(yc, color="0.4", ls="--", lw=1)
    ax.text(-115, yc + 2, "road centreline y = %g m (approx.)" % yc, fontsize=8, color="0.3")
    colors = {"L_front": "tab:red", "O_across": "tab:blue", "F_edge": "tab:cyan", "F_centre": "tab:green", "L_back": "tab:orange"}
    for pid, r in site["patches_xy_minmax"].items():
        ax.add_patch(Rectangle((r[0], r[2]), r[1] - r[0], r[3] - r[2], fc=colors.get(pid, "m"), ec="k", alpha=0.45, lw=0.8))
        ax.text(r[1] + 1.5, (r[2] + r[3]) / 2, pid, fontsize=8, va="center", color=colors.get(pid, "m"), weight="bold")
    for x in load_json("config", "probes.json")["sections"]["x_m"]:
        ax.plot([x, x], [-60, 185], color="0.5", lw=0.6, ls=":")
    ax.annotate("", xy=(-100, -120), xytext=(-120, -120), arrowprops=dict(arrowstyle="->", lw=1.5))
    ax.annotate("", xy=(-120, -100), xytext=(-120, -120), arrowprops=dict(arrowstyle="->", lw=1.5))
    ax.text(-98, -122, "+x (along road)", fontsize=8)
    ax.text(-128, -97, "+y (to field)", fontsize=8)
    ax.plot([100, 150], [-125, -125], color="k", lw=3)
    ax.text(125, -122, "50 m", ha="center", fontsize=8)
    ax.plot(0, 0, "k+", ms=10)
    ax.annotate("origin (px 911,627)", xy=(0, 0), xytext=(-75, -45), fontsize=7,
                arrowprops=dict(arrowstyle="-", lw=0.6, color="0.3"))
    ax.set_xlim(-130, 185)
    ax.set_ylim(-130, 195)
    ax.set_aspect("equal")
    ax.grid(alpha=0.25)
    ax.set_xlabel("x local (m)")
    ax.set_ylabel("y local (m)")
    ax.set_title("G0 concept model (NOT survey data) - local frame, true north NOT calibrated (no north arrow)\n"
                 "colour = building height; patches at z = %s m" % site["heights_agl_m"], fontsize=10)
    fig.tight_layout()
    p = path("geometry", "g0_preview.png")
    fig.savefig(p, metadata=meta)
    plt.close(fig)
    WRITTEN.append(rel(p))

    deltas = load_json("config", "flow.json")["direction"]["screening_delta_deg"]
    fig, axs = plt.subplots(2, 3, figsize=(15, 9.5), dpi=100)
    for ax, d in zip(axs.flat, deltas):
        box = place_domain(variants["BASE"], d, std)
        cx = [c[0] for c in box["corners_local_xy"]] + [box["corners_local_xy"][0][0]]
        cy = [c[1] for c in box["corners_local_xy"]] + [box["corners_local_xy"][0][1]]
        ax.plot(cx, cy, "k-", lw=1)
        ax.plot(cx[:1] + cx[3:4], cy[:1] + cy[3:4], color="tab:green", lw=4, label="inlet")
        for b in site["buildings"]:
            ax.add_patch(MPoly(clean_ring(b["xy"]), closed=True, fc=cmap(b["h"] / hmax), ec="k", lw=0.5))
        v = relative_to_local(d)
        for off in (-300, 0, 300):
            sx, sy = from_wind_frame(box["s"][0] + 20, off, v)
            ax.annotate("", xy=(sx + 350 * v[0], sy + 350 * v[1]), xytext=(sx, sy),
                        arrowprops=dict(arrowstyle="-|>", color="tab:blue", lw=2))
        ax.set_aspect("equal")
        ax.set_title("delta = %+d deg (%s)  flow vector (%.3f, %.3f)" % (d, "REL_%s%03d" % ("m" if d < 0 else "p", abs(d)), v[0], v[1]), fontsize=9)
        ax.grid(alpha=0.2)
        ax.tick_params(labelsize=7)
    axs.flat[0].legend(fontsize=8, loc="lower left")
    fig.suptitle("Screening inflow directions in the LOCAL frame (delta = theta - beta, beta uncalibrated); domain %.0f x %.0f m rotates with the wind" % (std["L"], std["W"]), fontsize=11)
    fig.tight_layout()
    p = path("geometry", "g0_directions.png")
    fig.savefig(p, metadata=meta)
    plt.close(fig)
    WRITTEN.append(rel(p))

    png = path("input", "raw", "site.png")
    if os.path.exists(png):
        img = plt.imread(png)
        if (img.shape[1], img.shape[0]) != IMAGE_SIZE_PX:
            SKIPPED.append("overlay (site.png is %sx%s, transform valid only for %sx%s)" % (img.shape[1], img.shape[0], *IMAGE_SIZE_PX))
            return
        fig, ax = plt.subplots(figsize=(19.14, 9.52), dpi=100)
        ax.imshow(img)
        for b in site["buildings"]:
            uv = [local_to_px(x, y) for x, y in clean_ring(b["xy"])]
            ax.add_patch(MPoly(uv, closed=True, fill=False, ec="yellow", lw=2))
            ax.text(*uv[0], b["id"], color="yellow", fontsize=10, weight="bold")
        for pid, r in site["patches_xy_minmax"].items():
            uv = [local_to_px(x, y) for x, y in rect_polygon(r)]
            ax.add_patch(MPoly(uv, closed=True, fill=False, ec="cyan", lw=1.5))
        ax.axis("off")
        p = path("geometry", "g0_overlay_on_site.png")
        fig.savefig(p, metadata=meta, bbox_inches="tight")
        plt.close(fig)
        WRITTEN.append(rel(p))
    else:
        SKIPPED.append("overlay on screenshot (input/raw/site.png absent; site.webp cannot be decoded by the bundled Pillow)")


# ---------------------------------------------------------------- main
def main():
    site = load_site(path("config", "site_g0.json"))
    meta = load_json("config", "site_meta.json")
    cfg = load_json("config", "cases.json")
    flow = load_json("config", "flow.json")
    mcfg = load_json("config", "mesh.json")
    overrides = load_json("config", "overrides.json")["overrides"]
    if overrides:
        print("NOTE: config/overrides.json has %d entries - they are recorded, apply them in the base files deliberately." % len(overrides))

    build_sources()
    rep, variants = build_geometry(site, meta, cfg)
    summary = build_probes(site, cfg, variants)
    res, std = build_resources(site, meta, variants, mcfg)
    abl = build_abl(flow, std["Ht"])
    cases, pairs = build_cases(site, cfg, flow, mcfg, std, variants)
    build_figures(site, cfg, std, variants)

    files = sorted(set(WRITTEN))
    write_json("reports/build_manifest.json", {"files": {f: sha256(path(*f.split("/"))) for f in files}})
    try:
        import numpy
        npv = numpy.__version__
    except ImportError:
        npv = None
    try:
        import matplotlib
        mpv = matplotlib.__version__
    except ImportError:
        mpv = None
    log = {"built_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "python": sys.version.split()[0], "python_executable": sys.executable, "platform": platform.platform(),
           "numpy": npv, "matplotlib": mpv, "git_commit": "none (project is not a git repository)",
           "geometry_ok": rep["ok"], "ablation_ok": all(p["ok"] for p in pairs),
           "abl_selfcheck_ok": all(v["ok"] for v in abl.values()),
           "n_cases_manifest": len(cases), "files_written": len(files), "skipped": SKIPPED,
           "solver_launches": 0, "jobs_submitted": 0, "licenses_used": 0}
    write_json("reports/build_log.json", log)
    print(json.dumps(log, indent=2, ensure_ascii=False))
    return 0 if (rep["ok"] and log["ablation_ok"] and log["abl_selfcheck_ok"]) else 1


if __name__ == "__main__":
    sys.exit(main())
