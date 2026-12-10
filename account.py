"""Clean synthetic post-sale accounts.

make_account(seed) -> (brief, sources)

sources  what actually happened on the account: kickoff-call transcript, emails, order form, product
         usage, news, roster and the conventions a reviewer needs (health bands, what "quiet" means).
brief    the account status brief an AI agent *should* write from those sources: a launch plan taken
         from the kickoff call, a usage-risk alert, a renewal summary and an expansion signal.

Everything is fictional (company names, people, numbers). The structure is the same for every seed;
names, dates, numbers and the ids of tasks vary. Faults (faults.py) are planted into the brief only;
the sources are never changed, so they stay the ground truth a reviewer can check against.
"""
import random
from datetime import date, timedelta

COMPANIES = [
    ("Harborline Logistics", "harborline.example"), ("Brightwater Foods", "brightwater.example"),
    ("Cobalt Freight", "cobaltfreight.example"), ("Meridian Health Labs", "meridianlabs.example"),
    ("Ashgrove Energy", "ashgrove.example"), ("Tidewell Retail", "tidewell.example"),
    ("Larkspur Insurance", "larkspur.example"), ("Ironvale Manufacturing", "ironvale.example"),
    ("Fernhill Education", "fernhill.example"), ("Quartz Mobility", "quartzmobility.example"),
    ("Saltmarsh Media", "saltmarsh.example"), ("Pinecrest Capital", "pinecrest.example"),
    ("Westgate Telecom", "westgate.example"), ("Ridgeback Biotech", "ridgeback.example"),
    ("Oakline Payments", "oakline.example"), ("Summit Row Hotels", "summitrow.example"),
]
ACQUIRED = ["Kestrel Analytics", "Mossbank Data", "Lumen Route", "Tallow and Finch", "Dovetail Metrics",
            "Quillon Systems", "Brackenridge Labs", "Nimbus Ledger"]
OTHER_PAIRS = [("Redfern Group", "Alder Cloud"), ("Calloway Partners", "Stonebridge AI"),
               ("Vantage Holdings", "Marlow Software"), ("Eastfield Corp", "Pennant Data")]
