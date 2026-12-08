"""Build the proposed FCGED v1.0 dataset from v0.6 (left untouched) plus the v1.0 coding.

Inputs : data/archive/fcged_actions_v0.6.csv (v0.6 baseline), data/fcged_actions.csv (live data), data/v1.0-proposed/coding/first_pass_batch*.csv (first-pass coding),
         coding/adjudication.csv (compiler decisions on disagreements and corrections), data/v1.0-proposed/wb_fx_cpi.json
Outputs: repo data/v1.0-proposed/{fcged_actions_v1.csv, fcged_cases_v1.csv, fcged_changelog_v1.csv}
"""
import csv, json, glob, re, collections as C
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
V1 = REPO / "data" / "v1.0-proposed" / "coding"
OUT = REPO / "data" / "v1.0-proposed"
OUT.mkdir(parents=True, exist_ok=True)

# v0.6 as released (frozen copy) is the baseline every change is logged against; rows added later to the live file
# data/fcged_actions.csv are appended, and later edits to existing rows are applied after the adjudications (step 2c).
ARCHIVE = REPO / "data" / "archive" / "fcged_actions_v0.6.csv"
CURRENT = {r["id"]: r for r in csv.DictReader(open(REPO / "data" / "fcged_actions.csv", encoding="utf-8"))}
v06 = list(csv.DictReader(open(ARCHIVE if ARCHIVE.exists() else REPO / "data" / "fcged_actions.csv", encoding="utf-8")))
_arch_ids = {r["id"] for r in v06}
v06 += [r for i, r in CURRENT.items() if i not in _arch_ids]
V06 = {r["id"]: r for r in v06}
coded = {}
for p in sorted(glob.glob(str(V1 / "first_pass_batch*.csv"))):
    for r in csv.DictReader(open(p, encoding="utf-8")):
        coded[r["id"]] = r
adj = list(csv.DictReader(open(V1 / "adjudication.csv", encoding="utf-8"))) if (V1 / "adjudication.csv").exists() else []
fx = json.load(open(REPO / "data" / "v1.0-proposed" / "wb_fx_cpi.json"))

HQ = {"Australia": "AUS", "Bangladesh (UK subsidiary)": ("GBR", "BGD"), "Cambodia": "KHM", "Canada": "CAN", "China": "CHN",
      "Denmark": "DNK", "France": "FRA", "Germany": "DEU", "Germany / Italy": ("DEU", "ITA"), "Ghana (UK-incorporated)": ("GBR", "GHA"),
      "Global": "ND", "Hong Kong": "HKG", "Hong Kong (BoCom, China)": ("HKG", "CHN"), "Hong Kong (CCB, China)": ("HKG", "CHN"),
      "Hong Kong (CITIC, China)": ("HKG", "CHN"), "Hong Kong (ICBC, China)": ("HKG", "CHN"), "Hong Kong (Tencent, China)": ("HKG", "CHN"),
      "India": "IND", "Liechtenstein": "LIE", "Netherlands": "NLD", "Netherlands (TMF Group)": "NLD", "Nigeria (UK subsidiary)": ("GBR", "NGA"),
      "Qatar (UK subsidiary)": ("GBR", "QAT"), "Seychelles": "SYC", "Singapore": "SGP", "Singapore (Vistra Group)": "SGP",
      "Sweden": "SWE", "Switzerland": "CHE", "Taiwan": "TWN", "Türkiye": "TUR", "United Arab Emirates": "ARE",
      "United Kingdom": "GBR", "United States": "USA", "n/a": "NA"}


def amount_class(t):
    t = t.lower()
    if not t: return "NA"
    if "composition" in t: return "composition"
    if "criminal fine" in t: return "criminal_fine"
    if "forfeiture complaint" in t: return "forfeiture_claim_not_imposed"
    if "seized" in t or "frozen" in t: return "assets_seized_not_sanction"
    if "illicit proceeds" in t: return "transaction_value_not_sanction"
    if "within global resolution" in t or "component" in t: return "component_payment"
    if t.startswith("criminal forfeiture"): return "forfeiture"
    if any(k in t for k in ("total", "combined", "coordinated", "settlement", "monetary penalties", "doj financial penalty")): return "resolution_total"
    return "penalty"


