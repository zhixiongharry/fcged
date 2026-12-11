"""Monthly AML/CFT headlines for the News trends tab: the most relevant English-language stories of each month,
worldwide, from GDELT (free, no key). Stores headline, link, outlet, country and date only; no article text.

CONTEXT, not FCGED data: headlines are never used to create or change enforcement rows.

Each run fetches the last complete month (and, on the first run, the two before it: GDELT's article list only
reaches back about three months). Each topic query is run separately, so every headline is tagged with the
channel that found it; a story found by several queries keeps the most specific one.

Run locally:  python scripts/news_headlines.py [--backfill]
Writes data/news_headlines.csv (keeps the latest 24 months).
"""
import csv, json, re, sys, time, urllib.parse, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from news_trend import SERIES  # noqa: E402  same topics and wording as the trend lines

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "news_headlines.csv"
API = "https://api.gdeltproject.org/api/v2/doc/doc"
PAUSE, PER_MONTH, KEEP_MONTHS = 6, 25, 24
FIELDS = ["month", "date", "topic", "title", "url", "outlet", "country"]


def fetch(query, start, end):
    url = API + "?" + urllib.parse.urlencode({
        "query": f"{query} sourcelang:english", "mode": "artlist", "format": "json", "maxrecords": 75, "sort": "hybridrel",
        "startdatetime": start.strftime("%Y%m%d000000"), "enddatetime": end.strftime("%Y%m%d235959")})
    req = urllib.request.Request(url, headers={"User-Agent": "FCGED news-headlines (github.com/zhixiongharry/fcged)"})
    for attempt, wait in enumerate((20, 0)):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                body = r.read().decode("utf-8", "replace")
            if not body.lstrip().startswith("{"):
                raise ValueError(body.strip()[:160])
            return json.loads(body).get("articles", []) or []
        except Exception as e:  # noqa: BLE001
            print(f"  try {attempt + 1} failed ({type(e).__name__}: {str(e)[:120]})", flush=True)
            if wait:
                time.sleep(wait)
    return None


def month_bounds(y, m):
    start = date(y, m, 1)
    end = date.fromordinal((date(y + (m == 12), m % 12 + 1, 1)).toordinal() - 1)
    return start, end


def norm(t):
    return re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()


def main():
    today = datetime.now(timezone.utc).date()
    ly, lm = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    old = []
    if CSV_PATH.exists():
        with open(CSV_PATH, encoding="utf-8") as f:
            old = list(csv.DictReader(f))
    n_back = 3 if ("--backfill" in sys.argv or not old) else 1
    months = []
    y, m = ly, lm
    for _ in range(n_back):
        months.append((y, m))
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    order = [s for s in SERIES if s[0] != "all"] + [s for s in SERIES if s[0] == "all"]  # specific topics claim a story first
    new, t0, calls, fails = {}, time.time(), 0, 0
    for y, m in months:
        start, end = month_bounds(y, m)
        key = f"{y}-{m:02d}"
        seen, picked, failed = set(), [], 0
        for tkey, _label, query, _ in order:
            if time.time() - t0 > 12 * 60 or (calls >= 3 and fails == calls):
                failed += 1  # time limit, or GDELT not answering at all
                continue
            arts = fetch(query, start, end)
            calls += 1
            time.sleep(PAUSE)
            if arts is None:
                fails += 1
                failed += 1
                continue
            for a in arts[:15 if tkey != "all" else 40]:
                t, u = (a.get("title") or "").strip(), (a.get("url") or "").strip()
                if not t or not u.startswith("http") or norm(t) in seen:
                    continue
                seen.add(norm(t))
                d = re.sub(r"\D", "", a.get("seendate", ""))[:8]
                picked.append({"month": key, "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}" if len(d) == 8 else "", "topic": tkey,
                               "title": t[:240], "url": u, "outlet": a.get("domain", ""), "country": a.get("sourcecountry", "")})
        if failed == len(order):
            print(f"news_headlines: {key} failed; previous headlines kept", flush=True)
            continue
        # keep every topic represented, then fill with the general query, up to PER_MONTH
        by_topic = {}
        for p in picked:
            by_topic.setdefault(p["topic"], []).append(p)
        out = [x for k, v in by_topic.items() if k != "all" for x in v[:3]]
        rest = [x for x in picked if x["topic"] == "all"] + [x for x in picked if x["topic"] != "all" and x not in out]
        out += rest[: max(0, PER_MONTH - len(out))]
        new[key] = sorted(out, key=lambda r: r["date"], reverse=True)
        print(f"news_headlines: {key}: {len(new[key])} headlines", flush=True)
    rows = [r for r in old if r["month"] not in new] + [r for v in new.values() for r in v]
    keep = sorted({r["month"] for r in rows}, reverse=True)[:KEEP_MONTHS]
    rows = sorted([r for r in rows if r["month"] in keep], key=lambda r: (r["month"], r["date"]), reverse=True)
    if not rows:
        sys.exit("news_headlines: nothing fetched; file not written")
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
