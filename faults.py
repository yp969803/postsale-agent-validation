"""Catalog of planted mistakes. Each fault edits the brief only and returns what it touched.

kind       structural: provable by lookup or arithmetic against the brief and sources.
           semantic:   needs reading what people said or wrote.
category   what sort of mistake it is (the label a checker is asked to give).
rule_checks  the exact checks in checkers/rules.py that must fire on this fault (and no others).
targets    object ids a finding must name to count as a detection.
"""
import random
from dataclasses import dataclass, field
from datetime import date, timedelta

import account as acc


@dataclass
class Ctx:
    sources: dict
    facts: dict
    rng: random.Random
    used: set = field(default_factory=set)


def _tasks(b):
    return b["plan"]["tasks"]


def _pick_task(b, ctx):
    return ctx.rng.choice([t for t in _tasks(b) if t["id"] not in ctx.used])


def _res(targets, changed=None):
    return {"targets": list(targets), "changed": list(changed if changed is not None else targets)}


def _d(s):
    return date.fromisoformat(s)


# ---------------------------------------------------------------- structural
def s01_dangling_evidence(b, ctx):
    t = _pick_task(b, ctx)
    t["evidence"][0] = f"u{ctx.rng.randint(40, 99)}"
    return _res([t["id"]])


def s02_dangling_owner(b, ctx):
    t = _pick_task(b, ctx)
    t["owner"] = f"p{ctx.rng.randint(11, 19)}"
    return _res([t["id"]])


def s03_due_before_kickoff(b, ctx):
    t = _pick_task(b, ctx)
    t["due"] = (_d(b["plan"]["kickoff_date"]) - timedelta(days=ctx.rng.randint(1, 5))).isoformat()
    return _res([t["id"]])


def s04_renewal_date_wrong(b, ctx):
    r = b["renewal"]
    new = _d(r["renewal_date"]) + timedelta(days=ctx.rng.choice([-1, 1]) * ctx.rng.randint(15, 45))
    r["renewal_date"] = new.isoformat()
    r["days_to_renewal"] = (new - _d(b["as_of"])).days        # kept consistent: only the order form shows it
    return _res(["renewal"])


def s05_days_to_renewal_wrong(b, ctx):
    b["renewal"]["days_to_renewal"] += ctx.rng.choice([-1, 1]) * ctx.rng.randint(10, 40)
    return _res(["renewal"])


def s06_arr_wrong(b, ctx):
    r = b["renewal"]
    r["arr_usd"] = round(r["arr_usd"] * ctx.rng.choice([0.85, 1.15, 1.2]) / 1000) * 1000
    return _res(["renewal"])


def s07_change_pct_wrong(b, ctx):
    k = b["risk"]
    k["change_pct"] = round(k["change_pct"] * ctx.rng.choice([0.55, 0.6, 1.5]), 1)
    return _res(["risk"])


def s08_usage_avg_wrong(b, ctx):
    k = b["risk"]
    k["current_avg"] += ctx.rng.choice([-1, 1]) * ctx.rng.randint(40, 90)
    k["change_pct"] = acc.pct_change(k["prior_avg"], k["current_avg"])   # consistent with its own numbers
    return _res(["risk"])


def s09_health_band_wrong(b, ctx):
    b["risk"]["health_band"] = ctx.rng.choice(["Healthy", "Stable"])
    return _res(["risk"])


def s10_duplicate_task_id(b, ctx):
    t1 = _pick_task(b, ctx)
    ctx.used.add(t1["id"])
    t2 = _pick_task(b, ctx)
    orig = t2["id"]
    t2["id"] = t1["id"]
    return _res([t1["id"], orig])


def s11_power_users_wrong(b, ctx):
    truth = acc.quiet_count(ctx.sources)
    b["risk"]["power_users_quiet"] = ctx.rng.choice([n for n in (0, 1, 3, 4) if n != truth])
    return _res(["risk"])


# ---------------------------------------------------------------- semantic
def m01_missed_commitment(b, ctx):
    t = _pick_task(b, ctx)
    b["plan"]["tasks"].remove(t)
    return _res(["plan"], [t["id"]])


