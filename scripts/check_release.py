"""Release gate. A release (and its DOI) is created only if every check here passes.

  1. Every content rule in validate.py passes, with nothing marked 'Pending verification'.
  2. Every row has machine evidence captured for its current date, amount and subject.
  3. Every row is signed off in review/signoff.csv, by a reviewer (confirmed) or automatically
     (auto_confirmed, re-checked here against the strict machine-evidence test), and the signed values are still
     the current values.
  4. Any field the machine could not match carries a reviewer_note saying where it was verified.
  5. No row is marked needs_fix.

Usage:  python scripts/check_release.py      (exit code 1 = not releasable; the report says why)
"""
import os, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from signoff_lib import (AUTO_FIELDS, AUTO_OK, DATA, FIELDS, HUMAN_OK, OK_STATUS, SIGNOFF, auto_ok,  # noqa: E402
                         current_values, evidence_by_row, read, values_hash)
import validate  # noqa: E402


def main():
    actions = read(DATA / "fcged_actions.csv")
    errs, pending = validate.check(actions)
    ev = evidence_by_row()
    so = {r["id"]: r for r in read(SIGNOFF)}
    problems = {"Content rules": errs, "Pending verification": pending, "Machine evidence": [],
                "Sign-off": [], "Unmatched fields without a reviewer note": [], "Marked needs_fix": []}
    for a in actions:
        i, e, s = a["id"], ev.get(a["id"], {}), so.get(a["id"])
        cur = current_values(a)
        for f in AUTO_FIELDS:
            if f not in e:
                problems["Machine evidence"].append(f"{i}: no evidence for {f} (run the Capture evidence workflow)")
            elif e[f]["recorded_value"] != cur[f]:
                problems["Machine evidence"].append(f"{i}: evidence for {f} is for an old value (re-run capture)")
        if not s or not s.get("decision"):
            problems["Sign-off"].append(f"{i}: not signed off")
            continue
        if s["decision"] == "needs_fix":
            problems["Marked needs_fix"].append(f"{i}: {s.get('reviewer_note', '')[:120]}")
            continue
        if s["decision"] == AUTO_OK and not auto_ok(a, ev):
            problems["Sign-off"].append(f"{i}: automatic sign-off no longer supported by the evidence; review by hand")
        elif s["decision"] not in (HUMAN_OK, AUTO_OK):
            problems["Sign-off"].append(f"{i}: decision must be 'confirmed' or 'needs_fix', not {s['decision']!r}")
        if not s.get("reviewer", "").strip() or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", s.get("reviewed_on", "")):
            problems["Sign-off"].append(f"{i}: reviewer and reviewed_on (YYYY-MM-DD) required")
        if s.get("values_hash") != values_hash(a):
            problems["Sign-off"].append(f"{i}: values changed after sign-off; re-check and re-sign")
        unmatched = [f for f in AUTO_FIELDS if f in e and e[f]["status"] not in OK_STATUS]
        if unmatched and not s.get("reviewer_note", "").strip():
            problems["Unmatched fields without a reviewer note"].append(f"{i}: {', '.join(unmatched)}")

    n_bad = sum(len(v) for v in problems.values())
    ok = lambda a, d: so.get(a["id"], {}).get("decision") == d and so[a["id"]].get("values_hash") == values_hash(a)
    human = sum(1 for a in actions if ok(a, HUMAN_OK))
    auto = sum(1 for a in actions if ok(a, AUTO_OK))
    lines = [f"## Release gate: {'PASS' if n_bad == 0 else 'FAIL'}", "",
             f"{len(actions)} rows · {auto} verified automatically · {human} signed off by a reviewer · "
             f"{n_bad} blocking item(s)", ""]
    for k, v in problems.items():
        lines.append(f"- **{k}**: {len(v)}")
    for k, v in problems.items():
        if v:
            lines += ["", f"### {k} ({len(v)})", ""] + [f"- {x}" for x in v[:200]]
            if len(v) > 200:
                lines.append(f"- … and {len(v) - 200} more")
    import json
    st = json.loads((Path(__file__).resolve().parent.parent / "release.json").read_text()).get("status", "")
    if st:
        lines += ["", f"> Note: release.json marks this version as **{st}**. Publishing now creates a DOI for a {st} version. "
                  "Remove the `status` line first if the author check is complete."]
    report = "\n".join(lines)
    print(report)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(report + "\n")
    if os.environ.get("RELEASE_COUNTS"):
        Path(os.environ["RELEASE_COUNTS"]).write_text(f"{auto} {human}")
    sys.exit(0 if n_bad == 0 else 1)


if __name__ == "__main__":
    main()
