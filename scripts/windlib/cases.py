"""Case-matrix expansion and one-factor-at-a-time checks (task book 6.1)."""
from .geometry import resolve_buildings
from .transforms import relative_case_tag

MESH_TAG = {"M_coarse": "Mc", "M_medium": "Mm", "M_fine": "Mf"}
# keys allowed to differ between the two members of an ablation pair
PAIR_EXEMPT = {"case_id", "phase", "geometry_key", "purpose", "status", "trees", "reuse_of"}
REUSE_EXEMPT = {"case_id", "phase", "purpose", "status", "id_suffix", "reuse_of"}


def direction_fields(d):
    """Numeric relative angle -> tag; 'DIR_A' style placeholders stay symbolic."""
    if isinstance(d, (int, float)):
        return {"direction_type": "relative", "angle_deg": float(d), "dir_tag": relative_case_tag(d)}
    return {"direction_type": "relative_TBD", "angle_deg": None, "dir_tag": d.replace("+", "p").replace("-", "m")}


def make_case(cfg, phase, variant_key, direction, overrides=None, tag=None, status=None):
    c = dict(cfg["defaults"])
    c.update(overrides or {})
    v = cfg["variants"][variant_key]
    c.update(direction_fields(direction))
    c.update({"phase": phase["phase"], "geometry_version": cfg["geometry_version"],
              "geometry_key": variant_key, "trees": bool(v.get("trees", False)),
              "purpose": v.get("purpose", ""),
              "status": "deferred" if variant_key == "TREE" else (status or phase["status"])})
    u = ("%g" % c["U10"]).replace(".", "p")
    parts = [phase["phase"], variant_key, c["dir_tag"], "U" + u, MESH_TAG.get(c["mesh_id"], c["mesh_id"])]
    if c["turbulence"] != cfg["defaults"]["turbulence"]:
        parts.append(c["turbulence"])
    if c["z0"] != cfg["defaults"]["z0"]:
        parts.append("z0" + ("%g" % c["z0"]).replace(".", "p"))
    if c["domain_id"] != cfg["defaults"]["domain_id"]:
        parts.append(c["domain_id"])
    if tag:
        parts.append(tag)
    c["case_id"] = "_".join(parts)
    c["id_suffix"] = "_".join(parts[2:])   # everything except phase and variant
    return c


def expand(cfg):
    cases = []
    for ph in cfg["phases"]:
        if "checks" in ph:
            for chk in ph["checks"]:
                for v in chk["variants"]:
                    for d in chk["directions"]:
                        cases.append(make_case(cfg, ph, v, d, chk.get("set"), tag=chk["tag"]))
        else:
            for v in ph["variants"]:
                for d in ph["directions"]:
                    cases.append(make_case(cfg, ph, v, d, {"mesh_id": ph["mesh_id"]}))
    ids = [c["case_id"] for c in cases]
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        raise ValueError("duplicate case ids: %s" % dup)
    # physically identical runs (e.g. P2 delta=0 == P1 pilot) are reused, not re-run
    seen = {}
    for c in cases:
        key = tuple(sorted((k, repr(v)) for k, v in c.items() if k not in REUSE_EXEMPT))
        if key in seen:
            c["reuse_of"] = seen[key]
        else:
            seen[key] = c["case_id"]
    return cases


def geometry_diff(site, cfg, key_a, key_b):
    """Describe how variant b differs from variant a (removed ids, height changes, trees)."""
    A = {b["id"]: b for b in resolve_buildings(site, cfg["variants"][key_a])}
    B = {b["id"]: b for b in resolve_buildings(site, cfg["variants"][key_b])}
    removed = sorted(set(A) - set(B))
    added = sorted(set(B) - set(A))
    height = sorted(i for i in set(A) & set(B) if float(A[i]["h"]) != float(B[i]["h"]))
    footprint = sorted(i for i in set(A) & set(B) if A[i]["xy"] != B[i]["xy"])
    trees = bool(cfg["variants"][key_a].get("trees")) != bool(cfg["variants"][key_b].get("trees"))
    return {"removed": removed, "added": added, "height_changed": height,
            "footprint_changed": footprint, "trees_changed": trees}


def expected_diff(site, expect):
    """Turn a pair's declared change ("expect" in cases.json, written independently
    of the variant definition) into the diff it must produce."""
    ids_in = lambda groups, ids: sorted(b["id"] for b in site["buildings"]
                                        if b["group"] in groups or b["id"] in ids)
    if expect.get("remove_all"):
        rem = sorted(b["id"] for b in site["buildings"])
    else:
        rem = ids_in(expect.get("removed_groups", []), expect.get("removed_ids", []))
    hc = ids_in(expect.get("height_groups", []), expect.get("height_ids", []))
    return {"removed": rem, "added": [], "height_changed": hc, "footprint_changed": [],
            "trees_changed": bool(expect.get("trees"))}


def check_pairs(site, cfg, cases):
    """For every ablation pair: (1) solver/physics settings identical for matching
    direction+phase, (2) geometry differs exactly as declared."""
    report = []
    for p in cfg["ablation_pairs"]:
        gd = geometry_diff(site, cfg, p["base"], p["other"])
        ed = expected_diff(site, p["expect"])
        geo_ok = gd == ed
        setting_issues = []
        n_pairs = 0
        for o in (c for c in cases if c["geometry_key"] == p["other"] and not c.get("reuse_of")):
            # the BASE partner may live in an earlier phase (e.g. P4 compares with P3 BASE)
            bases = [c for c in cases if c["geometry_key"] == p["base"]
                     and c["id_suffix"] == o["id_suffix"] and not c.get("reuse_of")]
            for b in bases:
                n_pairs += 1
                diff = sorted(k for k in set(b) | set(o) if k not in PAIR_EXEMPT and b.get(k) != o.get(k))
                if diff:
                    setting_issues.append({"base": b["case_id"], "other": o["case_id"], "differs_in": diff})
        report.append({"pair": "%s vs %s" % (p["base"], p["other"]), "declared": p["declared_change"],
                       "geometry_diff": gd, "geometry_ok": geo_ok, "matched_case_pairs": n_pairs,
                       "setting_issues": setting_issues, "ok": geo_ok and not setting_issues})
    return report