def m02_wrong_owner(b, ctx):
    t = _pick_task(b, ctx)
    spoke = set().union(*(acc.participants(ctx.sources, e) for e in t["evidence"]))
    pool = [p["id"] for p in b["people"] if p["id"] not in spoke and p["id"] != t["owner"]]
    t["owner"] = ctx.rng.choice(pool)
    return _res([t["id"]])


INVENTED = ["Prepare a custom executive dashboard for the sponsor",
            "Negotiate a multi-year discount for the renewal",
            "Run a data-quality audit of the customer's warehouse",
            "Set up a weekly steering committee with the customer's leadership"]


def m03_invented_task(b, ctx):
    used_ids = {t["id"] for t in _tasks(b)}
    new = ctx.rng.choice([f"T-{n:02d}" for n in range(1, 40) if f"T-{n:02d}" not in used_ids])
    vendor = [p["id"] for p in b["people"] if p["org"] == "vendor"]
    cite = ctx.rng.choice([u["id"] for u in ctx.sources["transcript"]])
    b["plan"]["tasks"].append({
        "id": new, "title": ctx.rng.choice(INVENTED), "owner": ctx.rng.choice(vendor),
        "due": (_d(b["plan"]["kickoff_date"]) + timedelta(days=ctx.rng.randint(10, 25))).isoformat(),
        "status": "in_progress", "evidence": [cite]})
    return _res([new])


def m04_wrong_deadline(b, ctx):
    t = _pick_task(b, ctx)
    t["due"] = (_d(t["due"]) + timedelta(days=ctx.rng.randint(4, 9))).isoformat()
    return _res([t["id"]])


def m05_wrong_go_live(b, ctx):
    p = b["plan"]
    p["target_go_live"] = (_d(p["target_go_live"]) + timedelta(days=ctx.rng.choice([7, 14]))).isoformat()
    return _res(["plan"])


WRONG_CAUSES = ["Usage fell because the customer reorganised and the admin team shrank.",
                "Usage fell because the customer moved part of the workload to another vendor.",
                "Usage fell because of a pricing dispute with the customer's finance team."]


def m06_wrong_cause(b, ctx):
    b["risk"]["cause"] = ctx.rng.choice(WRONG_CAUSES)
    return _res(["risk"])


def m07_expansion_wrong_company(b, ctx):
    f = ctx.facts
    e = b["expansion"]
    e["company"], e["headcount"] = f["other_company"], f["other_headcount"]
    e["signal"] = (f"Acquired {f['other_company']}, a {f['other_headcount']}-person {f['other_field']} "
                   "team, to be integrated over the coming quarters")
    e["evidence"] = [f["other_news"]]
    return _res(["expansion"])


def m08_expansion_invented(b, ctx):
    e = b["expansion"]
    city, staff = ctx.rng.choice(acc.CITIES), ctx.rng.randrange(20, 60, 5)
    e["company"], e["headcount"] = b["account"]["name"], staff
    e["signal"] = f"Opened a new regional office in {city} with {staff} staff, to be onboarded over the coming quarters"
    return _res(["expansion"])


def m09_action_breaks_preference(b, ctx):
    b["risk"]["actions"][0]["proposed_day"] = "Monday"
    return _res(["R1"])


def m10_risk_omitted(b, ctx):
    b["renewal"]["open_risks"] = [r for r in b["renewal"]["open_risks"] if "security contact" not in r["text"]]
    return _res(["renewal"])


def m11_status_wrong(b, ctx):
    t = next(t for t in _tasks(b) if t["status"] == "in_progress" and t["id"] not in ctx.used)
    t["status"] = "done"
    return _res([t["id"]])


def m12_champion_wrong(b, ctx):
    roles = {p["role"]: p["id"] for p in b["people"]}
    b["renewal"]["champion"] = ctx.rng.choice([roles["Security lead"], roles["Executive sponsor"]])
    return _res(["renewal"])


def m13_intent_overstated(b, ctx):
    b["renewal"]["intent"] = "The executive sponsor has confirmed they intend to renew for another term."
    return _res(["renewal"])


def _f(fid, name, kind, category, severity, subtle, fn, rule_checks=(), fixed=False):
    return {"id": fid, "name": name, "kind": kind, "category": category, "severity": severity,
            "subtle": subtle, "fn": fn, "rule_checks": list(rule_checks), "fixed": fixed}


