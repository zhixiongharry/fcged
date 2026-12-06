"""Apply adjudicated full-check results to data/fcged_actions.csv and write the full verification file."""
import csv, glob, collections

REPO = "/home/claude/repo/fcged/data/"
TODAY = "2026-12-06"
rows = list(csv.DictReader(open(REPO + "fcged_actions.csv", encoding="utf-8")))
cols = list(rows[0].keys())
R = {r["id"]: r for r in rows}
orig = {i: dict(r) for i, r in R.items()}

flags = []
for f in sorted(glob.glob("/home/claude/check/out_batch*.csv")):
    for r in csv.DictReader(open(f, encoding="utf-8")):
        flags.append({k: (v or "") for k, v in r.items() if k})

log = collections.defaultdict(list)   # id -> list of change descriptions
def setf(i, field, val, why):
    if R[i][field] != val:
        log[i].append(f"{field}: '{R[i][field]}' -> '{val}' ({why})")
        R[i][field] = val
def note(i, txt):
    R[i]["notes"] = (R[i]["notes"].rstrip(". ") + ". " if R[i]["notes"] else "") + txt
    log[i].append("note added")

SKIP = {("FCGED-0100", "primary_source_url")}          # trailing slash only
MANUAL = {"FCGED-0022", "FCGED-0027", "FCGED-0037", "FCGED-0073", "FCGED-0090"}

# 1. Generic FIX lines: take the official-source value
for x in flags:
    i, fld = x["id"], x["field"]
    if x["verdict"] != "FIX" or (i, fld) in SKIP or i in MANUAL or fld == "all":
        continue
    setf(i, fld, x["source_value"], "full check")

# URL changes that also change the publishing body
for i, name in {"FCGED-0009": "Federal Court of Australia ([2018] FCA 930)",
                "FCGED-0021": "Federal Court of Australia ([2023] FCA 782)",
                "FCGED-0107": "Monetary Authority of Singapore (Enforcement Report 2019-2020)",
                "FCGED-0110": "Monetary Authority of Singapore (Enforcement Report 2019-2020)"}.items():
    setf(i, "source_name", name, "source changed")

# 2. Queries and manual decisions
setf("FCGED-0001", "primary_source_url", "https://www.justice.gov/opa/pr/2009/February/09-tax-136.html", "verified DOJ page")
setf("FCGED-0004", "primary_source_url", "https://www.justice.gov/opa/pr/2014/June/14-ag-686.html", "verified DOJ page (30 Jun 2014)")
setf("FCGED-0006", "action_type", "Notice of intent: withdrawal of merchant bank status + financial penalty (later finalised)", "MAS release of 24 May 2016")
setf("FCGED-0012", "conduct_period", "2007-2011 (DOJ, Dubai branch); Jun 2009-May 2014 (OFAC apparent violations)", "two scopes in one resolution")
setf("FCGED-0024", "notes", "Total of about US$3.09bn stated in the Federal Reserve release of 10 Oct 2024 (https://www.federalreserve.gov/newsevents/pressreleases/enforcement20241010a.htm); DOJ portion US$1,886.9m per the DOJ release.", "official source for total")
setf("FCGED-0028", "conduct_period", R["FCGED-0028"]["conduct_period"] + "; US-customer accounts Nov 2017-Oct 2023", "MAS release")
setf("FCGED-0028", "linked_jurisdictions", "United States", "MAS release names US-customer breaches")
setf("FCGED-0028", "linked_iso", "USA", "MAS release")
note("FCGED-0021", "Legal entities: Crown Melbourne Limited (AUD 300m) and Burswood Nominees Ltd as trustee for the Burswood Property Trust t/a Crown Perth (AUD 150m)")
setf("FCGED-0057", "subject", "Oversea-Chinese Banking Corporation Limited (OCBC Singapore)", "legal name; MAS writes 'OCBC Singapore'")
setf("FCGED-0086", "typology", R["FCGED-0086"]["typology"] + "; repeated breaches of the Aug 2020 voluntary requirement (VREQ) restricting onboarding of high-risk customers", "Final Notice")
note("FCGED-0111", "GSSP also paid US$61m to Malaysian authorities under the conditional warning (US$183m in total)")
note("FCGED-0113", "FCA press release headline gives GBP 147,190,276; the Final Notice imposes GBP 147,190,200 (rounded), recorded here")
setf("FCGED-0113", "amount_type", "Financial penalty (FCA component of ~US$475m global resolution with DOJ, SEC and FINMA); excludes US$200m debt-forgiveness undertaking", "press release")
note("FCGED-0119", "Offences period per FCA press release")

