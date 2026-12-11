"""Long-run news line, 2000 onwards: share of Guardian and New York Times articles that mention "money laundering", per year.

Why: GDELT (scripts/news_trend.py) is global but only starts in 2017. These two archives reach back to 2000, so the
chart can show the longer arc. They are two outlets (UK and US), not the whole world, and the chart says so.
From 2017 both lines run side by side, which shows whether they move together.

    share per year = (Guardian matches + NYT matches) / (all Guardian articles + all NYT articles) x 10,000

A source is used only if it returns every year; otherwise it is left out entirely, so the mix of outlets never
changes from one year to the next. CONTEXT, not FCGED data.

Needs two free keys, stored as GitHub secrets (Settings > Secrets and variables > Actions):
    GUARDIAN_API_KEY   from open-platform.theguardian.com/access
    NYT_API_KEY        from developer.nytimes.com (enable the Article Search API)
With neither key the script does nothing; with one key the line uses that outlet only.

Run locally:  GUARDIAN_API_KEY=... NYT_API_KEY=... python scripts/news_longrun.py [--full]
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


def nyt(key, year, last_day, query):
    p = {"begin_date": f"{year}0101", "end_date": last_day.replace("-", ""), "api-key": key}
    if query:
        p["q"] = query
    d = get_json("https://api.nytimes.com/svc/search/v2/articlesearch.json?" + urllib.parse.urlencode(p), 13)  # NYT allows 10 calls a minute; stay well under
    try:
        r = d["response"]
        return int((r.get("meta") or r.get("metadata") or {})["hits"])
    except (TypeError, KeyError, ValueError):
        return None


def main():
    keys = {"guardian": os.environ.get("GUARDIAN_API_KEY", "").strip(), "nyt": os.environ.get("NYT_API_KEY", "").strip()}
    if not any(keys.values()):
        print("news_longrun: no GUARDIAN_API_KEY or NYT_API_KEY set; nothing to do")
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
    fetch = {"guardian": guardian, "nyt": nyt}
    rows, used, dropped = dict(old), [], []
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
            print(f"  {src} {y}: {m} of {a}")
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
        "label": "UK and US news (Guardian + NYT)",
        "query": PHRASE,
        "sources": {"guardian": "The Guardian Open Platform, Content API (content.guardianapis.com/search)",
                    "nyt": "The New York Times Article Search API (api.nytimes.com/svc/search/v2/articlesearch.json)"},
        "measure": "matching articles / all articles published that year x 10,000, both outlets pooled",
        "caveat": "Two English-language outlets, not global coverage. Media attention, not crime levels; not FCGED data.",
        "last_run_utc": now.isoformat(),
        "through": last_full_month_end.isoformat()[:7],
    }, indent=2) + "\n", encoding="utf-8")
    print(f"news_longrun: years {years.start}-{years.stop - 1}; used {used or 'none'}" + (f"; dropped {dropped} (incomplete)" if dropped else ""))


if __name__ == "__main__":
    main()