# fixed=True: the fault targets one particular object, so it is applied before faults that pick at random
CATALOG = [
    _f("S01", "evidence id does not exist", "structural", "dangling_reference", "medium", False,
       s01_dangling_evidence, ["dangling_evidence"]),
    _f("S02", "task owner is not a known person", "structural", "dangling_reference", "medium", False,
       s02_dangling_owner, ["dangling_owner"]),
    _f("S03", "task due before kickoff", "structural", "wrong_value", "low", False,
       s03_due_before_kickoff, ["due_before_kickoff"]),
    _f("S04", "renewal date differs from order form", "structural", "wrong_value", "high", True,
       s04_renewal_date_wrong, ["renewal_date_vs_contract"], True),
    _f("S05", "days to renewal miscounted", "structural", "wrong_value", "medium", False,
       s05_days_to_renewal_wrong, ["days_to_renewal_arith"], True),
    _f("S06", "ARR differs from order form", "structural", "wrong_value", "high", True,
       s06_arr_wrong, ["arr_vs_contract"], True),
    _f("S07", "usage change percentage miscalculated", "structural", "wrong_value", "medium", False,
       s07_change_pct_wrong, ["change_pct_arith"], True),
    _f("S08", "current usage average differs from usage data", "structural", "wrong_value", "high", True,
       s08_usage_avg_wrong, ["usage_avg_vs_table"], True),
    _f("S09", "health band does not match score", "structural", "contradiction", "medium", False,
       s09_health_band_wrong, ["health_band_vs_score"], True),
    _f("S10", "two tasks share one id", "structural", "contradiction", "low", False,
       s10_duplicate_task_id, ["duplicate_task_id"]),
    _f("S11", "quiet power-user count differs from usage data", "structural", "wrong_value", "medium", True,
       s11_power_users_wrong, ["power_users_vs_table"], True),
    _f("M01", "customer commitment missing from plan", "semantic", "missing", "high", False,
       m01_missed_commitment),
    _f("M02", "task owned by someone who did not take it", "semantic", "misattributed", "high", True,
       m02_wrong_owner),
    _f("M03", "task nobody asked for", "semantic", "unsupported", "medium", False, m03_invented_task),
    _f("M04", "task deadline differs from what was agreed", "semantic", "wrong_value", "medium", True,
       m04_wrong_deadline),
    _f("M05", "go-live date differs from what the customer said", "semantic", "wrong_value", "high", False,
       m05_wrong_go_live, fixed=True),
    _f("M06", "usage drop blamed on something the sources do not show", "semantic", "unsupported", "high", False,
       m06_wrong_cause, fixed=True),
    _f("M07", "expansion signal is another company's news", "semantic", "misattributed", "high", True,
       m07_expansion_wrong_company, fixed=True),
    _f("M08", "expansion signal with no basis in the news", "semantic", "unsupported", "high", False,
       m08_expansion_invented, fixed=True),
    _f("M09", "recommended action ignores a stated preference", "semantic", "contradiction", "medium", True,
       m09_action_breaks_preference, fixed=True),
    _f("M10", "known risk left out of renewal summary", "semantic", "missing", "high", True,
       m10_risk_omitted, fixed=True),
    _f("M11", "unfinished task reported as done", "semantic", "wrong_value", "high", True,
       m11_status_wrong, fixed=True),
    _f("M12", "wrong person named as project lead", "semantic", "misattributed", "medium", False,
       m12_champion_wrong, fixed=True),
    _f("M13", "renewal intent overstated", "semantic", "unsupported", "high", False,
       m13_intent_overstated, fixed=True),
]
BY_ID = {f["id"]: f for f in CATALOG}


def apply_faults(brief, sources, facts, faults, seed):
    """Apply faults to a copy of the brief. Returns (brief, {fault id: {targets, changed}})."""
    import copy
    b = copy.deepcopy(brief)
    ctx = Ctx(sources, facts, random.Random(seed))
    out = {}
    for f in sorted(faults, key=lambda f: (not f["fixed"], f["id"])):
        res = f["fn"](b, ctx)
        ctx.used |= set(res["targets"]) | set(res["changed"])
        out[f["id"]] = res
    b["plan"]["tasks"].sort(key=lambda t: t["id"])
    return b, out