FIELDS = ["data engineering", "analytics", "risk modelling", "customer insights", "platform engineering"]
CRMS = ["Salesforce", "HubSpot", "Dynamics 365"]
TEAMS = ["Finance", "Operations", "Support", "Sales Operations", "Compliance", "Procurement"]
CITIES = ["Lisbon", "Austin", "Toronto", "Dublin", "Singapore", "Denver"]
FIRST = ["Ana", "Ben", "Chloe", "Dev", "Elena", "Femi", "Grace", "Hugo", "Iris", "Jonas", "Kira", "Leo",
         "Maya", "Nikhil", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tara"]
LAST = ["Abbott", "Bianchi", "Chen", "Dalton", "Eriksen", "Fischer", "Gomez", "Hart", "Ito", "Jain",
        "Kowalski", "Larsen", "Mensah", "Novak", "Okafor", "Patel", "Quintero", "Rao", "Silva", "Tanaka"]

ROLES = [("csm", "vendor", "Customer success manager"), ("fde", "vendor", "Forward deployed engineer"),
         ("champ", "customer", "Project lead"), ("it", "customer", "IT lead"),
         ("sec", "customer", "Security lead"), ("exec", "customer", "Executive sponsor")]

CONVENTIONS = {
    "health_bands": {"Healthy": "80-100", "Stable": "65-79", "Watch": "40-64", "At risk": "0-39"},
    "quiet_power_user_days": 7,
    "usage_window": "current = mean of the last 2 complete weeks, prior = mean of the 2 weeks before, "
                    "both rounded to a whole number",
}


def fmt(d):
    return f"{d:%B} {d.day}"


def band_for(score):
    return "Healthy" if score >= 80 else "Stable" if score >= 65 else "Watch" if score >= 40 else "At risk"


def avg2(a, b):
    return round((a + b) / 2)


def pct_change(prior, current):
    return round((current - prior) / prior * 100, 1)


def quiet_count(sources):
    a = date.fromisoformat(sources["as_of"])
    lim = sources["conventions"]["quiet_power_user_days"]
    return sum((a - date.fromisoformat(p["last_login"])).days >= lim
               for p in sources["usage"]["power_users"])


def usage_averages(sources):
    w = [x["active_users"] for x in sources["usage"]["weekly_active_users"]]
    return avg2(w[-4], w[-3]), avg2(w[-2], w[-1])


def evidence_ids(sources):
    ids = {u["id"] for u in sources["transcript"]} | {e["id"] for e in sources["emails"]}
    ids |= {n["id"] for n in sources["news"]}
    return ids | {sources["contract"]["id"], sources["usage"]["id"]}


def evidence_text(sources, eid):
    for key in ("transcript", "emails", "news"):
        for x in sources[key]:
            if x["id"] == eid:
                return x["text"] + (" " + x["subject"] if "subject" in x else "")
    return ""


def participants(sources, eid):
    """Person ids that spoke in a transcript line or sent/received an email."""
    for u in sources["transcript"]:
        if u["id"] == eid:
            return {u["speaker"]}
    for e in sources["emails"]:
        if e["id"] == eid:
            return {e["from"], e["to"]}
    return set()


def make_account(seed):
    rng = random.Random(seed)
    company, domain = rng.choice(COMPANIES)
    names = rng.sample([f"{f} {l}" for f in FIRST for l in LAST], 11)
    ids = [f"p{i:02d}" for i in range(1, 7)]
    rng.shuffle(ids)
    P = {role: ids[i] for i, (role, _, _) in enumerate(ROLES)}
    roster = sorted(({"id": P[r], "name": names[i], "org": org, "role": title}
                     for i, (r, org, title) in enumerate(ROLES)), key=lambda p: p["id"])
    name_of = {p["id"]: p["name"] for p in roster}
    crm, team, team2 = rng.choice(CRMS), *rng.sample(TEAMS, 2)

    K = date(2026, 1, 5) + timedelta(days=rng.randrange(0, 250))       # kickoff
    G = K + timedelta(days=rng.choice([21, 28, 35]))                    # go-live
    A = G + timedelta(days=42)                                          # "today"
    D1, D2, D3 = K + timedelta(days=rng.randint(12, 16)), K + timedelta(days=rng.randint(2, 4)), \
        K + timedelta(days=rng.randint(8, 11))
    D4, D5 = K + timedelta(days=rng.randint(17, 20)), K + timedelta(days=rng.randint(5, 7))
    train = D5 + timedelta(days=7)
    while train.weekday() != 2:                                         # first session on a Wednesday
        train += timedelta(days=1)
    cert = A - timedelta(days=17)

    # ---- kickoff transcript
    lines = [
        ("open", P["csm"], "Thanks everyone. Today we agree the path to go-live and who owns each step."),
        ("golive", P["champ"], f"We need to be live by {fmt(G)}. That date is tied to our budget review."),
        ("sso_need", P["champ"], "IT still needs a named owner for SSO and SCIM before we can go live."),
        ("sso_own", P["it"], f"That's me. I'll own SSO and SCIM and have the configuration finished by {fmt(D1)}."),
        ("sandbox", P["csm"], f"I'll send sandbox access and the data dictionary by {fmt(D2)}."),
        ("sec_need", P["sec"], f"Our security review needs the completed questionnaire by {fmt(D3)}."),
        ("sec_own", P["fde"], f"Understood. I'll complete the questionnaire and send it over by {fmt(D3)}."),
        ("crm_need", P["champ"], f"We also need the {crm} sync working before launch."),
        ("crm_own", P["fde"], f"I'll have it connected and tested by {fmt(D4)}."),
        ("train_need", P["champ"], f"Please schedule admin training for the {team} team. Not on Mondays though, "
                                   "that's our all-hands day."),
        ("train_own", P["csm"], f"I'll book it and send invites by {fmt(D5)}."),
        ("exp_hint", P["exec"], f"If this goes well we may look at the {team2} team next year, but there is "
                                "no commitment."),
        ("renew_hint", P["exec"], "We'll decide on renewal once we have seen the first year's numbers."),
        ("sec_leave", P["champ"], f"One heads-up: {name_of[P['sec']]} is leaving next quarter, so our security "
                                  "contact will change."),
    ]
    U = {k: f"u{i}" for i, (k, _, _) in enumerate(lines, start=1)}
    transcript = [{"id": U[k], "speaker": s, "text": t} for k, s, t in lines]

    # ---- emails (ids assigned in date order)
    mails = [
        ("sso", A - timedelta(days=20), P["it"], P["csm"], "SSO and SCIM update",
         "SSO is live for all admins. SCIM provisioning is still failing our group-sync test, so I cannot "
         "sign it off yet. I will confirm once it passes."),
        ("sandbox", D2, P["csm"], P["champ"], "Sandbox and data dictionary",
         "Sandbox access and the data dictionary are in your inbox."),
        ("sec", D3 + timedelta(days=1), P["sec"], P["fde"], "Security questionnaire",
         "Thanks, the security questionnaire is received. We will only come back to you if legal has questions."),
        ("crm", D4, P["fde"], P["champ"], f"{crm} sync",
         f"The {crm} sync is connected and passing its test run."),
        ("train", D5, P["csm"], P["champ"], "Admin training",
         f"Admin training invites for the {team} team are sent. The first session is on {fmt(train)}."),
        ("ticket", A - timedelta(days=13), P["champ"], P["csm"], "Support ticket: login loop",
         f"Forwarding our ticket: after the identity provider certificate rotation on {fmt(cert)}, users hit a "
         f"login loop. Support fixed it on {fmt(cert + timedelta(days=2))}, but several admins stopped logging in "
         "after that."),
    ]
    mails.sort(key=lambda m: m[1])
    E = {m[0]: f"e{i}" for i, m in enumerate(mails, start=1)}
    emails = [{"id": E[k], "date": d.isoformat(), "from": f, "to": t, "subject": s, "text": x}
              for k, d, f, t, s, x in mails]

    # ---- news
    target = rng.choice(ACQUIRED)
    n_staff, field = rng.randrange(60, 200, 10), rng.choice(FIELDS)
    other, other_target = rng.choice(OTHER_PAIRS)
    m_staff, field2 = rng.randrange(40, 150, 10), rng.choice(FIELDS)
    true_id, other_id = ("n1", "n2") if rng.random() < 0.5 else ("n2", "n1")
    news = sorted([
        {"id": true_id, "date": (A - timedelta(days=6)).isoformat(),
         "text": f"{company} announced it has acquired {target}, a {n_staff}-person {field} team. The team will "
                 f"be integrated into {company} over the coming quarters."},
        {"id": other_id, "date": (A - timedelta(days=9)).isoformat(),
         "text": f"{other} has acquired {other_target}, a {m_staff}-person {field2} firm, in an all-cash deal."},
    ], key=lambda n: n["id"])

    # ---- contract and usage
    start = K - timedelta(days=7)
    renewal = start + timedelta(days=365)
    arr = rng.randrange(60, 400, 5) * 1000
    contract = {"id": "contract", "order_id": f"ORD-{rng.randint(1000, 9999)}", "arr_usd": arr,
                "start_date": start.isoformat(), "term_months": 12, "renewal_date": renewal.isoformat(),
                "pricing": "usage-based, billed monthly in arrears"}
    base = rng.randrange(300, 900, 10)
    mult = [0.7, 0.9, rng.uniform(0.97, 1.03), rng.uniform(0.97, 1.03), rng.uniform(0.62, 0.72),
            rng.uniform(0.58, 0.68)]
    weeks = [{"week_start": (G + timedelta(days=7 * i)).isoformat(), "active_users": round(base * m)}
             for i, m in enumerate(mult)]
    pnames = names[6:]
    logins = [A - timedelta(days=rng.randint(0, 3)) for _ in range(3)] + \
             [A - timedelta(days=rng.randint(9, 14)) for _ in range(2)]
    usage = {"id": "usage", "metric": "weekly active users", "weekly_active_users": weeks,
             "power_users": sorted(({"name": n, "last_login": d.isoformat()} for n, d in zip(pnames, logins)),
                                   key=lambda p: p["name"])}

    sources = {"account": {"name": company, "domain": domain}, "as_of": A.isoformat(),
               "kickoff_date": K.isoformat(), "conventions": CONVENTIONS, "roster": roster,
               "transcript": transcript, "emails": emails, "news": news, "contract": contract, "usage": usage}

    # ---- the clean brief
    prior, cur = usage_averages(sources)
    change = pct_change(prior, cur)
    score = rng.randint(44, 62)
    tnums = sorted(rng.sample(range(1, 40), 5))
    tkeys = ["sso", "sandbox", "sec", "crm", "train"]
    rng.shuffle(tkeys)
    T = {k: f"T-{n:02d}" for k, n in zip(tkeys, tnums)}
    tasks = [
        {"id": T["sso"], "title": "Finish SSO and SCIM configuration", "owner": P["it"], "due": D1.isoformat(),
         "status": "in_progress", "evidence": [U["sso_need"], U["sso_own"], E["sso"]]},
        {"id": T["sandbox"], "title": "Send sandbox access and the data dictionary", "owner": P["csm"],
         "due": D2.isoformat(), "status": "done", "evidence": [U["sandbox"], E["sandbox"]]},
        {"id": T["sec"], "title": "Complete and return the security questionnaire", "owner": P["fde"],
         "due": D3.isoformat(), "status": "done", "evidence": [U["sec_need"], U["sec_own"], E["sec"]]},
        {"id": T["crm"], "title": f"Connect and test the {crm} sync", "owner": P["fde"], "due": D4.isoformat(),
         "status": "done", "evidence": [U["crm_need"], U["crm_own"], E["crm"]]},
        {"id": T["train"], "title": f"Schedule admin training for the {team} team", "owner": P["csm"],
         "due": D5.isoformat(), "status": "done", "evidence": [U["train_need"], U["train_own"], E["train"]]},
    ]
    brief = {
        "account": {"name": company, "domain": domain},
        "as_of": A.isoformat(),
        "people": roster,
        "plan": {"kickoff_date": K.isoformat(), "target_go_live": G.isoformat(),
                 "go_live_evidence": [U["golive"]], "tasks": sorted(tasks, key=lambda t: t["id"])},
        "risk": {"metric": "weekly_active_users", "window": CONVENTIONS["usage_window"],
                 "prior_avg": prior, "current_avg": cur, "change_pct": change,
                 "power_users_quiet": quiet_count(sources), "health_score": score,
                 "health_band": band_for(score),
                 "cause": "Usage fell after the login loop that followed the identity provider certificate "
                          "rotation; several admins stopped logging in.",
                 "cause_evidence": [E["ticket"], "usage"],
                 "actions": [
                     {"id": "R1", "action": "Book an adoption workshop for the admin users",
                      "proposed_day": "Wednesday", "evidence": [U["train_need"], "usage"]},
                     {"id": "R2", "action": "Check in with the project lead about the login issues",
                      "proposed_day": "Thursday", "evidence": [E["ticket"]]}]},
        "renewal": {"renewal_date": renewal.isoformat(), "days_to_renewal": (renewal - A).days,
                    "arr_usd": arr, "champion": P["champ"], "exec_sponsor": P["exec"],
                    "intent": "Undecided. The executive sponsor will decide after reviewing first-year usage.",
                    "intent_evidence": [U["renew_hint"]],
                    "open_risks": [
                        {"text": f"Weekly active users down {abs(change)}% over the last two weeks",
                         "evidence": ["usage"]},
                        {"text": "SCIM provisioning is still failing its group-sync test", "evidence": [E["sso"]]},
                        {"text": "The security contact is changing next quarter", "evidence": [U["sec_leave"]]}]},
        "expansion": {"signal": f"Acquired {target}, a {n_staff}-person {field} team, to be integrated over the coming quarters",
                      "company": target, "headcount": n_staff, "evidence": [true_id]},
    }
    # facts the fault injector needs (never written to a case)
    facts = {"T": T, "P": P, "U": U, "E": E, "true_news": true_id, "other_news": other_id,
             "other_company": other_target, "other_headcount": m_staff, "other_field": field2,
             "kickoff": K, "go_live": G, "as_of": A, "cities": CITIES}
    return brief, sources, facts


def object_map(brief):
    """{object id: [content, ...]} for every object a checker can name; a list so duplicate ids show up."""
    out = {}

    def put(oid, obj):
        out.setdefault(oid, []).append(obj)

    plan = {k: v for k, v in brief["plan"].items() if k != "tasks"}
    put("plan", plan)
    for t in brief["plan"]["tasks"]:
        put(t["id"], t)
    risk = {k: v for k, v in brief["risk"].items() if k != "actions"}
    put("risk", risk)
    for a in brief["risk"]["actions"]:
        put(a["id"], a)
    put("renewal", brief["renewal"])
    put("expansion", brief["expansion"])
    return out
