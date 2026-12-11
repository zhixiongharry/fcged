"""Global AML/CFT news trend: monthly share of worldwide online news that mentions each topic, since 2017.

Source: GDELT DOC 2.0 API (free, no key), mode timelinevolraw. GDELT monitors online news from every country
and translates non-English coverage, so the series are global, not limited to the FCGED census regulators.

This is CONTEXT, not FCGED data. It measures media attention, not how much crime happens, and it never
feeds the actions table. Each monthly value is
    per_10k = articles matching the query / all articles GDELT monitored that month x 10,000
so a month where the news as a whole grew does not look like a rise in AML stories.

Run locally:
    python scripts/news_trend.py            # refresh the last 3 complete months (what the monthly job does)
    python scripts/news_trend.py --full     # rebuild every month since 2017 (first run, or after changing a query)
Writes data/news_trend.csv and data/news_trend_meta.json. Keeps the previous values for any month the API
does not return, so a bad day never blanks the chart.
"""
import csv, json, sys, time, urllib.parse, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "news_trend.csv"
META_PATH = ROOT / "data" / "news_trend_meta.json"
API = "https://api.gdeltproject.org/api/v2/doc/doc"
START_YEAR = 2017  # earliest month the GDELT DOC timeline covers
PAUSE = 6  # seconds between calls; GDELT asks for no more than one request every 5 seconds
DEADLINE = 20 * 60  # stop fetching after 20 minutes and keep what was fetched; the next run fills the rest

# Fixed, published search terms. Changing one changes the whole series: run --full afterwards and note it in the changelog.
# Channel names and colours match the "Actions by documented channel" chart.
SERIES = [
    ("all", "All AML/CFT", '("money laundering" OR "terrorist financing" OR "terrorism financing")', "#16233B"),
    ("sanctions_evasion", "Sanctions evasion", '("sanctions evasion" OR "evading sanctions" OR "evade sanctions" OR "sanctions busting")', "#2a78d6"),
    ("kleptocracy_grand_corruption", "Kleptocracy & grand corruption", '"money laundering" (kleptocracy OR embezzlement OR bribery)', "#eb6834"),
    ("transnational_organised_crime", "Transnational organised crime", '"money laundering" (cartel OR "organized crime" OR "organised crime" OR "scam center" OR "scam centre")', "#e87ba4"),
    ("tax_secrecy_offshore", "Offshore tax & secrecy", '("tax evasion" OR "tax haven" OR "offshore account")', "#6250d6"),
    ("cyber_crypto_state", "Crypto & cyber", '"money laundering" (crypto OR cryptocurrency OR bitcoin OR ransomware)', "#1baf7a"),
    ("terrorism_conflict", "Terrorist financing", '("terrorist financing" OR "terrorism financing" OR "financing of terrorism")', "#a23b72"),
]
FIELDS = ["month", "series", "matching_articles", "monitored_articles", "per_10k"]


def call(query, start, end):
    """One timelinevolraw call. Returns {YYYY-MM: [matching, monitored]} or None after 3 failed tries."""
    url = API + "?" + urllib.parse.urlencode({
        "query": query, "mode": "timelinevolraw", "format": "json",
        "startdatetime": start.strftime("%Y%m%d000000"), "enddatetime": end.strftime("%Y%m%d235959")})
    req = urllib.request.Request(url, headers={"User-Agent": "FCGED news-trend (github.com/zhixiongharry/fcged)"})
    for attempt, wait in enumerate((15, 45, 0)):
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                body = r.read().decode("utf-8", "replace")
            if not body.lstrip().startswith("{"):
                raise ValueError("not JSON: " + body.strip()[:160])  # GDELT answers bad queries and rate limits with a 200 and a text message
            d = json.loads(body)
            out = {}
            for p in (d.get("timeline") or [{}])[0].get("data", []):
                digits = "".join(ch for ch in str(p.get("date", "")) if ch.isdigit())
                if len(digits) < 6:
                    continue
                m = f"{digits[:4]}-{digits[4:6]}"
                acc = out.setdefault(m, [0, 0])
                acc[0] += int(p.get("value") or 0)
                acc[1] += int(p.get("norm") or 0)
            return out
        except Exception as e:  # noqa: BLE001
            print(f"  try {attempt + 1} failed ({type(e).__name__}: {str(e)[:140]})", flush=True)
            if wait:
                time.sleep(wait)
    return None