# day-precision dates found only in non-official sources -> month precision
for i, day, src in [("FCGED-0109", "22 Jul 2020", "MAS confirms July 2020 (parliamentary reply, 3 Nov 2021)"),
                    ("FCGED-0041", "18 Feb 2019", "SFC release page not machine-readable"),
                    ("FCGED-0045", "15 Mar 2021", "SFC release page not machine-readable")]:
    setf(i, "action_date", R[i]["action_date"][:7], "day not confirmed on an official page")
    note(i, f"Day ({day}) reported by non-official sources only; {src}")
note("FCGED-0093", "Day (29 Sep 2026) reported by non-official sources only; SFC release page not machine-readable")

# cum-ex rows: source names the reclaim jurisdictions
for i, names, iso in [("FCGED-0112", "Denmark; Belgium", "DNK;BEL"), ("FCGED-0114", "Denmark; Belgium; UAE", "DNK;BEL;ARE"),
                      ("FCGED-0125", "Denmark; Belgium", "DNK;BEL"), ("FCGED-0131", "Denmark; UAE", "DNK;ARE"),
                      ("FCGED-0132", "Denmark; Belgium", "DNK;BEL"), ("FCGED-0141", "Denmark; Belgium; UAE", "DNK;BEL;ARE")]:
    if not R[i]["linked_iso"]:
        setf(i, "linked_jurisdictions", names, "named in FCA release")
        setf(i, "linked_iso", iso, "named in FCA release")

# S$3bn case (SPF)
i = "FCGED-0022"
setf(i, "action_date", "2023-08-16", "SPF release date; 15 Aug was the raid")
setf(i, "subject", "10 foreign nationals (Aug 2023 money laundering case)", "neutral label")
setf(i, "amount", "1000", "SPF release of 16 Aug 2023")
setf(i, "amount_type", "Assets seized or frozen at announcement (approx.)", "SPF release")
setf(i, "typology", "Proceeds of overseas organised crime incl. scams and unlawful online gambling; forged documents to substantiate source of funds", "SPF release")
setf(i, "linked_jurisdictions", "None coded (nationalities: Cyprus, Türkiye, Cambodia, Vanuatu, China; not flow jurisdictions)", "SPF release")
setf(i, "source_name", "Singapore Police Force", "source changed")
setf(i, "primary_source_url", "https://www.police.gov.sg/Media-Hub/News/2023/20230816_10_Foreign_Nationals_Offences_Forgery_Money_Launder_Est_1_Bil_Assets", "old PDF returns 404")
setf(i, "notes", "All 10 convicted in 2024. SPF release of 18 Nov 2024: S$944m surrendered by the 10 and about S$1.85bn by 15 of 17 other persons (https://www.police.gov.sg/Media-Hub/News/2024/20241118_surrender_to_the_state_of_assets_seized_in_major_anti_money_laundering_operation).", "official totals")

# Server case: amount only in news -> not coded
i = "FCGED-0027"
for fld in ("amount", "currency", "amount_type"):
    setf(i, fld, "", "figure not in any official source")
setf(i, "conduct_period", "Nov 2023-Feb 2025", "SPF release of 1 Jul 2026")
setf(i, "source_name", "Singapore Police Force", "source changed")
setf(i, "primary_source_url", "https://www.police.gov.sg/media-hub/news/2025/02/20250227_three_men_to_be_charged_for_fraud_by_false_representation", "SPF release")
setf(i, "notes", "Charges only; no conviction recorded. A transaction value of about US$390m was reported from court proceedings in the news but is not in an official source, so it is not coded.", "1B value removed")

# CBUAE CRS/FATCA: amount missing
i = "FCGED-0073"
setf(i, "amount", "2.621", "CBUAE release")
setf(i, "currency", "AED", "CBUAE release")
setf(i, "amount_type", "Financial sanctions (aggregate across 5 banks and 2 insurers)", "CBUAE release")
setf(i, "primary_source_url", "https://centralbank.ae/media/4vmerf0u/cbuae-imposes-financial-sanctions-on-5-banks-and-2-insurance-companies-en.pdf", "specific release")

# BaFin: named entity
i = "FCGED-0090"
setf(i, "subject", "J.P. Morgan SE", "named in BaFin measure notice")
setf(i, "action_date", "2025-11-06", "BaFin publication date")
setf(i, "source_name", "BaFin", "source changed")
setf(i, "primary_source_url", "https://www.bafin.de/SharedDocs/Veroeffentlichungen/DE/Massnahmen/60b_KWG_84_WpIG_und_57_GwG/meldung_2025_11_06_jp_morgan_se_en.html", "dedicated notice")
setf(i, "notes", "Notice final since 30 Oct 2025. BaFin Annual Report 2025 describes it as 'a credit institution' and links to this notice.", "corrected")