SANCTION_CLASSES = {"penalty", "composition", "criminal_fine", "forfeiture", "resolution_total", "component_payment"}

# Rows that are parts of one multi-authority resolution or coordinated action (sources: v0.6 notes and official releases)
CASES = [
    ("CASE-1MDB", "1MDB (Malaysia) misappropriation: Singapore and US enforcement", "scheme",
     ["FCGED-0007", "FCGED-0095", "FCGED-0096", "FCGED-0098", "FCGED-0099", "FCGED-0101", "FCGED-0102", "FCGED-0016", "FCGED-0111"]),
    ("CASE-SG-2023", "Singapore money laundering case of Aug 2023 (SPF) and the related MAS penalties of 4 Jul 2025", "scheme",
     ["FCGED-0022", "FCGED-0028", "FCGED-0029", "FCGED-0030", "FCGED-0031", "FCGED-0032", "FCGED-0033", "FCGED-0034", "FCGED-0035", "FCGED-0036"]),
    ("CASE-WIRECARD-SG", "MAS penalties of 2023 linked to Wirecard AG irregularities", "scheme",
     ["FCGED-0055", "FCGED-0056", "FCGED-0057", "FCGED-0058"]),
    ("CASE-SCB-2019", "Standard Chartered 2019 Iran/sanctions global resolution", "global_resolution", ["FCGED-0012", "FCGED-0106"]),
    ("CASE-CS-MOZ-2021", "Credit Suisse 2021 Mozambique loans global resolution", "global_resolution", ["FCGED-0018", "FCGED-0113"]),
    ("CASE-PRINCE-HUIONE-2025", "Prince Group / Huione: coordinated US-UK actions of 14 Oct 2025", "coordinated_action",
     ["FCGED-0037", "FCGED-0038", "FCGED-0152"]),
    # v1.0.1: each Final Notice (para 2.3) states the clients 'were introduced by the Solo Group'. ED&F Man (FCGED-0131) is a
    # separate structure (own pension-plan clients, Dubai affiliate, SKAT only) and is not grouped.
    ("CASE-SOLO-CUMEX", "Solo Group (Sanjay Shah) cum-ex dividend-tax reclaim trading: FCA broker penalties", "scheme",
     ["FCGED-0112", "FCGED-0114", "FCGED-0125", "FCGED-0132", "FCGED-0140", "FCGED-0141"]),
]
ROLE = {"FCGED-0012": "resolution_total", "FCGED-0016": "resolution_total", "FCGED-0018": "resolution_total",
        "FCGED-0106": "component", "FCGED-0113": "component", "FCGED-0111": "component"}

NEW = ["announcement_id", "case_id", "amount_role", "amount_class", "amount_usd", "amount_usd_real", "cpi_base_year", "fx_year",
       "institution_hq_iso", "parent_group_iso", "inclusion_check", "instrument_class", "underlying_conduct_status",
       "crime_typology_primary", "crime_typology_secondary", "control_failure_areas", "geo_mechanism_primary",
       "geo_mechanism_secondary", "mechanism_evidence", "coding_confidence", "booking_jurisdiction",
       "customer_jurisdictions", "funds_origin", "funds_transit", "funds_destination", "bo_jurisdictions",
       "target_jurisdictions", "counterpart_jurisdictions", "geo_evidence", "conduct_start", "conduct_end",
       "coding_source", "coding_evidence_url", "coder_note"]
CODED = ["inclusion_check", "instrument_class", "underlying_conduct_status", "crime_typology_primary", "crime_typology_secondary",
         "control_failure_areas", "geo_mechanism_primary", "geo_mechanism_secondary", "mechanism_evidence", "coding_confidence",
         "booking_jurisdiction", "customer_jurisdictions", "funds_origin", "funds_transit", "funds_destination",
         "bo_jurisdictions", "target_jurisdictions", "geo_evidence", "conduct_start", "conduct_end"]

