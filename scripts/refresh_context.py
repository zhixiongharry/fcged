"""Quarterly refresh of country context from the World Bank API (Gini, WGI control of corruption, WGI political stability).

Keeps the previous value when the API gives nothing or fails, so a bad day never blanks the map.
The WID top-10% wealth share is left as is (it needs the large WID bulk file; refresh it by hand once a year).
Run locally:  pip install pycountry && python scripts/refresh_context.py
"""
import csv, json, time, urllib.request
from pathlib import Path
import pycountry

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "fcged_country_context.csv"
SERIES = {  # column, year column, indicator, extra query
    "gini": ("gini", "gini_year", "SI.POV.GINI", ""),
    "cc": ("wgi_control_of_corruption", "wgi_cc_year", "GOV_WGI_CC.EST", "&source=3"),
    "pv": ("wgi_political_stability", "wgi_pv_year", "GOV_WGI_PV.EST", "&source=3"),
}


def latest(a3, ind, extra):
    url = f"https://api.worldbank.org/v2/country/{a3}/indicator/{ind}?format=json&mrnev=1{extra}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                d = json.loads(r.read())
            vals = [x for x in (d[1] or []) if x["value"] is not None] if len(d) > 1 else []
            if not vals:
                return None
            v = max(vals, key=lambda x: x["date"])
            return round(v["value"], 2 if extra else 1), v["date"]
        except Exception:
            time.sleep(2 * (attempt + 1))
    return None


def main():
    with open(CSV_PATH, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
        fields = list(rows[0].keys())
    changed = 0
    for r in rows:
        c = pycountry.countries.get(numeric=r["iso_numeric"].zfill(3))
        if not c:
            continue
        for col, ycol, ind, extra in SERIES.values():
            got = latest(c.alpha_3, ind, extra)
            if got and (str(got[0]) != r[col] or got[1] != r[ycol]):
                r[col], r[ycol] = got[0], got[1]
                changed += 1
            time.sleep(0.1)
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f"refresh_context: {changed} values updated across {len(rows)} countries")


if __name__ == "__main__":
    main()
