"""Shared helpers for the human sign-off sheet (review/signoff.csv) and the release gate."""
import csv, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, REVIEW = ROOT / "data", ROOT / "review"
SIGNOFF = REVIEW / "signoff.csv"
EVIDENCE = DATA / "fcged_evidence.csv"
HASHED = ["action_date", "enforcer_agency", "subject", "amount", "currency", "amount_type", "primary_source_url"]
FIELDS = ["action_date", "amount", "subject"]
AUTO_FIELDS = FIELDS + ["amount_with_subject"]
OK_STATUS = {"matched", "not_applicable"}
AUTO_REVIEWER = "fcged-bot"
HUMAN_OK, AUTO_OK = "confirmed", "auto_confirmed"


def read(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def values_hash(a):
    """Fingerprint of the values a reviewer signs off. Any change voids the sign-off."""
    return hashlib.sha256("|".join(str(a.get(k, "")) for k in HASHED).encode()).hexdigest()[:12]


def evidence_by_row():
    out = {}
    for r in read(EVIDENCE):
        out.setdefault(r["id"], {})[r["field"]] = r
    return out


def current_values(a):
    return {"action_date": a["action_date"], "amount": a["amount"], "subject": a["subject"],
            "amount_with_subject": f"{a['amount']} | {a['subject']}"}


def auto_ok(a, ev, row_errors=()):
    """True when the machine evidence alone is strong enough to sign the row off:
    the row passes every content rule with nothing pending, and its date, amount and subject were all found
    word for word in the official source (date in the text, not only in the URL), with the amount in the same
    passage as the subject's name."""
    if row_errors:
        return False
    e = ev.get(a["id"], {})
    cur = current_values(a)
    for f in AUTO_FIELDS:
        if f not in e or e[f]["recorded_value"] != cur[f] or e[f]["status"] not in OK_STATUS:
            return False
        if not e[f].get("content_sha256") and "[kept from" not in e[f].get("quote", ""):
            return False
    return True


def row_status(a, ev, so):
    """signed_off (human) · auto_verified · machine_matched · needs_review · not_checked"""
    s = so.get(a["id"])
    if s and s.get("decision") == HUMAN_OK and s.get("values_hash") == values_hash(a):
        return "signed_off"
    if s and s.get("decision") == AUTO_OK and s.get("values_hash") == values_hash(a) and auto_ok(a, ev):
        return "auto_verified"
    e = ev.get(a["id"])
    if not e or any(f not in e for f in FIELDS):
        return "not_checked"
    current = {"action_date": a["action_date"], "amount": a["amount"], "subject": a["subject"]}
    if any(e[f]["recorded_value"] != current[f] for f in FIELDS):
        return "not_checked"
    return "machine_matched" if all(e[f]["status"] in OK_STATUS for f in FIELDS) else "needs_review"