rows = [dict(r) for r in v06]
R = {r["id"]: r for r in rows}
log = []


def change(i, field, old, new, reason, evidence="", source=""):
    log.append({"id": i, "field": field, "original_value": old, "revised_value": new, "reason": reason,
                "evidence": evidence, "source_reference": source})


# 1. announcements: same date + same official release (URL), plus releases the authority issued as one press release
ann_key = {}
MERGE = {("HKMA", "2021-11-19"): "HKMA press release 19 Nov 2021 (four AMLO s.21 actions)"}
for r in sorted(rows, key=lambda x: (x["action_date"], x["id"])):
    k = (r["enforcer_agency"], r["action_date"]) if (r["enforcer_agency"], r["action_date"]) in MERGE else (r["action_date"], r["primary_source_url"])
    ann_key.setdefault(k, f"ANN-{len(ann_key) + 1:04d}")
    r["announcement_id"] = ann_key[k]
case_of = {i: c[0] for c in CASES for i in c[3]}

for r in rows:
    i = r["id"]
    r["case_id"] = case_of.get(i, "NA")
    r["amount_role"] = ROLE.get(i, "standalone" if r["amount"] else "NA")
    r["amount_class"] = amount_class(r["amount_type"])
    if r["amount_role"] == "component" and r["amount_class"] != "component_payment":
        pass  # component penalties keep their class (e.g. FCA penalty) but are flagged by amount_role
    # FX: World Bank official rate, annual average of the announcement year (latest year if not yet published)
    r["amount_usd"] = r["amount_usd_real"] = r["cpi_base_year"] = r["fx_year"] = ""
    if r["amount"] and r["amount_class"] in SANCTION_CLASSES:
        y = r["action_date"][:4]
        cur = r["currency"]
        if cur == "USD":
            rate, fy = 1.0, y
        else:
            series = fx["fx_lcu_per_usd"].get(cur, {})
            fy = y if y in series else max(series)
            rate = series[fy]
        usd = float(r["amount"]) / rate
        cpi = fx["us_cpi"]
        cy = y if y in cpi else max(cpi)
        r["amount_usd"] = f"{usd:.3f}"
        r["amount_usd_real"] = f"{usd * cpi[max(cpi)] / cpi[cy]:.3f}"  # constant USD of the latest CPI year
        r["cpi_base_year"] = max(cpi)
        r["fx_year"] = fy
    h = HQ.get(r["subject_hq"], "ND")
    r["institution_hq_iso"], r["parent_group_iso"] = (h, "NA") if isinstance(h, str) else (h[0], h[1])
    c = coded.get(i)
    if c:
        for f in CODED:
            r[f] = (c.get(f) or "ND").strip()
        for f in ("conduct_start", "conduct_end"):
            if not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?|ND", r[f]):
                r[f] = "ND"
        r["coding_source"] = "first_pass"
        r["coding_evidence_url"] = c.get("evidence_url", "")
        r["coder_note"] = c.get("notes_coder", "")
    else:
        for f in CODED:
            r[f] = "ND"
        r["coding_source"] = "not_coded"
        r["coding_evidence_url"] = r["coder_note"] = ""

# 2. compiler adjudication (disagreements, corrections to v0.6 facts, scope changes)
for a in adj:
    i, f, new = a["id"], a["field"], a["revised_value"]
    old = R[i].get(f, "")
    if old != new:
        R[i][f] = new
        change(i, f, old, new, a["reason"], a.get("evidence", ""), a.get("source_reference", ""))
        if f in CODED:
            R[i]["coding_source"] = "adjudicated"

# 2c. later edits in the live data file (fields of v0.6) override the baseline and are logged
ARCH = {r["id"]: r for r in csv.DictReader(open(ARCHIVE, encoding="utf-8"))} if ARCHIVE.exists() else {}
for i, cur in CURRENT.items():
    if i in ARCH:
        for f, v in cur.items():
            if f in R[i] and v != ARCH[i].get(f) and R[i][f] != v:   # edited in the live file since v0.6
                change(i, f, R[i][f], v, "Edited in data/fcged_actions.csv after v0.6")
                R[i][f] = v

