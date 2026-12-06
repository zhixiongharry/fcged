"""Content rules for data/fcged_actions.csv.

Every build runs these checks; any failure stops the build, so a bad row can never reach the website
or a release. Run on its own with:  python scripts/validate.py
"""
import csv, json, re, sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

REQUIRED = ["id", "action_date", "enforcer_country", "enforcer_iso", "enforcer_agency", "action_type", "subject",
            "subject_type", "mechanism", "typology", "conduct_period", "source_tier", "source_name",
            "primary_source_url", "date_accessed", "scope_status"]
MECHANISMS = {"capital", "klepto", "tax", "sanctions", "cyber", "conflict", "tbml"}
CURRENCIES = {"USD", "GBP", "EUR", "SGD", "HKD", "AED", "AUD", "SEK", "CHF", "JPY", "CNY", "CAD", "NOK", "DKK", "MYR", "INR"}
CENSUS_ENFORCERS = {"FCA", "HKMA", "MAS"}
# Words that mean a value was never filled in or still needs checking.
PLACEHOLDER = re.compile(r"\bsee (source|final notice|decision notice|release|notice|press release)\b|\btbd\b|\btbc\b|"
                         r"\bto confirm\b|\bto be confirmed\b|\bplaceholder\b|\(licensed corporation\)|\bshort name\b|"
                         r"\?\?|\bxxx\b|\blorem\b", re.I)
FULL_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
ANY_DATE = re.compile(r"\d{4}(-\d{2}(-\d{2})?)?")
# The one allowed marker for a value still being checked. It passes the website build but blocks a release.
PENDING = re.compile(r"\bpending verification\b", re.I)
NOT_STATED = "Not stated in source"


def load_domains():
    out = []
    for line in (DATA / "official_domains.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#")[0].strip().lower()
        if line:
            out.append(line)
    return out


def official(url, domains):
    host = urlparse(url).netloc.lower().split(":")[0]
    return any(host == d or host.endswith("." + d) for d in domains)


def parse_date(s):
    p = [int(x) for x in s.split("-")]
    return date(p[0], p[1] if len(p) > 1 else 1, p[2] if len(p) > 2 else 1)


def check(actions, today=None):
    """Return (errors, pending): lists of 'ID: message'. Errors stop every build; pending items stop a release."""
    today = today or date.today()
    domains = load_domains()
    iso_ok = set(json.loads((ROOT / "site" / "iso.json").read_text()).keys())
    errs, pending, seen_ids, seen_keys = [], [], set(), {}
    for a in actions:
        i = a.get("id", "?")
        e = lambda msg: errs.append(f"{i}: {msg}")
        if not re.fullmatch(r"FCGED-\d{4}", i):
            e("id must look like FCGED-0001")
        if i in seen_ids:
            e("duplicate id")
        seen_ids.add(i)
        for f in REQUIRED:
            if not (a.get(f) or "").strip():
                e(f"{f} is empty")
        for f, v in a.items():
            if v and PENDING.search(v):
                pending.append(f"{i}: {f} is marked 'Pending verification'")
            if v and PLACEHOLDER.search(v):
                e(f"{f} contains placeholder or unresolved wording: {PLACEHOLDER.search(v).group(0)!r}")
        d = a.get("action_date", "")
        if not ANY_DATE.fullmatch(d):
            e(f"action_date {d!r} is not YYYY-MM-DD (or YYYY-MM)")
        else:
            if parse_date(d) > today:
                e("action_date is in the future")
            if not FULL_DATE.fullmatch(d) and "date precision" not in a.get("notes", "").lower():
                e("partial action_date needs a 'Date precision: …' explanation in notes")
        if a.get("date_accessed") and not FULL_DATE.fullmatch(a["date_accessed"]):
            e("date_accessed must be YYYY-MM-DD")
        if a.get("source_tier") != "1A":
            e("source_tier must be 1A: coded values may only rest on official sources")
        url = a.get("primary_source_url", "")
        if not url.startswith("https://"):
            e("primary_source_url must start with https://")
        elif not official(url, domains):
            e(f"primary_source_url domain {urlparse(url).netloc!r} is not in data/official_domains.txt")
        amt, cur, typ = a.get("amount", ""), a.get("currency", ""), a.get("amount_type", "")
        if amt:
            try:
                if float(amt) <= 0:
                    e("amount must be positive")
            except ValueError:
                e(f"amount {amt!r} is not a number (amounts are in millions)")
            if cur not in CURRENCIES:
                e(f"currency {cur!r} is not an allowed ISO code")
            if not typ:
                e("amount_type is required when amount is given")
        elif cur or typ:
            e("currency/amount_type given without an amount")
        if a.get("mechanism") not in MECHANISMS:
            e(f"mechanism {a.get('mechanism')!r} not in {sorted(MECHANISMS)}")
        if a.get("scope_status") not in ("census", "selected"):
            e("scope_status must be census or selected")
        if a.get("scope_status") == "census" and a.get("enforcer_agency") not in CENSUS_ENFORCERS:
            e("census rows must have enforcer_agency FCA, HKMA or MAS")
        cp = a.get("conduct_period", "")
        if not (re.search(r"\d{4}", cp) or cp.startswith(NOT_STATED) or PENDING.search(cp)):
            e(f"conduct_period must contain a year, or read '{NOT_STATED}' or 'Pending verification'")
        for code in filter(None, a.get("linked_iso", "").split(";")):
            if not re.fullmatch(r"[A-Z]{3}", code):
                e(f"linked_iso {code!r} is not ISO alpha-3")
            elif code not in iso_ok:
                e(f"linked_iso {code!r} missing from site/iso.json (map would drop it)")
        if "unnamed" in a.get("subject", "").lower() and "unit rule" not in a.get("notes", "").lower():
            e("unnamed subject needs the unit-rule note")
        key = (a.get("enforcer_agency"), a.get("subject"), d)
        if key in seen_keys:
            e(f"same enforcer, subject and date as {seen_keys[key]}")
        seen_keys[key] = i
    return errs, pending


def main():
    with open(DATA / "fcged_actions.csv", encoding="utf-8") as f:
        actions = list(csv.DictReader(f))
    errs, pending = check(actions)
    if pending:
        print(f"{len(pending)} item(s) pending verification (allowed on the website, blocked for a release):")
        print("\n".join("  " + x for x in pending))
    if errs:
        print(f"{len(errs)} problem(s) in data/fcged_actions.csv:")
        print("\n".join("  " + x for x in errs))
        sys.exit(1)
    print(f"OK: {len(actions)} rows pass all content rules")


if __name__ == "__main__":
    main()
