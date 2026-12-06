"""Download every row's official source and record verbatim evidence for its date, amount and subject.

Runs in GitHub Actions (which can reach regulator websites). For each row it:
  1. fetches primary_source_url (HTML or PDF) and extracts the text,
  2. searches the text for the recorded date, amount and subject in the formats regulators use,
  3. writes the matching sentence, the page's SHA-256 and the fetch date to data/fcged_evidence.csv,
  4. optionally (--snapshot) asks the Wayback Machine to archive the page and stores the snapshot link.

Fields: action_date, amount, subject, and amount_with_subject (the amount appears in the same passage as
the subject's name, which guards against matching another firm's figure in a joint release).
Statuses: matched · matched_in_url (date only) · not_found · not_applicable (no amount / unnamed subject) ·
fetch_failed. Anything other than matched / not_applicable needs a reviewer's note in review/signoff.csv
before a release.

Usage:  python scripts/capture_evidence.py [--only FCGED-0001,FCGED-0002] [--snapshot] [--fixtures DIR]
"""
import argparse, csv, hashlib, io, json, re, sys, time
from datetime import date
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence_lib import find_amount, find_amount_near_subject, find_date, find_subject, html_to_text, normalise  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = DATA / "fcged_evidence.csv"
COLS = ["id", "field", "recorded_value", "status", "quote", "fetch_url", "http_status", "content_sha256",
        "captured_on", "snapshot_url"]
UA = "Mozilla/5.0 (FCGED research dataset; evidence check; +https://github.com) AppleWebKit/537.36 Chrome/124 Safari/537.36"
MIN_TEXT = 400  # shorter than this = page needs JavaScript or is an error page


def machine_url(url):
    """Some official pages need JavaScript; use the same publisher's machine-readable version."""
    m = re.search(r"apps\.sfc\.hk/edistributionWeb/gateway/EN/news-and-announcements/news/doc\?refNo=(\w+)", url)
    if m:
        return f"https://apps.sfc.hk/edistributionWeb/api/news/list-content?refNo={m.group(1)}&lang=EN"
    return url


def pdf_text(data):
    from pypdf import PdfReader
    return normalise("\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages))


def fetch(url, fixtures=None, tries=3):
    """Return (text, http_status, sha256). Raises on failure."""
    if fixtures:
        f = Path(fixtures) / (hashlib.sha1(url.encode()).hexdigest()[:12])
        for ext in (".html", ".pdf", ".json"):
            if f.with_suffix(ext).exists():
                data = f.with_suffix(ext).read_bytes()
                return extract(data, ext), 200, hashlib.sha256(data).hexdigest()
        raise FileNotFoundError(f"no fixture for {url}")
    last = None
    for k in range(tries):
        try:
            with urlopen(Request(url, headers={"User-Agent": UA, "Accept": "*/*"}), timeout=60) as r:
                data, ctype = r.read(), r.headers.get("Content-Type", "")
                ext = ".pdf" if ("pdf" in ctype or data[:4] == b"%PDF") else ".json" if "json" in ctype else ".html"
                return extract(data, ext), r.status, hashlib.sha256(data).hexdigest()
        except (HTTPError, URLError, TimeoutError, ConnectionError) as e:
            last = e
            time.sleep(5 * (k + 1))
    raise last


def extract(data, ext):
    if ext == ".pdf":
        return pdf_text(data)
    s = data.decode("utf-8", errors="replace")
    if ext == ".json":
        try:
            j = json.loads(s)
            s = json.dumps(j, ensure_ascii=False)  # SFC API wraps the release HTML in JSON
            s = re.sub(r"\\[nrt]", " ", s).replace('\\"', '"')
        except ValueError:
            pass
    return html_to_text(s)


def snapshot(url):
    """Ask the Wayback Machine to archive url; return the snapshot link or ''."""
    try:
        with urlopen(Request("https://web.archive.org/save/" + url, headers={"User-Agent": UA}), timeout=120) as r:
            loc = r.headers.get("Content-Location") or ""
            if loc.startswith("/web/"):
                return "https://web.archive.org" + loc
            final = r.geturl()
            return final if "/web/" in final else ""
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--snapshot", action="store_true", help="also archive pages lacking a snapshot")
    ap.add_argument("--fixtures", default="", help="read pages from a folder instead of the web (tests)")
    args = ap.parse_args()

    with open(DATA / "fcged_actions.csv", encoding="utf-8") as f:
        actions = list(csv.DictReader(f))
    old = {}
    if OUT.exists():
        with open(OUT, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                old[(r["id"], r["field"])] = r
    only = set(filter(None, args.only.split(",")))
    today = date.today().isoformat()
    out, tally = [], {}

    for a in actions:
        i = a["id"]
        values = {"action_date": a["action_date"], "amount": a["amount"], "subject": a["subject"],
                  "amount_with_subject": f"{a['amount']} | {a['subject']}"}
        if only and i not in only:
            for fld in values:  # keep earlier evidence for rows not in this run
                if (i, fld) in old:
                    out.append(old[(i, fld)])
            continue
        url = machine_url(a["primary_source_url"])
        prev_snap = next((old[(i, f)]["snapshot_url"] for f in values if (i, f) in old and old[(i, f)]["snapshot_url"]), "")
        try:
            text, status, sha = fetch(url, args.fixtures or None)
            if len(text) < MIN_TEXT:
                raise ValueError(f"page text too short ({len(text)} chars): needs JavaScript or blocked")
            results = {"action_date": find_date(text, a["action_date"], a["primary_source_url"]),
                       "amount": find_amount(text, a["amount"]),
                       "subject": find_subject(text, a["subject"]),
                       "amount_with_subject": find_amount_near_subject(text, a["amount"], a["subject"])}
        except Exception as e:  # keep the last good evidence if the value has not changed
            status, sha = getattr(e, "code", ""), ""
            results = {}
            for fld, v in values.items():
                o = old.get((i, fld))
                if o and o["recorded_value"] == v and o["status"] in ("matched", "matched_in_url", "not_applicable"):
                    results[fld] = (o["status"], o["quote"] + f" [kept from {o['captured_on']}; refetch failed {today}]")
                else:
                    results[fld] = ("fetch_failed", f"{type(e).__name__}: {e}"[:300])
        snap = prev_snap
        if args.snapshot and not snap and not args.fixtures:
            snap = snapshot(a["primary_source_url"])
            time.sleep(8)  # stay inside the Wayback Machine's rate limit
        for fld, (st, q) in results.items():
            o = old.get((i, fld))
            keep_date = o and o["recorded_value"] == values[fld] and o["status"] == st and o["content_sha256"] == sha
            out.append({"id": i, "field": fld, "recorded_value": values[fld], "status": st, "quote": q,
                        "fetch_url": url, "http_status": status, "content_sha256": sha,
                        "captured_on": o["captured_on"] if keep_date else today, "snapshot_url": snap})
            tally[st] = tally.get(st, 0) + 1
        if not args.fixtures:
            time.sleep(1.5)  # be polite to regulator servers

    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(out)
    print("Evidence written:", OUT.relative_to(ROOT), tally)


if __name__ == "__main__":
    main()
