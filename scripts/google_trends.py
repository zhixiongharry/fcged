"""Google Trends line: worldwide search interest in AML topics, 2004 onwards. Updated by hand once a quarter.

Google has no open Trends API (the official one is an invite-only alpha covering 5 years), so the CSV is
downloaded from the Trends website and dropped into data/google_trends/. The build reads every .csv there.

How to download (2 minutes, in the quarterly session):
  1. trends.google.com > Explore. Type "money laundering" and pick the TOPIC (it says "Topic" under it,
     which counts searches in every language), not the plain search term.
  2. Set Worldwide, "2004 - present", All categories, Web Search.
  3. Optional: add up to 4 more topics in the same view (e.g. "Terrorism financing", "Economic sanctions").
  4. Interest over time > download (arrow icon). Save the file into data/google_trends/ (replace the old one), commit, push.

Trends values are relative (0-100, the peak in the downloaded period = 100) and are re-scaled on every download.
The chart therefore shows them only as change since 2017 (2017 = 100), which removes the re-scaling.
Searches measure public interest, not news coverage or crime levels. CONTEXT, not FCGED data.

Run locally:  python scripts/google_trends.py   (writes data/google_trends.csv; the build also runs it)
"""
import csv, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IN_DIR = ROOT / "data" / "google_trends"
OUT = ROOT / "data" / "google_trends.csv"
DATE = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?")


def clean_label(h):
    h = re.sub(r":\s*\((Worldwide|全球|Weltweit|Monde)\)\s*$", "", h.strip())
    return h[:1].upper() + h[1:] if h else h


def parse(path):
    """Returns {label: {YYYY-MM: mean interest}} from one Trends export (monthly, weekly or daily rows)."""
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = [r for r in csv.reader(f) if any(c.strip() for c in r)]
    head = next((i for i, r in enumerate(rows) if i + 1 < len(rows) and len(r) > 1
                 and not DATE.match(r[0].strip()) and DATE.match(rows[i + 1][0].strip())), None)
    if head is None:
        return {}
    labels = [clean_label(h) for h in rows[head][1:]]
    acc = {lab: {} for lab in labels}
    for r in rows[head + 1:]:
        m = DATE.match(r[0].strip())
        if not m:
            continue
        month = f"{m.group(1)}-{m.group(2)}"
        for lab, v in zip(labels, r[1:]):
            v = v.strip()
            val = 0.5 if v.startswith("<") else float(v) if re.fullmatch(r"\d+(\.\d+)?", v) else None
            if val is not None:
                acc[lab].setdefault(month, []).append(val)
    return {lab: {m: sum(v) / len(v) for m, v in ms.items()} for lab, ms in acc.items() if ms}


def build():
    """Reads every export, writes data/google_trends.csv, returns [{label, file, points:[[month, value]]}]."""
    out = []
    for p in sorted(IN_DIR.glob("*.csv")) if IN_DIR.exists() else []:
        for lab, ms in parse(p).items():
            out.append({"label": lab, "file": p.name, "points": [[m, round(v, 2)] for m, v in sorted(ms.items())]})
    if out:
        with open(OUT, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["month", "topic", "interest_0_100", "source_file"])
            for s in out:
                w.writerows([m, s["label"], v, s["file"]] for m, v in s["points"])
    return out


if __name__ == "__main__":
    res = build()
    print(f"google_trends: {len(res)} series" + "".join(f"\n  {s['label']}: {s['points'][0][0]} to {s['points'][-1][0]}" for s in res))