# Prince Group: split DOJ forfeiture into its own row
i = "FCGED-0037"
setf(i, "enforcer_agency", "OFAC / UK FCDO", "designation only")
setf(i, "action_type", "Sanctions designation (TCO)", "designation only")
for fld in ("amount", "currency", "amount_type"):
    setf(i, fld, "", "amount belongs to DOJ action (FCGED-0152)")
setf(i, "notes", "Same-day DOJ indictment and civil forfeiture complaint recorded separately as FCGED-0152.", "split")
new = {c: "" for c in cols}
new.update({"id": "FCGED-0152", "action_date": "2025-10-14", "enforcer_country": "US", "enforcer_iso": "USA",
            "enforcer_agency": "DOJ (EDNY / National Security Division)", "action_type": "Indictment + civil forfeiture complaint",
            "subject": "Chen Zhi (Prince Group chairman); ~127,271 BTC in rem", "subject_type": "Individuals", "subject_hq": "Cambodia",
            "amount": "15000", "currency": "USD", "amount_type": "Forfeiture complaint value (~127,271 BTC, approx., at announcement)",
            "mechanism": "conflict", "typology": "Forced-labour scam compounds; laundering of scam proceeds via crypto",
            "linked_jurisdictions": "Cambodia", "linked_iso": "KHM", "conduct_period": "to 2025",
            "geo_context": R["FCGED-0037"]["geo_context"], "source_tier": "1A", "source_name": "U.S. Department of Justice",
            "primary_source_url": "https://www.justice.gov/opa/pr/chairman-prince-group-indicted-operating-cambodian-forced-labor-scam-compounds-engaged",
            "notes": "Same-day action alongside the OFAC/FCDO designations (FCGED-0037). Value as stated by DOJ at announcement. Do not sum with FCGED-0037.",
            "scope_status": "selected"})
rows.append(new); R["FCGED-0152"] = new
log["FCGED-0152"].append("new row split from FCGED-0037")

# provenance fields for changed URLs
for i, r in R.items():
    if i in orig and r["primary_source_url"] != orig[i]["primary_source_url"] or i == "FCGED-0152":
        r["date_accessed"] = TODAY
        r["archive_url"] = "https://web.archive.org/web/*/" + r["primary_source_url"]
    if i in log:
        r["date_accessed"] = TODAY

with open(REPO + "fcged_actions.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)

# verification file: one line per row
ev = collections.defaultdict(str)
verd = collections.defaultdict(set)
for x in flags:
    verd[x["id"]].add(x["verdict"])
    if x["evidence_url"] and not ev[x["id"]]:
        ev[x["id"]] = x["evidence_url"]
vcols = ["id", "action_date", "enforcer_agency", "subject", "amount", "currency", "fields_checked", "outcome", "changes", "evidence_url", "checked_on", "checked_by"]
out = []
for r in rows:
    i = r["id"]
    ch = [c for c in log.get(i, []) if c != "note added"]
    if i == "FCGED-0152":
        outcome = "added (split from FCGED-0037)"
    elif ch:
        outcome = "corrected"
    elif log.get(i):
        outcome = "matched; note added"
    else:
        outcome = "matched"
    out.append({"id": i, "action_date": r["action_date"], "enforcer_agency": r["enforcer_agency"], "subject": r["subject"],
                "amount": r["amount"], "currency": r["currency"],
                "fields_checked": "date; enforcer; subject; amount; currency; amount_type; action_type; typology; linked_jurisdictions; conduct_period; source URL",
                "outcome": outcome, "changes": " | ".join(log.get(i, [])), "evidence_url": ev[i] or r["primary_source_url"],
                "checked_on": "2026-12-06", "checked_by": "Fresh AI checker without access to build notes; flags adjudicated by compiler. Not a human second coder."})
with open(REPO + "fcged_verification.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=vcols); w.writeheader(); w.writerows(out)

# summary
core = {"action_date", "enforcer_agency", "subject", "amount", "currency", "amount_type"}
print("rows", len(rows), collections.Counter(o["outcome"] for o in out))
fc = collections.Counter()
for i, cs in log.items():
    for c in cs:
        fc[c.split(":")[0]] += 1
print(fc.most_common())
for i, cs in sorted(log.items()):
    if any(c.split(":")[0] in core for c in cs):
        print(i, [c[:110] for c in cs if c.split(":")[0] in core])
