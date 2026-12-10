#!/usr/bin/env python3
"""Score every checker that has findings and write results/results.md.

Scoring is done by score.py.

Tables: (1) headline per checker, (2) detection by fault kind and category, (3) detection per mistake type.
Usage: python3 make_results.py [--k 3]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))
import score as base                       # noqa: E402

CHECKERS = ["rules", "llm_brief_only", "llm_with_sources"]


def pct(n, d):
    return "n/a" if not d else f"{100 * n / d:.0f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=3)
    a = ap.parse_args()
    gt = json.loads((ROOT / "cases" / "ground_truth.json").read_text())["cases"]
    ids = sorted(gt)
    fdir = ROOT / "results" / "findings"
    have = [c for c in CHECKERS if (fdir / c).exists()]
    scored = {c: base.score_checker(gt, base.load_runs(fdir, c, ids, a.k), a.k, ids) for c in have}
    runs = {c: base.load_runs(fdir, c, ids, a.k) for c in have}

    L = ["# Results", "", f"{len(ids)} cases, k={a.k} runs each. Detection = a finding names the object the "
         "planted mistake is on.", "", "## 1. Headline", "",
         "| Checker | Mistakes found | Semantic | Structural | False alarms on clean accounts |",
         "|---|---|---|---|---|"]
    for c in have:
        s = scored[c]
        g = s["groups"]
        ctl = s["controls"]
        o = s["overall"]
        sem, st = g.get("kind=semantic"), g.get("kind=structural")
        L.append(f"| {c} | {pct(o['obj'], o['runs'])} | {pct(sem['obj'], sem['runs']) if sem else 'n/a'} | "
                 f"{pct(st['obj'], st['runs']) if st else 'n/a'} | {ctl['findings']} in {ctl['runs']} runs |")
    L += ["", "## 2. By mistake category", "", "| Category | " + " | ".join(have) + " |",
          "|---|" + "---|" * len(have)]
    cats = sorted({k.split("=", 1)[1] for c in have for k in scored[c]["groups"] if k.startswith("category=")})
    for cat in cats:
        row = []
        for c in have:
            a_ = scored[c]["groups"].get(f"category={cat}")
            row.append(pct(a_["obj"], a_["runs"]) if a_ else "n/a")
        L.append(f"| {cat} | " + " | ".join(row) + " |")

    L += ["", "## 3. Per mistake type (single-mistake cases)", "",
          "| Mistake | Kind | " + " | ".join(have) + " |", "|---|---|" + "---|" * len(have)]
    singles = sorted(((cid, g["faults"][0]) for cid, g in gt.items() if g["type"] == "single"),
                     key=lambda x: x[1]["id"])
    for cid, fault in singles:
        row = []
        for c in have:
            rs = [r for r in runs[c].get(cid, []) if not r.get("invalid")]
            row.append(pct(sum(base._hit(base._usable(r, "low"), fault, False) for r in rs), len(rs)))
        L.append(f"| {fault['id']} {fault['name']} | {fault['kind']} | " + " | ".join(row) + " |")
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "results.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
