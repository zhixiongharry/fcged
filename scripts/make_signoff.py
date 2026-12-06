"""Create or refresh review/signoff.csv: one line per action for a human reviewer.

Each line shows the coded values, the source link and the verbatim evidence the machine found. The reviewer
opens the source, checks the values, and fills in:
  decision      confirmed | needs_fix
  reviewer      name or initials
  reviewed_on   YYYY-MM-DD
  reviewer_note required when any machine check is not 'matched' (say where you found it, e.g. 'PDF p.3'),
                and for needs_fix (say what is wrong and the correct value)

Automatic sign-off: a row with no human decision is signed off by fcged-bot (decision auto_confirmed) when the
machine evidence is strong (see signoff_lib.auto_ok). It is re-assessed on every run and withdrawn if the evidence
no longer holds. A human decision (confirmed / needs_fix) always overrides the bot.

Existing human sign-offs are kept as long as the signed values are unchanged (values_hash). If a value or the
source link changes, that row's sign-off is cleared and must be redone.
Usage:  python scripts/make_signoff.py
"""
import csv, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from datetime import date  # noqa: E402
from signoff_lib import (AUTO_OK, AUTO_REVIEWER, DATA, FIELDS, HUMAN_OK, REVIEW, SIGNOFF, auto_ok,  # noqa: E402
                         evidence_by_row, read, values_hash)
import validate  # noqa: E402

COLS = ["id", "enforcer_agency", "subject", "action_date", "amount", "currency", "amount_type", "primary_source_url",
        "machine_check", "date_quote", "amount_quote", "subject_quote", "values_hash",
        "decision", "reviewer", "reviewed_on", "reviewer_note"]
LABEL = {"action_date": "date", "amount": "amount", "subject": "subject", "amount_with_subject": "amount next to subject"}


def main():
    actions = read(DATA / "fcged_actions.csv")
    ev = evidence_by_row()
    prev = {r["id"]: r for r in read(SIGNOFF)}
    errs, pending = validate.check(actions)
    flagged = {x.split(":")[0] for x in errs + pending}
    today = date.today().isoformat()
    out, kept, voided, auto = [], 0, 0, 0
    for a in actions:
        e = ev.get(a["id"], {})
        checks = " | ".join(f"{LABEL[f]}: {e[f]['status'] if f in e else 'not_checked'}" for f in LABEL)
        row = {k: a[k] for k in ["id", "enforcer_agency", "subject", "action_date", "amount", "currency", "amount_type",
                                 "primary_source_url"]}
        row.update({"machine_check": checks,
                    "date_quote": e.get("action_date", {}).get("quote", ""),
                    "amount_quote": e.get("amount", {}).get("quote", ""),
                    "subject_quote": e.get("subject", {}).get("quote", ""),
                    "values_hash": values_hash(a), "decision": "", "reviewer": "", "reviewed_on": "", "reviewer_note": ""})
        p = prev.get(a["id"])
        if p and p.get("decision") == AUTO_OK:
            p = None  # the bot's sign-off is re-assessed from scratch on every run
        if p and p.get("decision"):
            if p.get("values_hash") == row["values_hash"]:
                for k in ("decision", "reviewer", "reviewed_on", "reviewer_note"):
                    row[k] = p.get(k, "")
                kept += 1
            else:
                row["reviewer_note"] = (f"[Sign-off voided: values changed after {p.get('decision')} by "
                                        f"{p.get('reviewer')} on {p.get('reviewed_on')}. Re-check.] ") + p.get("reviewer_note", "")
                voided += 1
        if not row["decision"] and auto_ok(a, ev, a["id"] in flagged):
            was = prev.get(a["id"], {})
            same = was.get("decision") == AUTO_OK and was.get("values_hash") == row["values_hash"]
            row.update({"decision": AUTO_OK, "reviewer": AUTO_REVIEWER,
                        "reviewed_on": was.get("reviewed_on") if same else today,
                        "reviewer_note": "Automatic: date, amount and subject found word for word in the official "
                                         "source, the amount in the same passage as the subject; row passes all content rules."
                                         + (" " + row["reviewer_note"] if row["reviewer_note"] else "")})
            auto += 1
        out.append(row)
    REVIEW.mkdir(exist_ok=True)
    with open(SIGNOFF, "w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel opens UTF-8 correctly
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out)
    human = sum(1 for r in out if r["decision"] == HUMAN_OK)
    todo = sum(1 for r in out if not r["decision"])
    print(f"review/signoff.csv: {len(out)} rows · {auto} signed off automatically · {human} by a reviewer · "
          f"{todo} need a reviewer · {kept} human sign-offs kept · {voided} voided")


if __name__ == "__main__":
    main()