# 2b. convention: no documented scheme -> target_jurisdictions is NA (not ND)
for r in rows:
    if r["crime_typology_primary"] == "none_documented" and r["target_jurisdictions"] == "ND":
        r["target_jurisdictions"] = "NA"

# 3. counterpart jurisdictions (union of documented roles, excluding the booking location)
for r in rows:
    s = []
    for f in ("customer_jurisdictions", "funds_origin", "funds_transit", "funds_destination", "bo_jurisdictions", "target_jurisdictions"):
        if r[f] not in ("ND", "NA", ""):
            s += r[f].split(";")
    own = set(r["enforcer_iso"].split(";"))
    s = [x for x in dict.fromkeys(s) if x not in own]
    r["counterpart_jurisdictions"] = ";".join(s) if s else "ND"

# 3b. reclassifications: v0.6 mechanism and linked jurisdictions vs the v1 coding, for every row where they differ
EQUIV = {"capital": {"cross_border_unspecified"}, "klepto": {"kleptocracy_grand_corruption"}, "tax": {"tax_secrecy_offshore"},
         "sanctions": {"sanctions_evasion"}, "cyber": {"cyber_crypto_state"}, "conflict": {"terrorism_conflict", "transnational_organised_crime"},
         "tbml": {"export_control_diversion"}}
for r in rows:
    if r["geo_mechanism_primary"] not in EQUIV.get(r["mechanism"], set()):
        change(r["id"], "mechanism (v0.6, superseded) -> geo_mechanism_primary", r["mechanism"], r["geo_mechanism_primary"],
               "Reclassified under the v1.0 codebook: only the channel the official source documents is coded"
               + (" (adjudicated)" if r["coding_source"] == "adjudicated" else ""),
               r["geo_evidence"][:300], r.get("coding_evidence_url", ""))
    old = set(filter(None, r["linked_iso"].split(";")))
    new = set(filter(None, r["counterpart_jurisdictions"].replace("ND", "").split(";")))
    if old != new:
        change(r["id"], "linked_iso (v0.6, superseded) -> counterpart_jurisdictions", r["linked_iso"] or "(blank)",
               r["counterpart_jurisdictions"], "Role-specific geography coded only from the official source; nationalities and inferred links removed",
               r["geo_evidence"][:300], r.get("coding_evidence_url", ""))

# 4. log every new field as an addition (original value = absent in v0.6)
for r in rows:
    for f in NEW:
        change(r["id"], f, "(new field)", r[f], "v1.0 schema: new field",
               "coder source reading" if f in CODED else "derived by build_v1.py",
               r.get("coding_evidence_url", "") if f in CODED else "")

cols = list(v06[0].keys())
cols = [c if c not in ("mechanism", "linked_jurisdictions", "linked_iso", "geo_context") else c for c in cols]
with open(OUT / "fcged_actions_v1.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=cols + NEW)
    w.writeheader(); w.writerows(rows)
with open(OUT / "fcged_cases_v1.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["case_id", "label", "case_type", "rows", "n_rows"])
    for c in CASES: w.writerow([c[0], c[1], c[2], ";".join(c[3]), len(c[3])])
with open(OUT / "fcged_changelog_v1.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["id", "field", "original_value", "revised_value", "reason", "evidence", "source_reference"])
    w.writeheader(); w.writerows(log)
V06F = set(v06[0].keys())
print("rows", len(rows), "| coded", sum(1 for r in rows if r["coding_source"] != "not_coded"),
      "| announcements", len(ann_key),
      "| changes to v0.6 fields", sum(1 for l in log if l["original_value"] != "(new field)" and l["field"] in V06F),
      "| adjudications of v1 fields", sum(1 for l in log if l["original_value"] != "(new field)" and l["field"] not in V06F and "superseded" not in l["field"]),
      "| reclassifications", sum(1 for l in log if "superseded" in l["field"]))
