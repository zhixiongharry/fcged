"""Monthly watcher: checks official enforcement and FATF pages for links not seen before.

It never edits the data. It writes monitor_report.md listing new candidate items (and any page it could not
reach), so a person can verify each one against the official source before adding a row.
First run on a new repo only records what is already there ("seeding").
Run locally:  python scripts/monitor.py
"""
import json, re, sys, urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "seen.json"
REPORT = ROOT / "monitor_report.md"
YEAR = date.today().year

# name, url, regex a link's text or URL must match to count as a candidate
WATCH = [
    ("UK FCA: fines this year", f"https://www.fca.org.uk/news/news-stories/{YEAR}-fines", r"(?i)final.?notice|fine|penalt|\.pdf"),
    ("UK FCA: press releases", "https://www.fca.org.uk/news/search-results?np_category=press%20releases", r"(?i)fine|penalt|money laundering|financial crime|sanction"),
    ("HKMA: AML/CFT disciplinary actions", "https://www.hkma.gov.hk/eng/key-functions/banking/anti-money-laundering-and-counter-financing-of-terrorism/disciplinary-actions/", r"(?i)press-release|disciplinary|penalt"),
    ("MAS: enforcement actions", "https://www.mas.gov.sg/regulation/enforcement/enforcement-actions", r"(?i)enforcement-actions/20\d\d/|penalt|composition|revok|aml"),
    ("CBUAE: enforcement", "https://www.centralbank.ae/en/our-operations/enforcement/", r"(?i)sanction|revok|penalt|\.pdf"),
    ("AUSTRAC: media releases", "https://www.austrac.gov.au/news-and-media/media-release", r"(?i)media-release/|penalt|court|enforce"),
    ("OFAC: civil penalties", "https://ofac.treasury.gov/civil-penalties-and-enforcement-information", r"(?i)settle|penalt|enforcement|\.pdf"),
    ("FATF: monitored jurisdictions", "https://www.fatf-gafi.org/en/topics/high-risk-and-other-monitored-jurisdictions.html", r"(?i)increased-monitoring|call-for-action|high-risk"),
]


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self._href, self._text = [], None, []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self._href, self._text = dict(attrs).get("href"), []

    def handle_data(self, data):
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self._href:
            self.out.append((self._href, " ".join("".join(self._text).split())))
            self._href = None


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (FCGED research monitor; +https://github.com)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def candidates(html, base, pattern):
    p = Links()
    p.feed(html)
    seen, out = set(), []
    for href, text in p.out:
        if href.startswith(("#", "mailto:", "javascript:")):
            continue
        u = urljoin(base, href).split("#")[0]
        if u in seen or not re.search(pattern, text + " " + u):
            continue
        seen.add(u)
        out.append({"url": u, "text": text[:200]})
    return out


def main():
    state = json.loads(STATE.read_text()) if STATE.exists() else {}
    seeding = not state
    # releases already in the database, or already handled by the weekly auto-capture, are not flagged again
    import csv
    in_db = {r["primary_source_url"].rstrip("/") for r in csv.DictReader(open(ROOT / "data" / "fcged_actions.csv", encoding="utf-8"))}
    ac = ROOT / "state" / "autocapture.json"
    if ac.exists():
        in_db |= {u.rstrip("/") for u in json.loads(ac.read_text()).get("processed", {})}
    new, failed = {}, []
    for name, url, pat in WATCH:
        try:
            items = candidates(fetch(url), url, pat)
        except Exception as e:  # keep going; report the page for a manual check
            failed.append((name, url, str(e)[:150]))
            continue
        known = set(state.get(name, []))
        fresh = [i for i in items if i["url"] not in known and i["url"].rstrip("/") not in in_db]
        if fresh and known:
            new[name] = fresh
        state[name] = sorted(known | {i["url"] for i in items})
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))

    lines = []
    if new or failed:
        lines.append(f"Monthly check, {date.today().isoformat()}. Verify each candidate against the official release before adding a row to `data/fcged_actions.csv`. Most links will be irrelevant (navigation, non-AML items).\n")
        for name, items in new.items():
            lines.append(f"### {name} ({len(items)} new link{'s' if len(items) > 1 else ''})")
            lines += [f"- [ ] [{i['text'] or i['url']}]({i['url']})" for i in items[:60]]
            lines.append("")
        if failed:
            lines.append("### Pages that could not be reached (check by hand)")
            lines += [f"- {n}: {u} ({err})" for n, u, err in failed]
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    status = "seeded" if seeding else f"{sum(len(v) for v in new.values())} new links, {len(failed)} unreachable"
    print(f"monitor: {status}")


if __name__ == "__main__":
    sys.exit(main())