def month_add(y, m, k):
    t = y * 12 + (m - 1) + k
    return t // 12, t % 12 + 1


def windows(full, today):
    """Date windows to fetch, ending with the last complete month. One window per calendar year keeps each call small."""
    ly, lm = month_add(today.year, today.month, -1)  # last complete month
    last_day = date(today.year, today.month, 1).toordinal() - 1
    end = date.fromordinal(last_day)
    if full:
        sy, sm = START_YEAR, 1
    else:
        sy, sm = month_add(ly, lm, -2)  # refresh the last 3 complete months; GDELT back-fills late articles
    out, y = [], sy
    while y <= ly:
        ws = date(y, sm, 1) if y == sy else date(y, 1, 1)
        we = end if y == ly else date(y, 12, 31)
        out.append((ws, we))
        y += 1
    return out


def save(rows):
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sorted(rows.values(), key=lambda r: (r["series"], r["month"])))
    META_PATH.write_text(json.dumps({
        "source": "GDELT Project, DOC 2.0 API (https://api.gdeltproject.org/api/v2/doc/doc), mode timelinevolraw",
        "measure": "per_10k = matching articles / all articles GDELT monitored that month x 10,000",
        "coverage": "Online news worldwide, all languages GDELT translates; complete calendar months only",
        "caveat": "Media attention, not crime levels, and not FCGED enforcement data. One large story can create a spike.",
        "last_run_utc": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "series": [{"key": k, "label": n, "query": q, "colour": c} for k, n, q, c in SERIES],
    }, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main():
    full = "--full" in sys.argv or not CSV_PATH.exists()
    today = datetime.now(timezone.utc).date()
    old = {}
    if CSV_PATH.exists():
        with open(CSV_PATH, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                old[(r["month"], r["series"])] = r
    keep = {k for k, *_ in SERIES}
    rows = {k: v for k, v in old.items() if k[1] in keep}
    wins, got, failed, t0 = windows(full, today), 0, [], time.time()
    print(f"news_trend: {'full rebuild' if full else 'refresh'}, {len(SERIES)} series", flush=True)
    for key, name, query, _ in SERIES:
        if time.time() - t0 > DEADLINE:
            failed.append(f"{key}: skipped, time limit reached")
            continue
        # one call for the whole period first; GDELT aggregates long spans itself. Year by year only if that fails.
        attempts = [(wins[0][0], wins[-1][1])] if len(wins) > 1 else []
        res_all, n = {}, 0
        for ws, we in attempts or wins:
            res = call(query, ws, we)
            time.sleep(PAUSE)
            if res:
                res_all.update(res)
                break
        if not res_all and attempts:
            misses = 0
            for ws, we in wins:
                if time.time() - t0 > DEADLINE or misses >= 2:
                    break  # two years in a row failed too: GDELT is down, not just the long request
                res = call(query, ws, we)
                time.sleep(PAUSE)
                if res:
                    res_all.update(res)
                    misses = 0
                else:
                    misses += 1
        lo, hi = wins[0][0].strftime("%Y-%m"), wins[-1][1].strftime("%Y-%m")
        for m, (v, nn) in res_all.items():
            if nn > 0 and lo <= m <= hi:
                rows[(m, key)] = {"month": m, "series": key, "matching_articles": v, "monitored_articles": nn,
                                  "per_10k": round(v / nn * 10000, 3)}
                n += 1
        got += n
        print(f"  {key}: {n} months", flush=True)
        if not n:
            failed.append(key)
            if len(failed) >= 2 and got == 0:
                print("news_trend: GDELT is not answering; stopping early. The next run will try again.", flush=True)
                break
        if rows:
            save(rows)  # saved after every series, so a cancelled run keeps what it fetched
    if not rows:
        sys.exit("news_trend: nothing fetched and no previous data; file not written")
    save(rows)
    print(f"news_trend: {got} month values fetched, {len(rows)} stored" + (f"; not fetched (old values kept): {failed}" if failed else ""), flush=True)


if __name__ == "__main__":
    main()
