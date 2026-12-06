"""Offline tests for the evidence matcher and the content rules. Runs before every build.
Usage:  python scripts/selftest.py
"""
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_lib import find_amount, find_amount_near_subject, find_date, find_subject, html_to_text  # noqa: E402
import validate  # noqa: E402

FAILS = []


def expect(name, got, want):
    if got != want:
        FAILS.append(f"{name}: got {got!r}, want {want!r}")


# --- dates in the formats regulators use
T = {
    "mas": "Singapore, 25 May 2026 … The Monetary Authority of Singapore (MAS) has imposed a composition penalty of $300,000 on Padang Trust (Singapore) Pte. Ltd.",
    "fca": "Press Releases First published: 08/07/2025 Last updated: 08/07/2025 The FCA has fined Monzo Bank Limited £21,091,300 for failures.",
    "hkma": "31 July 2015 The Monetary Authority (MA) has taken disciplinary action against State Bank of India, Hong Kong Branch and ordered a pecuniary penalty of HK$7.5 million.",
    "us": "WASHINGTON — October 10, 2024 TD Bank pleaded guilty. Penalties total approximately $3.09 billion.",
    "bafin": "Datum: 06.11.2025 Die BaFin hat gegen die J.P. Morgan SE eine Geldbuße in Höhe von 45.000.000 Euro festgesetzt.",
    "bafin_mio": "Die BaFin hat ein Bußgeld in Höhe von 4,25 Mio. Euro gegen die N26 Bank GmbH festgesetzt. 29. September 2021",
    "cbuae": "CBUAE imposes financial sanctions on 5 banks and 2 insurance companies. 25 March 2025. Financial sanctions totalling AED 2,621,000.",
    "spf": "16 August 2023 … assets worth an estimated S$1 billion have been seized or frozen.",
    "fca_big": "The FCA has fined Credit Suisse £147,190,200 (US$200,664,504) for serious financial crime due diligence failings.",
    "mas_m": "MAS imposed a penalty of S$13.3m on BSI Bank Limited.",
}
expect("date mas", find_date(T["mas"], "2026-05-25")[0], "matched")
expect("date fca dd/mm", find_date(T["fca"], "2025-07-08")[0], "matched")
expect("date hkma", find_date(T["hkma"], "2015-07-31")[0], "matched")
expect("date us", find_date(T["us"], "2024-10-10")[0], "matched")
expect("date bafin numeric", find_date(T["bafin"], "2025-11-06")[0], "matched")
expect("date german words", find_date(T["bafin_mio"], "2021-09-29")[0], "matched")
expect("date month only", find_date(T["mas"], "2026-05")[0], "matched")
expect("wrong day not matched", find_date(T["spf"], "2023-08-15")[0], "not_found")
expect("date in url", find_date("no date here", "2025-11-06", "https://www.bafin.de/x/meldung_2025_11_06_jp.html")[0], "matched_in_url")
expect("hkma url", find_date("no date", "2015-07-31", "https://www.hkma.gov.hk/eng/news/2015/07/20150731-5/")[0], "matched_in_url")

# --- amounts (recorded in millions)
expect("amt S$300,000", find_amount(T["mas"], "0.3")[0], "matched")
expect("amt £21,091,300", find_amount(T["fca"], "21.0913")[0], "matched")
expect("amt HK$7.5 million", find_amount(T["hkma"], "7.5")[0], "matched")
expect("amt $3.09 billion", find_amount(T["us"], "3090")[0], "matched")
expect("amt 45.000.000 Euro", find_amount(T["bafin"], "45")[0], "matched")
expect("amt 4,25 Mio.", find_amount(T["bafin_mio"], "4.25")[0], "matched")
expect("amt AED 2,621,000", find_amount(T["cbuae"], "2.621")[0], "matched")
expect("amt S$1 billion", find_amount(T["spf"], "1000")[0], "matched")
expect("amt £147,190,200", find_amount(T["fca_big"], "147.1902")[0], "matched")
expect("amt S$13.3m", find_amount(T["mas_m"], "13.3")[0], "matched")
expect("wrong amount not matched", find_amount(T["mas_m"], "13.5")[0], "not_found")
expect("3000 vs S$1bn not matched", find_amount(T["spf"], "3000")[0], "not_found")
expect("no amount", find_amount(T["mas"], "")[0], "not_applicable")
expect("bare year not an amount", find_amount("In 2023 the bank paid 2,000 fines", "0.002")[0], "not_found")

