"""Daily AML/CFT headlines for the News trends tab, from GDELT (free, no key). Stores headline, link, outlet,
country and date only; no article text.

CONTEXT, not FCGED data: headlines are never used to create or change enforcement rows.

Each run looks at the last three days, adds the stories it has not saved yet and keeps everything saved before, so the
list grows day by day. Singapore and Hong Kong have searches of their own; without them worldwide stories crowd local
ones out. If last month has no headlines yet, that month is filled first (GDELT's list reaches back about three months).
Each topic query is run separately, so every headline is tagged with the search that found it; the same story from
several outlets is kept once. The number of stories per month is measured by news_trend.py, not by this list, which is
a selection.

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
DAYS = 3                                          # overlap, so a failed day is caught up
PER_DAY = {"sg_hk": 6, "all": 3, "other": 1}      # most new stories one run adds, per topic
# Headlines only; not a trend line. The last two also catch local stories that do not name the regulator.
LOCAL = [("sg_hk", '("money laundering" OR "anti-money laundering") ("Monetary Authority of Singapore" OR "Hong Kong Monetary Authority")'),
         ("sg_hk", '("money laundering" OR "anti-money laundering") sourcecountry:singapore'),
         ("sg_hk", '("money laundering" OR "anti-money laundering") sourcecountry:hongkong')]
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


def same_story(title, others):
    """True if a title repeats one already kept (same wording, or three quarters of the words in common)."""
    a = set(norm(title).split())
    return any(len(a & b) >= 0.75 * min(len(a), len(b)) for b in others if min(len(a), len(b)) >= 4) or a in others


def topics():
    specific = [(k, q) for k, _n, q, _c in SERIES if k != "all"]
    return LOCAL + specific + [(k, q) for k, _n, q, _c in SERIES if k == "all"]   # specific searches claim a story first


def collect(start, end, budget, state):
    """All stories found between two dates, as rows without duplicates, or None if every search failed."""
    rows, seen, failed, T = [], [], 0, topics()
    for key, query in T:
        if time.time() - state["t0"] > budget or (state["calls"] >= 3 and state["fails"] == state["calls"]):
            failed += 1   # time limit, or GDELT not answering at all
            continue
        arts = fetch(query, start, end)
        state["calls"] += 1
        time.sleep(PAUSE)
        if arts is None:
            state["fails"] += 1
            failed += 1
            continue
        for a in arts[:40 if key in ("all", "sg_hk") else 15]:
            t, u = " ".join((a.get("title") or "").split()), (a.get("url") or "").strip()
            d = re.sub(r"\D", "", a.get("seendate", ""))[:8]
            if not t or not u.startswith("http") or len(d) != 8 or same_story(t, seen):
                continue
            seen.append(set(norm(t).split()))
            rows.append({"month": f"{d[:4]}-{d[4:6]}", "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}", "topic": key, "title": t[:240],
                         "url": u, "outlet": a.get("domain", ""), "country": a.get("sourcecountry", "")})
    return None if failed == len(T) else rows


def pick_month(rows, key):
    """A month in one go: local stories, every topic represented, then the general search, up to PER_MONTH."""
    rows = [r for r in rows if r["month"] == key]
    by = {}
    for r in rows:
        by.setdefault(r["topic"], []).append(r)
    out = by.get("sg_hk", [])[:10] + [x for k, v in by.items() if k not in ("all", "sg_hk") for x in v[:3]]
    return out + [r for r in rows if r not in out][:max(0, PER_MONTH - len(out))]


def add_days(rows, old):
    """The new stories of the last few days, a limited number per topic."""
    have, urls, left = [set(norm(r["title"]).split()) for r in old], {r["url"] for r in old}, {}
    out = []
    for r in rows:
        k = r["topic"]
        left.setdefault(k, PER_DAY.get(k, PER_DAY["other"]))
        if left[k] and r["url"] not in urls and not same_story(r["title"], have):
            left[k] -= 1
            have.append(set(norm(r["title"]).split()))
            out.append(r)
    return out


def main():
    today = datetime.now(timezone.utc).date()
    old = []
    if CSV_PATH.exists():
        with open(CSV_PATH, encoding="utf-8") as f:
            old = list(csv.DictReader(f))
    state, rows, got = {"t0": time.time(), "calls": 0, "fails": 0}, list(old), False
    found = collect(date.fromordinal(today.toordinal() - DAYS), today, 6 * 60, state)
    if found is not None:
        new = add_days(found, rows)
        rows, got = rows + new, True
        print(f"news_headlines: {len(new)} new stories, {sum(r['topic'] == 'sg_hk' for r in new)} from Singapore or Hong Kong", flush=True)
    y, m = today.year, today.month
    for _ in range(3 if ("--backfill" in sys.argv or not old) else 1):
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
        key = f"{y}-{m:02d}"
        if "--backfill" not in sys.argv and any(r["month"] == key for r in old):
            continue
        found = collect(*month_bounds(y, m), 14 * 60, state)
        if found is None:
            print(f"news_headlines: {key} failed; it is tried again tomorrow", flush=True)
            # keep the month empty so the next run fills it whole
            rows = [r for r in rows if r["month"] != key or r in old]
            continue
        have = [r for r in rows if r["month"] == key]
        titles = [set(norm(r["title"]).split()) for r in have]
        extra = [r for r in pick_month(found, key) if not same_story(r["title"], titles)]
        rows, got = rows + extra, True
        print(f"news_headlines: {key} filled, {len(extra)} headlines", flush=True)
    if not got:
        sys.exit("news_headlines: nothing fetched; file not changed")
    keep = sorted({r["month"] for r in rows}, reverse=True)[:KEEP_MONTHS]
    rows = [r for r in rows if r["month"] in keep]
    rows.sort(key=lambda r: r["topic"] == "sg_hk", reverse=True)          # local stories first within a day
    rows.sort(key=lambda r: (r["month"], r["date"]), reverse=True)
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
