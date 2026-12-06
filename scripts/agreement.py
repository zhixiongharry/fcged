"""Agreement between first-pass coders and blind second coders on the random 40-row sample."""
import csv, glob, json, collections as C
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "v1.0-proposed"
V1 = OUT / "coding"
first, second = {}, {}
for p in glob.glob(str(V1 / "first_pass_batch*.csv")):
    for r in csv.DictReader(open(p)): first[r["id"]] = r
for p in glob.glob(str(V1 / "blind_second_*.csv")):
    for r in csv.DictReader(open(p)): second[r["id"]] = r
ids = sorted(second)
# The blind sample was drawn with: random.seed(20261206); random.sample(sorted(all 152 ids), 40)
import random
_all = sorted(r["id"] for r in csv.DictReader(open(OUT.parent / "fcged_actions.csv")))
random.seed(20261206)
assert sorted(random.sample(_all, 40)) == ids, "blind sample does not match the documented draw"
ENF = {r["id"]: set(r["enforcer_iso"].split(";")) for r in csv.DictReader(open(OUT.parent / "fcged_actions.csv"))}
ROLES = ["customer_jurisdictions", "funds_origin", "funds_transit", "funds_destination", "bo_jurisdictions", "target_jurisdictions"]


def counterpart(r):
    s = set()
    own = ENF.get(r["id"], set())
    for f in ROLES:
        v = r[f].strip()
        if v not in ("ND", "NA", ""):
            s |= set(v.split(";"))
    s -= own
    return ";".join(sorted(s)) or "none"


def documented(r):  # binary: any geopolitical channel documented?
    return "yes" if r["geo_mechanism_primary"] not in ("none_documented", "ND") else "no"


FIELDS = {
    "instrument_class": lambda r: r["instrument_class"],
    "underlying_conduct_status": lambda r: r["underlying_conduct_status"],
    "crime_typology_primary": lambda r: r["crime_typology_primary"],
    "geo_mechanism_primary": lambda r: r["geo_mechanism_primary"],
    "geo_channel_documented (yes/no)": documented,
    "booking_jurisdiction (set)": lambda r: ";".join(sorted(r["booking_jurisdiction"].split(";"))),
    "counterpart_jurisdictions (set)": counterpart,
    "conduct_end (year)": lambda r: r["conduct_end"][:4],
    "mechanism_evidence": lambda r: r["mechanism_evidence"],
    "control_failure_areas (exact set)": lambda r: ";".join(sorted(x.strip() for x in r["control_failure_areas"].split(";"))),
}
for area in ["governance_risk_assessment", "transaction_monitoring", "cdd", "edd_high_risk", "ongoing_monitoring", "sow_sof"]:
    FIELDS[f"area: {area}"] = (lambda a: (lambda r: "yes" if a in [x.strip() for x in r["control_failure_areas"].split(";")] else "no"))(area)


def kappa(a, b):
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = C.Counter(a), C.Counter(b)
    pe = sum(ca[k] * cb[k] for k in set(a) | set(b)) / n / n
    return po, (None if pe == 1 else (po - pe) / (1 - pe))


rows, summary = [], []
for name, fn in FIELDS.items():
    a, b = [], []
    for i in ids:
        x, y = fn(first[i]), fn(second[i])
        a.append(x); b.append(y)
        rows.append({"id": i, "variable": name, "first_pass": x, "blind_second": y, "agree": "yes" if x == y else "no"})
    po, k = kappa(a, b)
    summary.append({"variable": name, "n": len(ids), "agreement": round(po, 3), "kappa": None if k is None else round(k, 3),
                    "categories_used": len(set(a) | set(b))})
with open(OUT / "fcged_doublecoding_v1.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["id", "variable", "first_pass", "blind_second", "agree"]); w.writeheader(); w.writerows(rows)
json.dump(summary, open(OUT / "stats" / "agreement_summary.json", "w"), indent=1)
for s in summary: print(s)
low = [i for i in ids if first[i]["coding_confidence"] == "low" or "RECODE" in first[i]["notes_coder"]]
print("first-pass low-confidence rows in sample:", low)