# --- subjects
expect("subj legal name", find_subject(T["fca"], "Monzo Bank Limited")[0], "matched")
expect("subj bracket alias", find_subject("MAS penalised OCBC Singapore $600,000.", "Oversea-Chinese Banking Corporation Limited (OCBC Singapore)")[0], "matched")
expect("subj J.P. Morgan", find_subject(T["bafin"], "J.P. Morgan SE")[0], "matched")
expect("subj wrong firm", find_subject(T["fca"], "Starling Bank Limited")[0], "not_found")
expect("subj unnamed", find_subject(T["cbuae"], "Unnamed exchange house")[0], "not_applicable")
expect("subj counted group", find_subject(T["spf"], "10 foreign nationals (Aug 2023 money laundering case)")[0], "not_applicable")
expect("subj liquidation suffix", find_subject("The FCA fined Bastion Capital London Limited £2.45m", "Bastion Capital London Limited (in liquidation)")[0], "matched")

# --- amount must sit next to the subject (joint releases)
J = ("MAS penalised 9 firms. DBS Bank Ltd was fined $2.6 million for weak controls. " + "Filler text. " * 60 +
     "UOB Kay Hian Private Limited was fined $1.1 million for failures.")
expect("amount next to subject", find_amount_near_subject(J, "1.1", "UOB Kay Hian Private Limited")[0], "matched")
expect("other firm's amount rejected", find_amount_near_subject(J, "2.6", "UOB Kay Hian Private Limited")[0], "not_found")
expect("unnamed subject n/a", find_amount_near_subject(J, "2.6", "Unnamed bank")[0], "not_applicable")

# --- html
expect("html strips scripts", "var x" in html_to_text("<p>Fine</p><script>var x=1</script>"), False)

# --- content rules
base = {"id": "FCGED-9999", "action_date": "2024-01-02", "enforcer_country": "SG", "enforcer_iso": "SGP",
        "enforcer_agency": "MAS", "action_type": "Composition penalty", "subject": "Example Pte Ltd",
        "subject_type": "Bank", "mechanism": "capital", "typology": "CDD failures", "conduct_period": "2019-2021",
        "source_tier": "1A", "source_name": "MAS", "primary_source_url": "https://www.mas.gov.sg/x",
        "date_accessed": "2026-12-01", "scope_status": "census", "amount": "1.2", "currency": "SGD",
        "amount_type": "Composition penalty", "linked_iso": "", "notes": ""}
today = date(2026, 12, 6)
expect("clean row passes", validate.check([base], today), ([], []))
bad = lambda **kw: validate.check([dict(base, **kw)], today)[0]
expect("placeholder caught", bool(bad(conduct_period="see source")), True)
expect("to confirm caught", bool(bad(notes="Day to confirm")), True)
expect("non-official domain caught", bool(bad(primary_source_url="https://www.reuters.com/x")), True)
expect("1B tier caught", bool(bad(source_tier="1B")), True)
expect("amount w/o currency caught", bool(bad(currency="")), True)
expect("future date caught", bool(bad(action_date="2027-01-01")), True)
expect("partial date needs note", bool(bad(action_date="2024-01")), True)
expect("partial date with note ok", bad(action_date="2024-01", notes="Date precision: month."), [])
expect("census outside FCA/HKMA/MAS caught", bool(bad(enforcer_agency="SFC")), True)
expect("not stated allowed", bad(conduct_period="Not stated in source"), [])
expect("pending blocks release only", validate.check([dict(base, conduct_period="Pending verification")], today)[1] != [], True)

if FAILS:
    print("SELFTEST FAILED")
    print("\n".join("  " + f for f in FAILS))
    sys.exit(1)
print("Selftest OK")
