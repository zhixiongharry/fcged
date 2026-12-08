"""One-page monthly summary for the maintainer: what the bots did, what (if anything) needs a decision.

Reads the data, the evidence and sign-off files, the release gate and the v1.0 build, and writes
status_report.md. The Monthly summary workflow posts it as a GitHub issue (and closes last month's).
It never changes any data.

Usage:  python scripts/status_report.py   (optional env: MONITOR_ISSUES = lines "#12 Monthly check 2027-01: items to verify")
"""
import csv, json, os, subprocess, sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signoff_lib import DATA, ROOT, SIGNOFF, evidence_by_row, read, row_status  # noqa: E402
import validate  # noqa: E402

MIN_REVIEW, MIN_NEW_ROW = 2, 15   # minutes per row needing review / per new row to code (for the time estimate)


def gate():
    """Run the release gate quietly; return (passed, number of blocking items)."""
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_release.py")], capture_output=True, text=True,
                       env={k: v for k, v in os.environ.items() if k not in ("GITHUB_STEP_SUMMARY", "RELEASE_COUNTS")})
    blocking = 0
    for line in r.stdout.splitlines():
        if "blocking item" in line:
            try:
                blocking = int(line.split("·")[-1].strip().split()[0])
            except ValueError:
                pass
    return r.returncode == 0, blocking


def main():
    rel = json.loads((ROOT / "release.json").read_text())
    ver, status = rel["version"], rel.get("status", "")
    actions = read(DATA / "fcged_actions.csv")
    ev, so = evidence_by_row(), {r["id"]: r for r in read(SIGNOFF)}
    st = {a["id"]: row_status(a, ev, so) for a in actions}
    count = lambda k: sum(1 for v in st.values() if v == k)
    errs, pending = validate.check(actions)

    v1p = DATA / "v1.0-proposed" / "fcged_actions_v1.csv"
    v1 = read(v1p) if v1p.exists() else []
    in_scope = sum(1 for r in v1 if not r.get("inclusion_check", "").startswith("out")) if v1 else len(actions)
    not_coded = [r for r in v1 if r.get("coding_source") == "not_coded"]
    issues_csv = read(DATA / "v1.0-proposed" / "fcged_open_issues_v1.csv")
    open_issues = sum(1 for i in issues_csv if i.get("status", "open") == "open")

    passed, blocking = gate()
    review = [a for a in actions if st[a["id"]] in ("needs_review", "machine_matched")]
    unchecked = [a for a in actions if st[a["id"]] == "not_checked"]
    monitor = [l for l in os.environ.get("MONITOR_ISSUES", "").splitlines() if l.strip()]
    month = date.today().strftime("%B %Y")
    quarter_month = date.today().month in (1, 4, 7, 10)
    label = f"{ver}" + (f" ({status})" if status else "")
    nxt = ver if status else f"{ver.split('.')[0]}.{int(ver.split('.')[1]) + 1}"

    # bottom line
    if passed and status:
        bottom = (f"All rows are verified. Version {ver} is still marked **{status}**: once you finish the 40-action "
                  f"author check, remove `\"status\"` from release.json and press **Publish release** to get the DOI.")
    elif passed:
        bottom = f"All rows are verified. **Ready to publish v{nxt}**" + (" (quarter month)." if quarter_month else " whenever you choose.")
    else:
        why = ("mostly rows the bot has not checked yet (it does so automatically)" if len(unchecked) >= len(review)
               else "mostly rows waiting for your sign-off (list below)")
        bottom = f"Not yet releasable: {blocking} blocking item(s), {why}."

    todo, minutes = [], 0
    if monitor:
        todo.append("**New actions found by the monitor.** For each real AML/sanctions action from FCA, HKMA or MAS, "
                    "add a row to `data/fcged_actions.csv` (or paste the link into Claude to draft it), then close the issue:\n"
                    + "\n".join(f"   - {m}" for m in monitor))
        minutes += 10
    if review:
        todo.append(f"**Sign off {len(review)} row(s)** the bot could not confirm word for word. Open `review/signoff.csv`, "
                    "filter `decision` to blanks, check each source and fill in `decision`, `reviewer`, `reviewed_on`:\n"
                    + "\n".join(f"   - {a['id']} · {a['subject'][:60]} · {a['primary_source_url']}" for a in review[:15])
                    + (f"\n   - … and {len(review) - 15} more" if len(review) > 15 else ""))
        minutes += MIN_REVIEW * len(review)
    if unchecked:
        todo.append(f"**{len(unchecked)} row(s) not yet checked by the bot** (new or edited). Nothing to do: the next "
                    "Capture evidence run (3rd of the month) checks them. To run it now: Actions → Capture evidence → Run workflow.")
    if not_coded:
        todo.append(f"**Code {len(not_coded)} new row(s) for v1.0** (they show as 'Not coded' on the site). Paste their "
                    "source links into Claude to draft the coding, then add it to `data/v1.0-proposed/coding/`:\n"
                    + "\n".join(f"   - {r['id']} · {r['subject'][:60]}" for r in not_coded[:15]))
        minutes += MIN_NEW_ROW * len(not_coded)
    if errs or pending:
        todo.append(f"**Fix {len(errs) + len(pending)} content issue(s)** (the build lists them; most are 'Pending verification' notes):\n"
                    + "\n".join(f"   - {x}" for x in (errs + pending)[:10]))
        minutes += 5 * len(errs + pending)
    if passed and not status and quarter_month:
        todo.append(f"**Publish v{nxt}**: bump `version` to {nxt} and `release_date` in release.json, add a changelog line, "
                    "then Actions → Publish release → Run workflow.")
        minutes += 10

    L = [f"# FCGED monthly summary: {month}", "", f"**Bottom line.** {bottom}", "",
         "## At a glance", "", "| | |", "|---|---|",
         f"| Version on the site | {label} |",
         f"| Actions in the database | {len(actions)} ({in_scope} in scope) |",
         f"| Verified automatically (date, amount and subject found in the official source) | {count('auto_verified')} |",
         f"| Signed off by you | {count('signed_off')} |",
         f"| Waiting for your sign-off | {len(review)} |",
         f"| Not yet checked by the bot | {len(unchecked)} |",
         f"| New rows not yet coded for v1.0 | {len(not_coded)} |",
         f"| Release gate | {'PASS' if passed else f'FAIL ({blocking} blocking)'} |",
         f"| Open data issues (v1.0 log) | {open_issues} |", "",
         f"## Your to-do this month" + (f" (about {minutes} min)" if minutes else ""), ""]
    L += ([f"{n}. {t}" for n, t in enumerate(todo, 1)] if todo else ["Nothing to do this month. The bots checked everything."])
    L += ["", "---", "_Written by the Monthly summary workflow. It changes no data; close this issue once you have read it._"]
    out = "\n".join(L)
    (ROOT / "status_report.md").write_text(out, encoding="utf-8")
    print(out)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(out + "\n")


if __name__ == "__main__":
    main()
