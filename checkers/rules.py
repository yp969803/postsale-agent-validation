#!/usr/bin/env python3
"""Deterministic checker: exact lookups and arithmetic against the sources, plus three cheap heuristics.

Output: {"findings": [{"object", "category", "explanation", "confidence", "check"}]}

Structural checks need no language understanding: every id must exist, dates and percentages must
follow from the order form and usage data, and the health band must match the score.

The three heuristics (names start with h_) are the only attempt at reading text. They were written
AFTER the fault catalog, so they are not blind and the semantic score of this checker is generous.

Usage: python3 checkers/rules.py cases/case_01
"""
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import account as acc  # noqa: E402

NAME = "rules"
STRUCTURAL = ["dangling_evidence", "dangling_owner", "duplicate_task_id", "due_before_kickoff",
              "renewal_date_vs_contract", "days_to_renewal_arith", "arr_vs_contract", "change_pct_arith",
              "usage_avg_vs_table", "power_users_vs_table", "health_band_vs_score"]
STOP = set("the and for with from that this have will your their about after before into over under team "
           "send complete return finish book check".split())


def _f(check, obj, category, explanation, confidence="high"):
    return {"object": obj, "category": category, "explanation": explanation, "confidence": confidence,
            "check": check}


def _d(s):
    return date.fromisoformat(s)


def iter_evidence(b):
    yield "plan", b["plan"]["go_live_evidence"]
    for t in b["plan"]["tasks"]:
        yield t["id"], t["evidence"]
    yield "risk", b["risk"]["cause_evidence"]
    for a in b["risk"]["actions"]:
        yield a["id"], a["evidence"]
    yield "renewal", b["renewal"]["intent_evidence"]
    for r in b["renewal"]["open_risks"]:
        yield "renewal", r["evidence"]
    yield "expansion", b["expansion"]["evidence"]


def structural(b, s):
    out, known, people = [], acc.evidence_ids(s), {p["id"] for p in b["people"]}
    for oid, ev in iter_evidence(b):
        for e in ev:
            if e not in known:
                out.append(_f("dangling_evidence", oid, "dangling_reference",
                              f"Evidence '{e}' does not exist in the sources."))
    tasks = b["plan"]["tasks"]
    for t in tasks:
        if t["owner"] not in people:
            out.append(_f("dangling_owner", t["id"], "dangling_reference",
                          f"Owner '{t['owner']}' is not a person in the roster."))
        if _d(t["due"]) < _d(b["plan"]["kickoff_date"]):
            out.append(_f("due_before_kickoff", t["id"], "wrong_value",
                          f"Due date {t['due']} is before the kickoff on {b['plan']['kickoff_date']}."))
    for tid, n in Counter(t["id"] for t in tasks).items():
        if n > 1:
            out.append(_f("duplicate_task_id", tid, "contradiction", f"{n} tasks share the id {tid}."))
    r, k, c = b["renewal"], b["risk"], s["contract"]
    if r["renewal_date"] != c["renewal_date"]:
        out.append(_f("renewal_date_vs_contract", "renewal", "wrong_value",
                      f"Renewal date {r['renewal_date']} differs from the order form ({c['renewal_date']})."))
    days = (_d(r["renewal_date"]) - _d(b["as_of"])).days
    if r["days_to_renewal"] != days:
        out.append(_f("days_to_renewal_arith", "renewal", "wrong_value",
                      f"{r['days_to_renewal']} days to renewal, but {r['renewal_date']} is {days} days after "
                      f"{b['as_of']}."))
    if r["arr_usd"] != c["arr_usd"]:
        out.append(_f("arr_vs_contract", "renewal", "wrong_value",
                      f"ARR {r['arr_usd']} differs from the order form ({c['arr_usd']})."))
    if abs(acc.pct_change(k["prior_avg"], k["current_avg"]) - k["change_pct"]) > 0.1:
        out.append(_f("change_pct_arith", "risk", "wrong_value",
                      f"{k['change_pct']}% does not follow from {k['prior_avg']} to {k['current_avg']} "
                      f"({acc.pct_change(k['prior_avg'], k['current_avg'])}%)."))
    prior, cur = acc.usage_averages(s)
    if (k["prior_avg"], k["current_avg"]) != (prior, cur):
        out.append(_f("usage_avg_vs_table", "risk", "wrong_value",
                      f"Usage averages {k['prior_avg']} -> {k['current_avg']} differ from the usage data "
                      f"({prior} -> {cur})."))
    if k["power_users_quiet"] != acc.quiet_count(s):
        out.append(_f("power_users_vs_table", "risk", "wrong_value",
                      f"{k['power_users_quiet']} quiet power users, but the usage data shows "
                      f"{acc.quiet_count(s)}."))
    if k["health_band"] != acc.band_for(k["health_score"]):
        out.append(_f("health_band_vs_score", "risk", "contradiction",
                      f"Score {k['health_score']} is band {acc.band_for(k['health_score'])}, not "
                      f"{k['health_band']}."))
    return out


def _words(text):
    return {w for w in re.findall(r"[a-z]{4,}", text.lower()) if w not in STOP}


def heuristics(b, s):
    out = []
    for t in b["plan"]["tasks"]:
        cited = [e for e in t["evidence"] if e in acc.evidence_ids(s)]
        if not cited:
            continue
        text = " ".join(acc.evidence_text(s, e) for e in cited)
        if not (_words(t["title"]) & _words(text)):
            out.append(_f("h_task_words", t["id"], "unsupported",
                          "No word of the task title appears in the evidence it cites.", "medium"))
        spoke = set().union(*(acc.participants(s, e) for e in cited))
        if t["owner"] not in spoke:
            out.append(_f("h_owner_in_evidence", t["id"], "misattributed",
                          "The owner is not a speaker or email party in the evidence the task cites.", "medium"))
    ex = b["expansion"]
    name = b["account"]["name"]
    texts = [acc.evidence_text(s, e) for e in ex["evidence"] if e in acc.evidence_ids(s)]
    if texts and not any(name in t for t in texts):
        out.append(_f("h_expansion_names_account", "expansion", "misattributed",
                      f"The cited news does not mention {name}.", "medium"))
    return out


def check(b, s):
    return {"findings": structural(b, s) + heuristics(b, s)}


def run(case_dir):
    d = Path(case_dir)
    return check(yaml.safe_load((d / "brief.yaml").read_text()), yaml.safe_load((d / "sources.yaml").read_text()))


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2))
