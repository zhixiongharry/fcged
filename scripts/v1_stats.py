"""Recalculate every FCGED v1.0 statistic from data/v1.0-proposed/. Writes tables to data/v1.0-proposed/stats/.
Usage: python scripts/v1_stats.py
"""
import csv, json, statistics as S, collections as C
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "v1.0-proposed"
OUT = D / "stats"
OUT.mkdir(exist_ok=True)
ALL = list(csv.DictReader(open(D / "fcged_actions_v1.csv", encoding="utf-8")))
# Rows added by auto-capture (or by hand) that are not yet coded stay out of every statistic until coded.
A = [a for a in ALL if a.get("coding_source") != "not_coded"]
EV = list(csv.DictReader(open(ROOT / "data" / "fcged_geoevents.csv", encoding="utf-8")))
inscope = [a for a in A if a["inclusion_check"] != "out_of_scope"]
census = [a for a in inscope if a["scope_status"] == "census"]
CEN = ["FCA", "HKMA", "MAS"]
R = {}


def write(name, header, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def q(vals):
    v = sorted(vals)
    if not v: return (None, None, None)
    if len(v) == 1: return (v[0], v[0], v[0])
    qs = S.quantiles(v, n=4, method="inclusive")
    return (round(qs[0], 3), round(S.median(v), 3), round(qs[2], 3))


def todate(s, end=True):
    """Year-only -> 1 July; month-only -> 1st of the month for conduct dates (end=True), 15th for action dates."""
    if not s or s == "ND": return None
    p = s.split("-")
    if len(p) == 1: return date(int(p[0]), 7, 1)
    if len(p) == 2: return date(int(p[0]), int(p[1]), 1 if end else 15)
    return date(*map(int, p))


# T1: census actions by enforcer and year, plus announcements and cases
years = sorted({a["action_date"][:4] for a in census})
t1 = [[y] + [sum(1 for a in census if a["enforcer_agency"] == e and a["action_date"][:4] == y) for e in CEN] for y in years]
write("t1_census_by_year.csv", ["year"] + CEN, t1)
R["census_actions"] = {e: sum(1 for a in census if a["enforcer_agency"] == e) for e in CEN}
R["census_total"] = len(census)
R["census_announcements"] = {e: len({a["announcement_id"] for a in census if a["enforcer_agency"] == e}) for e in CEN}
R["census_cases"] = len({a["case_id"] if a["case_id"] != "NA" else a["id"] for a in census})
R["all_rows"] = len(A); R["in_scope_rows"] = len(inscope); R["out_of_scope"] = [a["id"] for a in A if a["inclusion_check"] == "out_of_scope"]
R["announcements_all"] = len({a["announcement_id"] for a in A})
R["cases_all"] = len({a["case_id"] if a["case_id"] != "NA" else a["id"] for a in A})
R["census_2021_2025"] = sum(1 for a in census if "2021" <= a["action_date"][:4] <= "2025")


def crosstab(name, field, rows, cols=CEN, key="enforcer_agency"):
    cats = sorted({a[field] for a in rows})
    t = [[c] + [sum(1 for a in rows if a[key] == e and a[field] == c) for e in cols] + [sum(1 for a in rows if a[field] == c)] for c in cats]
    write(name, [field] + cols + ["total"], t)
    return {c: dict(zip(cols + ["total"], r[1:])) for c, r in zip(cats, t)}


R["instrument_census"] = crosstab("t2_instrument_census.csv", "instrument_class", census)
R["conduct_census"] = crosstab("t3_conduct_status_census.csv", "underlying_conduct_status", census)
R["conduct_all"] = dict(C.Counter(a["underlying_conduct_status"] for a in inscope))
R["mechanism_census"] = crosstab("t4_mechanism_census.csv", "geo_mechanism_primary", census)
R["mechanism_all"] = dict(C.Counter(a["geo_mechanism_primary"] for a in inscope))
R["mechanism_evidence_all"] = dict(C.Counter(a["mechanism_evidence"] for a in inscope))
R["mechanism_v06_vs_v1"] = {f"{k[0]} -> {k[1]}": v for k, v in C.Counter((a["mechanism"], a["geo_mechanism_primary"]) for a in inscope).most_common()}

# geopolitical channel at action and case level (census and all in-scope)
coded = lambda rows: [a for a in rows if a["geo_mechanism_primary"] != "ND"]
def doc(a): return a["geo_mechanism_primary"] not in ("none_documented", "ND", "cross_border_unspecified") and a["mechanism_evidence"] in ("A_stated", "B_linked_official")
def case_level(rows):
    cases = C.defaultdict(list)
    for a in rows: cases[a["case_id"] if a["case_id"] != "NA" else a["id"]].append(a)
    return len(cases), sum(1 for v in cases.values() if any(doc(a) for a in v))
R["geo_specific_channel"] = {"census_actions": [sum(doc(a) for a in census), len(coded(census))],
                             "census_cases": list(case_level(coded(census)))[::-1],
                             "all_actions": [sum(doc(a) for a in inscope), len(coded(inscope))],
                             "all_cases": list(case_level(coded(inscope)))[::-1]}
# sensitivity: grade A only; and all seven FCA cum-ex rows (Solo group + ED&F Man) treated as one scheme
docA = lambda a: doc(a) and a["mechanism_evidence"] == "A_stated"
CUMEX = {"FCGED-0112", "FCGED-0114", "FCGED-0125", "FCGED-0131", "FCGED-0132", "FCGED-0140", "FCGED-0141"}
def case_level_cumex(rows):
    cases = C.defaultdict(list)
    for a in rows: cases["CUMEX" if a["id"] in CUMEX else (a["case_id"] if a["case_id"] != "NA" else a["id"])].append(a)
    return [sum(1 for v in cases.values() if any(doc(a) for a in v)), len(cases)]
R["geo_sensitivity"] = {"census_grade_A_only": [sum(docA(a) for a in census), len(census)],
                        "census_cases_all_cumex_as_one": case_level_cumex(census),
                        "census_by_enforcer": {e: [sum(doc(a) for a in census if a["enforcer_agency"] == e), sum(1 for a in census if a["enforcer_agency"] == e)] for e in CEN},
                        "census_specific_by_mechanism": dict(C.Counter(a["geo_mechanism_primary"] for a in census if doc(a)))}
R["cross_border_any_census"] = [sum(1 for a in census if a["geo_mechanism_primary"] not in ("none_documented", "ND")), len(census)]

# T5: control failure areas (census, rows naming at least one area)
areas = C.defaultdict(C.Counter)
for a in census:
    if a["control_failure_areas"] not in ("NA", "ND"):
        for x in a["control_failure_areas"].split(";"):
            areas[x.strip()][a["enforcer_agency"]] += 1
base = {e: sum(1 for a in census if a["enforcer_agency"] == e and a["control_failure_areas"] not in ("NA", "ND")) for e in CEN}
t5 = sorted([[k] + [v[e] for e in CEN] + [sum(v.values())] for k, v in areas.items()], key=lambda r: -r[-1])
write("t5_control_areas_census.csv", ["area"] + CEN + ["total"], t5 + [["(rows with areas coded)"] + [base[e] for e in CEN] + [sum(base.values())]])
R["control_areas_census"] = {r[0]: r[1:] for r in t5}; R["control_areas_base"] = base

# T6: penalty size (census sanction amounts)
t6 = []
R["amounts"] = {}
for e in CEN:
    rows = [a for a in census if a["enforcer_agency"] == e and a["amount_usd"]]
    loc = [float(a["amount"]) for a in rows]
    usd = [float(a["amount_usd_real"]) for a in rows]
    cur = sorted({a["currency"] for a in rows})
    t6.append([e, len(rows), "/".join(cur), *q(loc), *q(usd), round(max(usd), 2) if usd else None])
    R["amounts"][e] = {"n": len(rows), "currency": cur, "local_q1_med_q3": q(loc), "usd_real_q1_med_q3": q(usd), "usd_real_max": max(usd) if usd else None}
R["cpi_base_year"] = census[0]["cpi_base_year"] if census else ""
write("t6_amounts_census.csv", ["enforcer", "n", "currency", "local_q1", "local_median", "local_q3", "usd2025_q1", "usd2025_median", "usd2025_q3", "usd_real_max"], t6)

# T7: enforcement lag (years from conduct_end to announcement)
t7, R["lag"] = [], {}
for grp, rows in [(e, [a for a in census if a["enforcer_agency"] == e]) for e in CEN] + [("all in-scope", inscope)]:
    lags = [(todate(a["action_date"], end=False) - todate(a["conduct_end"])).days / 365.25 for a in rows if todate(a["conduct_end"])]
    lags = [l for l in lags if l >= 0]
    t7.append([grp, len(lags), len(rows) - len(lags), *q([round(x, 2) for x in lags])])
    R["lag"][grp] = {"n": len(lags), "excluded": len(rows) - len(lags), "q1_med_q3": q(lags)}
write("t7_lag_years.csv", ["group", "n_with_conduct_end", "n_excluded", "q1", "median", "q3"], t7)

# T8: documented counterpart jurisdictions (in-scope, evidence A/B or none needed for geography fields)
cp = C.Counter(); cp_case = C.defaultdict(set)
for a in inscope:
    if a["counterpart_jurisdictions"] not in ("ND", "NA"):
        for x in a["counterpart_jurisdictions"].split(";"):
            cp[x] += 1; cp_case[x].add(a["case_id"] if a["case_id"] != "NA" else a["id"])
write("t8_counterparts.csv", ["iso3", "actions", "cases"], [[k, v, len(cp_case[k])] for k, v in cp.most_common()])
R["counterparts_top"] = [[k, v, len(cp_case[k])] for k, v in cp.most_common(15)]
R["rows_with_counterpart"] = [sum(1 for a in inscope if a["counterpart_jurisdictions"] not in ("ND", "NA")), len(inscope)]
R["rows_with_linked_v06"] = sum(1 for a in A if a["linked_iso"])

# T9: geopolitical events: who is linked, and how conduct and announcement sit relative to the event
# Only specific channels are matched ("capital" events have no specific channel and match nothing);
# the event's target must be a documented target jurisdiction of the action (same role).
MAP = {"sanctions": {"sanctions_evasion"}, "cyber": {"cyber_crypto_state"}, "tbml": {"export_control_diversion"},
       "conflict": {"terrorism_conflict"},
       "klepto": {"kleptocracy_grand_corruption"}, "tax": {"tax_secrecy_offshore"}}
links = []
for e in EV:
    if not e["target_iso"]: continue
    mechs = set().union(*[MAP.get(m.strip(), set()) for m in e["mechanisms"].split(";")])
    ed = todate(e["date"])
    for a in inscope:
        geo = set(a["target_jurisdictions"].split(";"))
        m = {a["geo_mechanism_primary"], a["geo_mechanism_secondary"]}
        if e["target_iso"] in geo and m & mechs and a["mechanism_evidence"] in ("A_stated", "B_linked_official"):
            cs, ce, ad = todate(a["conduct_start"]), todate(a["conduct_end"]), todate(a["action_date"], end=False)
            if ce and ce < ed: ct = "conduct ended before event"
            elif cs and cs > ed: ct = "conduct began after event"
            elif cs and ce: ct = "conduct spanned event"
            else: ct = "conduct dates not stated"
            links.append([e["id"], e["date"], e["target_iso"], a["id"], a["subject"], a["action_date"],
                          a["conduct_start"], a["conduct_end"], ct, "after" if ad >= ed else "before", (ad - ed).days])
write("t9_event_links.csv", ["event", "event_date", "target", "action", "subject", "action_date", "conduct_start", "conduct_end",
                             "conduct_timing", "announcement_timing", "days_event_to_announcement"], links)
with open(D / "fcged_event_links_v1.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["event", "event_date", "target", "action", "subject", "action_date", "conduct_start", "conduct_end", "conduct_timing", "announcement_timing", "days_event_to_announcement"]); w.writerows(links)
R["event_links"] = len(links); R["event_links_by_timing"] = {f"{k[0]} | announced {k[1]}": v for k, v in C.Counter((l[8], l[9]) for l in links).items()}
R["events_with_links"] = sorted({l[0] for l in links}); R["distinct_actions_linked"] = len({l[3] for l in links})
after = [l for l in links if l[9] == "after"]
R["event_links_after"] = {"links": len(after), "actions": len({l[3] for l in after}), "by_conduct": dict(C.Counter(l[8] for l in after)),
                          "census_actions_linked": sorted({l[3] for l in links if any(a["id"] == l[3] and a["scope_status"] == "census" for a in inscope)})}

json.dump(R, open(OUT / "summary.json", "w"), indent=1, default=str)
print(json.dumps(R, indent=1, default=str)[:6000])
