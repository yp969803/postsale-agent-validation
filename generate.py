#!/usr/bin/env python3
"""Build benchmark cases: a fresh synthetic account per case, with planted mistakes in the brief.

Writes   cases/case_XX/brief.yaml    the agent's brief (what a checker reviews; no labels)
         cases/case_XX/sources.yaml  what really happened (identical to the clean account's sources)
         cases/ground_truth.json     answer key (never shown to any checker)
         cases/split.json            development / held-out split

Case types: single (one per catalog fault), multi (2-4 faults on different objects), control (no fault).
Case numbers are shuffled so the number does not reveal the type. Every case is verified before writing:
only the objects the faults touch differ from the clean brief, the sources are untouched, and
checkers/rules.py fires exactly the structural checks the faults declare (controls: nothing at all).

Usage: python3 generate.py [--seed 42] [--out cases]
"""
import argparse
import copy
import hashlib
import json
import random
import shutil
from pathlib import Path

import yaml

import account
import faults
from checkers import rules

ROOT = Path(__file__).parent
DEFAULT_SEED = 42
N_MULTI_PER_SIZE = 4
N_CONTROLS = 10
HELD_OUT = {"single_structural": 2, "single_semantic": 4, "multi": 3, "control": 3}
HEADER = "# Synthetic account brief (fictional company, people and numbers)\n"
SRC_HEADER = "# Sources for a synthetic account (fictional company, people and numbers)\n"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def changed_ids(a, b):
    ma, mb = account.object_map(a), account.object_map(b)
    return {k for k in set(ma) | set(mb) if ma.get(k) != mb.get(k)}


def verify(clean_brief, brief, sources, clean_sources, flist, results):
    problems = []
    if sources != clean_sources:
        problems.append("sources differ from the clean account")
    expected_changed = set().union(*(set(r["changed"]) for r in results.values())) if flist else set()
    diff = changed_ids(clean_brief, brief)
    if diff != expected_changed:
        problems.append(f"changed objects {sorted(diff)} != expected {sorted(expected_changed)}")
    fired = {x["check"] for x in rules.structural(brief, sources)}
    expected = {c for f in flist for c in f["rule_checks"]}
    if fired != expected:
        problems.append(f"structural checks fired {sorted(fired)}, expected {sorted(expected)}")
    if not flist and rules.check(brief, sources)["findings"]:
        problems.append("rules checker flags a clean control")
    targets = [t for r in results.values() for t in r["targets"]]
    if len(targets) != len(set(targets)):
        problems.append(f"faults share targets: {sorted(targets)}")
    return problems


def pick_multi_sets(rng, base_seed):
    catalog = faults.CATALOG
    seen, sets = set(), []
    for size in (2, 3, 4):
        made = 0
        while made < N_MULTI_PER_SIZE:
            flist = sorted(rng.sample(catalog, size), key=lambda f: f["id"])
            key = tuple(f["id"] for f in flist)
            if key in seen:
                continue
            brief, src, facts = account.make_account(base_seed + len(seen))
            try:
                b, res = faults.apply_faults(brief, src, facts, flist, base_seed)
            except (ValueError, StopIteration, IndexError):
                continue
            if verify(brief, b, src, src, flist, res):
                continue
            seen.add(key)
            sets.append(flist)
            made += 1
    return sets


def build_cases(seed=DEFAULT_SEED):
    rng = random.Random(seed)
    specs = [("single", [f]) for f in faults.CATALOG]
    specs += [("multi", fl) for fl in pick_multi_sets(rng, seed * 100_000)]
    specs += [("control", []) for _ in range(N_CONTROLS)]
    rng.shuffle(specs)
    cases = {}
    for n, (ctype, flist) in enumerate(specs, start=1):
        cid = f"case_{n:02d}"
        acct_seed = seed * 1000 + n
        clean, src, facts = account.make_account(acct_seed)
        brief, res = faults.apply_faults(clean, src, facts, flist, acct_seed + 500)
        problems = verify(clean, brief, src, copy.deepcopy(src), flist, res)
        if problems:
            raise RuntimeError(f"{cid} ({ctype}) failed verification: {problems}")
        cases[cid] = {"type": ctype, "brief": brief, "sources": src, "faults": flist, "results": res}
    return cases


def make_split(cases, seed=DEFAULT_SEED):
    rng = random.Random(seed + 1)

    def group(pred):
        return sorted(c for c, v in cases.items() if pred(v))

    strata = {
        "single_structural": group(lambda v: v["type"] == "single" and v["faults"][0]["kind"] == "structural"),
        "single_semantic": group(lambda v: v["type"] == "single" and v["faults"][0]["kind"] == "semantic"),
        "multi": group(lambda v: v["type"] == "multi"),
        "control": group(lambda v: v["type"] == "control"),
    }
    held = sorted(c for k, n in HELD_OUT.items() for c in rng.sample(strata[k], n))
    return {"seed": seed, "held_out_per_stratum": HELD_OUT, "development": sorted(set(cases) - set(held)),
            "held_out": held}


def ground_truth(cases, split, seed):
    held = set(split["held_out"])
    out = {}
    for cid, c in cases.items():
        out[cid] = {
            "type": c["type"], "split": "held_out" if cid in held else "development",
            "faults": [{"id": f["id"], "name": f["name"], "category": f["category"], "kind": f["kind"],
                        "severity": f["severity"], "subtle": f["subtle"], "targets": c["results"][f["id"]]["targets"]}
                       for f in c["faults"]],
            "expected_rule_checks": sorted({x for f in c["faults"] for x in f["rule_checks"]}),
        }
    return {"meta": {"seed": seed, "n_cases": len(out),
                     "note": "Synthetic accounts. Answer key: never include in any checker input."}, "cases": out}


def write_all(out_dir, seed=DEFAULT_SEED):
    out = Path(out_dir)
    cases = build_cases(seed)
    split = make_split(cases, seed)
    if out.exists():
        for p in out.glob("case_*"):
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    for cid, c in cases.items():
        d = out / cid
        d.mkdir(parents=True, exist_ok=True)
        (d / "brief.yaml").write_text(HEADER + yaml.safe_dump(c["brief"], sort_keys=False, width=100))
        (d / "sources.yaml").write_text(SRC_HEADER + yaml.safe_dump(c["sources"], sort_keys=False, width=100))
    (out / "ground_truth.json").write_text(json.dumps(ground_truth(cases, split, seed), indent=2) + "\n")
    (out / "split.json").write_text(json.dumps(split, indent=2) + "\n")
    return cases, split


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--out", default=str(ROOT / "cases"))
    a = ap.parse_args()
    cases, split = write_all(a.out, a.seed)
    types = {}
    for c in cases.values():
        types[c["type"]] = types.get(c["type"], 0) + 1
    print(f"wrote {len(cases)} cases to {a.out}: {types}")
    print(f"development {len(split['development'])}, held out {len(split['held_out'])}")


if __name__ == "__main__":
    main()
