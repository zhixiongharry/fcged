"""Long-run news line, 2000 onwards: share of Guardian articles that mention "money laundering", per year.

Why: GDELT (scripts/news_trend.py) is global but only starts in 2017. The Guardian's archive reaches back to 1999,
so the chart can show the longer arc. It is one UK outlet, not the whole world, and the chart says so.
From 2017 both lines run side by side, which shows whether they move together.
(The New York Times was planned as a second outlet, but it closed its developer APIs to new sign-ups in December 2026.)

    share per year = Guardian articles mentioning the phrase / all Guardian articles that year x 10,000

CONTEXT, not FCGED data. Needs one free key, stored as a GitHub secret (Settings > Secrets and variables > Actions):
    GUARDIAN_API_KEY   from open-platform.theguardian.com/access
Without the key the script does nothing.

Run locally:  GUARDIAN_API_KEY=... python scripts/news_longrun.py [--full]
Default refreshes the last two years; --full (or no existing file) rebuilds 2000 onwards.
"""
import csv, json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "news_longrun.csv"
META_PATH = ROOT / "data" / "news_longrun_meta.json"
START_YEAR = 2000
PHRASE = '"money laundering"'
FIELDS = ["year", "source", "matching_articles", "all_articles", "complete"]
UA = {"User-Agent": "FCGED news-longrun (github.com/zhixiongharry/fcged)"}


def get_json(url, pause):
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                d = json.loads(r.read())
            time.sleep(pause)
            return d
        except Exception as e:  # noqa: BLE001
            code = getattr(e, "code", None)
            if code in (401, 403):
                print(f"  key refused (HTTP {code})")
                return None
            wait = pause * (2 ** (attempt + 1))
            print(f"  retry {attempt + 1} in {wait}s ({type(e).__name__} {code or ''})")
            time.sleep(wait)
    return None


def guardian(key, year, last_day, query):
    p = {"from-date": f"{year}-01-01", "to-date": last_day, "page-size": 1, "api-key": key}
    if query:
        p["q"] = query
    d = get_json("https://content.guardianapis.com/search?" + urllib.parse.urlencode(p), 0.5)
    try:
        return int(d["response"]["total"])
    except (TypeError, KeyError, ValueError):
        return None


def main():
    keys = {"guardian": os.environ.get("GUARDIAN_API_KEY", "").strip()}
    if not any(keys.values()):
        print("news_longrun: no GUARDIAN_API_KEY set; nothing to do")
        return
    now = datetime.now(timezone.utc).date()
    last_full_month_end = datetime.fromordinal(now.replace(day=1).toordinal() - 1).date()
    end_year = last_full_month_end.year
    full = "--full" in sys.argv or not CSV_PATH.exists()
    old = {}
    if CSV_PATH.exists():
        with open(CSV_PATH, encoding="utf-8") as f:
            old = {(r["year"], r["source"]): r for r in csv.DictReader(f)}
    years = range(START_YEAR if full else end_year - 1, end_year + 1)
    fetch = {"guardian": guardian}
    rows, used, dropped = {k: v for k, v in old.items() if k[1] in fetch}, [], []
    for src, fn in fetch.items():
        if not keys[src]:
            continue
        got = {}
        for y in years:
            last_day = f"{y}-12-31" if y < end_year else last_full_month_end.isoformat()
            m, a = fn(keys[src], y, last_day, PHRASE), fn(keys[src], y, last_day, None)
            if m is None or a is None or a <= 0 or a in (1000, 10000):  # a round 1,000 or 10,000 total means a capped count
                print(f"  {src} {y}: no usable count (matching={m}, all={a})")
                got = None
                break
            got[str(y)] = {"year": str(y), "source": src, "matching_articles": m, "all_articles": a,
                           "complete": 1 if last_day.endswith("12-31") else 0}
            print(f"  {src} {y}: {m} of {a}", flush=True)
        if got is None:
            dropped.append(src)
            for k in [k for k in rows if k[1] == src and full]:
                del rows[k]  # a full rebuild that fails leaves no half-series behind
            continue
        rows.update({(y, src): r for y, r in got.items()})
        used.append(src)
    if not rows:
        sys.exit("news_longrun: nothing fetched; file not written")
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r["source"], r["year"])))
    META_PATH.write_text(json.dumps({
        "label": "UK news (The Guardian)",
        "query": PHRASE,
        "sources": {"guardian": "The Guardian Open Platform, Content API (content.guardianapis.com/search)"},
        "measure": "matching articles / all articles published that year x 10,000",
        "caveat": "One UK outlet, not global coverage. Media attention, not crime levels; not FCGED data.",
        "last_run_utc": now.isoformat(),
        "through": last_full_month_end.isoformat()[:7],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"news_longrun: years {years.start}-{years.stop - 1}; used {used or 'none'}" + (f"; dropped {dropped} (incomplete)" if dropped else ""))


if __name__ == "__main__":
    main()
