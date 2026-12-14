"""Read-only verification entry point. Writes nothing.

  1. runs the unit tests in tests/
  2. re-runs the G0 geometry checks and the ablation check in memory
  3. compares every generated file with reports/build_manifest.json (sha256)
  4. checks the PREPARE_ONLY invariants (no results/, no .sim, no solver logs,
     job templates still contain their guards)

Usage:  <python> scripts/verify.py        exit code 0 = all checks passed
"""
import hashlib
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from windlib import ROOT, path                      # noqa: E402
from windlib.geometry import load_site, check_site  # noqa: E402
from windlib.cases import expand, check_pairs       # noqa: E402


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        # build.py writes LF. Windows Git may check these text artifacts out
        # with CRLF. Compare their build representation, never alter binaries.
        if p.endswith((".csv", ".md", ".json", ".properties", ".txt", ".stl")):
            return hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    results = []

    def record(name, ok, detail=""):
        results.append((name, ok, detail))
        print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" - " + detail) if detail else ""))

    suite = unittest.defaultTestLoader.discover(path("tests"), top_level_dir=path("tests"))
    sys.path.insert(0, path("tests"))
    res = unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(suite)
    record("unit tests", res.wasSuccessful(), "%d run, %d failures, %d errors" % (res.testsRun, len(res.failures), len(res.errors)))

    site = load_site(path("config", "site_g0.json"))
    rep = check_site(site)
    record("G0 geometry checks", rep["ok"], "; ".join(rep["errors"]))
    with open(path("config", "cases.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    pairs = check_pairs(site, cfg, expand(cfg))
    record("one-factor ablation pairs", all(p["ok"] for p in pairs),
           ", ".join(p["pair"] for p in pairs if not p["ok"]))

    man_p = path("reports", "build_manifest.json")
    if not os.path.exists(man_p):
        record("build manifest present", False, "run scripts/build.py first")
    else:
        with open(man_p, encoding="utf-8") as f:
            man = json.load(f)["files"]
        missing = [k for k in man if not os.path.exists(path(*k.split("/")))]
        changed = [k for k in man if k not in missing and sha256(path(*k.split("/"))) != man[k]]
        record("generated files match manifest", not missing and not changed,
               "missing=%s changed=%s" % (missing, changed) if (missing or changed) else "%d files" % len(man))

    raw = path("input", "raw")
    record("raw inputs present", all(os.path.exists(os.path.join(raw, n)) for n in ("site.webp", "Jiujiang_Wind_CFD_taskbook_v1.0.md")))

    bad = []
    for dp, dn, fn in os.walk(ROOT):
        for n in fn:
            if n.lower().endswith((".sim", ".sim~")) or n.startswith("starccm_") and n.endswith(".log"):
                bad.append(os.path.relpath(os.path.join(dp, n), ROOT))
    record("no solver files (.sim / solver logs) in project", not bad, ", ".join(bad))
    record("no results/ directory created by preparation", not os.path.exists(path("results")))

    slm = open(path("jobs", "setonix_starccm_TEMPLATE.slm"), encoding="utf-8").read()
    ps1 = open(path("jobs", "local_starccm_TEMPLATE.ps1"), encoding="utf-8").read()
    java = open(path("templates", "starccm", "BuildCase_TEMPLATE.java"), encoding="utf-8").read()
    record("job templates keep their guards",
           "WIND_RUN_APPROVED" in slm and "__ACCOUNT__" in slm and "WIND_RUN_APPROVED" in ps1 and "__STARCCM_EXE__" in ps1)
    record("macro template never meshes or runs",
           "WIND_ALLOW_BUILD" in java and ".run()" not in java and "executeAll" not in java and "step(" not in java)

    ok = all(r[1] for r in results)
    print("\nVERIFY %s (%d/%d checks passed). Files written: 0." % ("OK" if ok else "FAILED", sum(r[1] for r in results), len(results)))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
