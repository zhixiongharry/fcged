"""Daily auto-capture of new AML/CFT enforcement actions from the three census enforcers (MAS, HKMA, FCA).

For each enforcer it reads the official listing page, opens every release that is not yet in the database and
is dated after the census cut-off, and reads the facts off the page: date, firm, amount, breach period and the
failures named. A row is added only when
  * the release is an AML/CFT action against a firm (not an individual),
  * every fact was read from the page (one firm per penalty sentence; joint releases are split by firm),
  * the independent evidence matcher finds the same date, firm and amount on the page, and
  * the row passes every content rule in validate.py.
Anything else is listed in the report for a person to add by hand. Added rows carry the note "Auto-captured …",
show an "auto-captured" tag on the site, and stay out of the v1.0 statistics until they are coded.

Usage:  python scripts/autocapture.py            (adds rows, updates state)
        python scripts/autocapture.py --preview  (changes nothing; writes the report only)
"""
import csv, json, re, sys, time, urllib.request
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate  # noqa: E402
from evidence_lib import html_to_text, find_date, find_subject, find_amount_near_subject  # noqa: E402
from monitor import candidates  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ACTIONS = ROOT / "data" / "fcged_actions.csv"
STATE = ROOT / "state" / "autocapture.json"
REPORT = ROOT / "autocapture_report.md"
CUTOFF = "2026-11-21"   # census coverage ends here (data/fcged_scope.json); only later releases are captured
TODAY = date.today().isoformat()
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
MON = "|".join(MONTHS)

SOURCES = {
    "MAS": {"list": "https://www.mas.gov.sg/regulation/enforcement/enforcement-actions",
            "link": r"/regulation/enforcement/enforcement-actions/20\d\d/[^/?#]+/?$",
            "country": ("SG", "SGP"), "name": "Monetary Authority of Singapore"},
    "HKMA": {"list": "https://www.hkma.gov.hk/eng/key-functions/banking/anti-money-laundering-and-counter-financing-of-terrorism/disciplinary-actions/",
             "link": r"/eng/news-and-media/press-releases/20\d\d/\d\d/\d{8}-\d+/?$",
             "country": ("HK", "HKG"), "name": "Hong Kong Monetary Authority"},
    # The FCA search page refuses robots; its yearly "fines" page does not, and lists every fine in one table.
    "FCA": {"list": "https://www.fca.org.uk/news/news-stories/{year}-fines", "link": "",
            "country": ("UK", "GBR"), "name": "UK Financial Conduct Authority"},
}
AML = re.compile(r"anti-money laundering|money laundering|AML/CFT|AMLCFT|terrorist financing|financing of terrorism|"
                 r"\bAMLO\b|financial crime", re.I)
FIRM = re.compile(r"\b(Limited|Ltd\.?|plc|PLC|LLP|L\.P\.|Bank|Berhad|Bhd|Pte|Inc\.?|AG|SE|S\.A\.|N\.V\.|N\.A\.|"
                  r"Corporation|Company|Society|Group|Branch|Holdings|Trust)\b")
TYPES = [("fund management", "Fund manager"), ("family office", "Fund manager"), ("broker", "Capital markets firm"),
         ("capital markets", "Capital markets firm"), ("trust company", "Trust company"),
         ("payment institution", "Payment institution"), ("remittance", "Payment institution (remittance)"),
         ("stored value", "Stored value facility licensee"), ("insurer", "Insurer"), ("insurance", "Insurer"),
         ("private bank", "Private bank"), ("merchant bank", "Bank"), ("bank", "Bank"), ("building society", "Building society")]


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (FCGED research monitor; +https://github.com)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", "replace")


def to_iso(day, month, year):
    return f"{int(year):04d}-{MONTHS.index(month.capitalize()) + 1:02d}-{int(day):02d}"


def millions(s):
    """'S$2.2 million' -> '2.2'; 'S$300,000' -> '0.3'; '£28,959,426' -> '28.959426'."""
    m = re.search(r"([\d][\d,]*(?:\.\d+)?)\s*(million|m\b|billion|bn\b)?", s, re.I)
    if not m:
        return ""
    v = float(m.group(1).replace(",", ""))
    unit = (m.group(2) or "").lower()
    v = v * 1000 if unit in ("billion", "bn") else v if unit in ("million", "m") else v / 1e6
    return f"{v:.6f}".rstrip("0").rstrip(".")


def short_period(a_mon, a_yr, b_mon, b_yr):
    return f"{a_mon[:3].capitalize()} {a_yr}-{b_mon[:3].capitalize()} {b_yr}"


def period_in(text):
    m = re.search(rf"(?:from|between)\s+(?:\d{{1,2}}\s+)?({MON})\s+(\d{{4}})\s+(?:to|and|until)\s+(?:\d{{1,2}}\s+)?({MON})\s+(\d{{4}})", text, re.I)
    return short_period(*m.groups()) if m else ""


def failures_in(text):
    m = (re.search(r"(?:failures?\s+to|failed\s+to)\s*:?\s*(.{30,600})", text, re.I | re.S)
         or re.search(r"breaches\b[^.:]{0,80}?\b(?:included|comprised)\s*:?\s*(.{30,600})", text, re.I | re.S))
    if not m:
        return ""
    s = re.sub(r"\(\s*[a-z]{1,3}\s*\)\s*", "", m.group(1))
    s = re.split(r"\n\s*\d+\s|\s\d+\s+(?:A|The|MAS|HKMA|FCA)\s|\n[A-Z][A-Za-z]{1,12}\n|\n[^\n]{3,120}\([^()\n]{2,40}\)\s*\n", s)[0]
    s = re.sub(r"\s+", " ", s).strip(" ;:.")
    s = re.sub(r";\s*and\s+", "; ", s)
    if len(s) > 240:
        s = s[:240].rsplit(" ", 1)[0].rstrip(",;") + "…"
    return s[:1].upper() + s[1:]


def definitions(text):
    """Map short names to firm names: 'CIMB Bank Berhad, Singapore Branch (CIMBS)' -> {'CIMBS': 'CIMB Bank …'}.
    Works for headings and for names listed inside a sentence; brackets inside a name ('(SG)') are kept."""
    out = {}
    for m in re.finditer(r"\((?:the\s+)?[\"'“]?([A-Z][A-Za-z0-9&\- ]{1,30})[\"'”]?\)", text):
        before = text[max(0, m.start() - 170): m.start()].split("\n")[-1]
        before = re.split(r";\s*(?:and\s+)?|\bon\s+(?=[A-Z])|\bagainst\s+|\bfined\s+|\)(?:,|\s+and|,\s+and)\s+|^\s*\d+\.?\s+", before)[-1]
        full = re.sub(r"^(?:and|the|The)\s+", "", before.strip(" ,;:"))
        if re.match(r"[A-Z0-9]", full) and FIRM.search(full):
            out.setdefault(m.group(1).strip(), full)
    return out


def appositive_type(text, ab):
    m = re.search(rf"\({re.escape(ab)}\),\s+(?:a|an)\s+([^,;()]{{3,80}})", text)
    t = (m.group(1) if m else "").lower()
    for k, v in TYPES:
        if k in t:
            return v
    return ""


def type_from_name(name):
    n = name.lower()
    for k, v in TYPES:
        if k in n:
            return v
    return "Financial institution"


def pub_date(agency, url, text):
    if agency == "MAS":
        m = re.search(rf"(?:Published Date:|Singapore,)\s*(\d{{1,2}})\s+({MON})\s+(\d{{4}})", text, re.I)
        return to_iso(*m.groups()) if m else ""
    m = re.search(r"/(\d{4})(\d{2})(\d{2})-\d+/?$", url)
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


def body(text):
    """The release itself, without the site menu (every MAS page has an 'Anti-Money Laundering' menu link)."""
    m = (re.search(rf"Singapore,\s*\d{{1,2}}\s+(?:{MON})\s+\d{{4}}", text, re.I)
         or re.search(r"Published Date:", text))
    t = text[m.start():] if m else text
    return re.split(r"\n\s*\*\s?\*\s?\*", t)[0]


def page_type(t):
    head = t[:900].lower()
    if "cross-border money transfer" in head:
        return "Payment institution (remittance)"
    return next((v for k, v in TYPES if k in head), "")


def parse_mas(text):
    t = body(text)
    if not AML.search(t):
        return [], "not an AML/CFT action"
    defs = definitions(t)
    pen = r"(?:composition|financial|civil)\s+penalt(?:y|ies)"
    hits = [h for h in re.finditer(
        rf"{pen}\s+(?:of|amounting to)\s+(S?\$\s?\d[\d.,]*(?:\s*million)?)(\s+in total)?\s+(?:was\s+|were\s+)?(?:imposed\s+)?on\s+"
        rf"([A-Z][^;()\n]{{1,140}}?(?:,\s+Singapore Branch)?)(?=\s*\(|,(?!\s+Singapore Branch)|\s+for\b|\.\s+(?!Ltd|Limited)[A-Z0-9]|\.?\n|\.$)", t)
        if not h.group(2)]
    rows = []
    for n, h in enumerate(hits):
        who = h.group(3).strip()
        full = defs.get(who) or next((v for v in defs.values() if v == who), who)
        ab = who if who in defs else next((k for k, v in defs.items() if v == full), "")
        if any(r["subject"] == full for r in rows):
            continue
        # only the text up to the next firm's penalty belongs to this firm
        seg = t[h.start(): hits[n + 1].start() if n + 1 < len(hits) else len(t)]
        if n + 1 < len(hits):
            seg = re.sub(r"\n[^\n]{3,120}\([^()\n]{2,40}\)\s*(?:\n[^\n]{0,8})?$", "", seg.rstrip())
        kind = "Composition penalty" if h.group(0).lower().startswith("composition") else "Financial penalty"
        act = kind
        if ab and re.search(rf"reprimand\w*\s+(?:to\s+)?{re.escape(ab)}['’]s\s+(?:Chief Executive Officer|CEO)", t):
            act += " + reprimand (CEO)"
        typ = (ab and appositive_type(t, ab)) or type_from_name(full)
        if typ == "Financial institution":
            typ = page_type(t) or typ
        rows.append({"subject": full, "short": ab, "amount": millions(h.group(1)), "currency": "SGD", "amount_type": kind,
                     "action_type": act, "subject_type": typ,
                     "conduct_period": period_in(seg), "typology": failures_in(seg)})
    if not rows:
        return [], "AML/CFT release, but no sentence giving one firm its own penalty: add by hand"
    tot = re.search(r"amounting to\s+(S?\$\s?\d[\d.,]*(?:\s*million)?)\s+in total", t)
    if tot and abs(float(millions(tot.group(1))) - sum(float(r["amount"] or 0) for r in rows)) > 0.0051:
        return [], f"the firms' penalties do not add up to the stated total ({tot.group(1).strip()}): add by hand"
    return rows, ""


def parse_hkma(text):
    who = re.search(r"takes disciplinary action against\s+([^\n]{3,160}?)\s+for\s+contravention", text)
    i = text.find("Monetary Authority (MA) has")
    t = text[i:] if i >= 0 else text
    pens = re.findall(r"pecuniary penalt(?:y|ies) of\s+(HK\$\s?\d[\d.,]*(?:\s*million)?)", t)
    amounts = {millions(p) for p in pens}
    if not who or len(amounts) != 1 or re.search(r"pecuniary penalties of", t):
        return [], "not a release with one firm and one pecuniary penalty: add by hand"
    full = who.group(1).strip()
    if not FIRM.search(full) or re.search(r"\b(?:two|three|four|five|six)\b", full):
        return [], "title does not name one firm: add by hand"
    svf = bool(re.search(r"PSSVFO|Stored Value Facilities Ordinance", t[:1500]))
    parts = (["Reprimand"] if re.search(r"\breprimand", t[:3000], re.I) else []) + \
            (["remedial order"] if re.search(r"remedial", t[:3000], re.I) else []) + \
            [f"pecuniary penalty ({'PSSVFO s.33Q' if svf else 'AMLO s.21'})"]
    act = " + ".join(parts)
    return [{"subject": full, "amount": amounts.pop(), "currency": "HKD", "amount_type": "Pecuniary penalty",
             "action_type": act[0].upper() + act[1:],
             "subject_type": "Stored value facility licensee" if svf else type_from_name(full),
             "conduct_period": period_in(t), "typology": failures_in(t)}], ""


def parse(agency, url, text):
    """Return (rows, reason). rows is a list of partial rows; reason explains an empty list."""
    when = pub_date(agency, url, text)
    if not when:
        return [], "publication date not found on the page"
    if when <= CUTOFF:
        return [], f"dated {when}, before the census cut-off"
    rows, why = parse_mas(text) if agency == "MAS" else parse_hkma(text)
    for r in rows:
        r["action_date"] = when
    return rows, why


class _Table(HTMLParser):
    """Rows of every table as [(cell text, first link), …]."""
    def __init__(self):
        super().__init__()
        self.rows, self._row, self._cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = [[], ""]
        elif tag == "a" and self._cell is not None and not self._cell[1]:
            self._cell[1] = dict(attrs).get("href") or ""

    def handle_data(self, data):
        if self._cell is not None:
            self._cell[0].append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append((" ".join("".join(self._cell[0]).split()), self._cell[1]))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None


def fca_items(html, page_url):
    """Each fine on a yearly fines page -> (source url, evidence text, rows, reason)."""
    p = _Table()
    p.feed(html)
    out = []
    for r in p.rows:
        if len(r) < 4:
            continue
        m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", r[1][0])
        if not m or "£" not in r[2][0]:
            continue
        when = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
        firm, reason = r[0][0], r[3][0]
        href = next((c[1] for c in r if c[1] and not c[1].startswith(("#", "mailto:"))), "")
        url = urljoin(page_url, href).split("#")[0] if href else page_url
        text = " \n".join(c[0] for c in r)
        why = (f"dated {when}, before the census cut-off" if when <= CUTOFF else
               "not an AML/CFT action" if not AML.search(reason) else
               "fine on an individual (outside the FCA census)" if not FIRM.search(firm) else "")
        rows = [] if why else [{"action_date": when, "subject": firm, "amount": millions(r[2][0]), "currency": "GBP",
                                "amount_type": "Financial penalty", "action_type": "Financial penalty",
                                "subject_type": type_from_name(firm), "conduct_period": period_in(reason),
                                "typology": failures_in(reason) or reason[:240]}]
        out.append((url, text, rows, why, f"{page_url}#{firm}|{when}"))
    return out


def releases(agency, S, known, done, failed):
    """Yield (key, source url, page text, rows, reason) for every release not handled before."""
    if agency == "FCA":
        for year in (date.today().year, date.today().year - 1):
            page = S["list"].format(year=year)
            try:
                items = fca_items(fetch(page), page)
            except Exception as e:
                if not (year == date.today().year and "404" in str(e)):   # the new year's page appears with its first fine
                    failed.append((agency, page, str(e)[:150]))
                continue
            for url, text, rows, why, key in items:
                if key not in done:
                    yield key, url, text, rows, why
        return
    try:
        links = candidates(fetch(S["list"]), S["list"], S["link"])
    except Exception as e:
        failed.append((agency, S["list"], str(e)[:150]))
        return
    for item in links:
        u = item["url"].rstrip("/")
        if u in known or u in done:
            continue
        try:
            text = html_to_text(fetch(item["url"]))
        except Exception as e:
            failed.append((agency, item["url"], str(e)[:150]))
            continue
        time.sleep(1)
        rows, why = parse(agency, item["url"], text)
        yield u, item["url"], text, rows, why


def main(preview=False):
    existing = list(csv.DictReader(open(ACTIONS, encoding="utf-8")))
    header = list(existing[0].keys())
    known = {re.sub(r"/+$", "", a["primary_source_url"]) for a in existing}
    state = json.loads(STATE.read_text()) if STATE.exists() else {"processed": {}}
    done = state["processed"]
    added, flagged, failed = [], [], []
    have = {(a["enforcer_agency"], a["action_date"], a["amount"], a["currency"]) for a in existing}
    skips = ("not an AML", "dated ", "fine on an individual", "already in the database")
    for agency, S in SOURCES.items():
        for u, src, text, rows, why in releases(agency, S, known, done, failed):
            if rows and all((agency, r["action_date"], r["amount"], r["currency"]) in have for r in rows):
                rows, why = [], "already in the database (same enforcer, date and amounts)"   # e.g. MAS renamed the link
            if not rows:
                skip = why.startswith(skips)
                if not skip:
                    flagged.append((agency, src, why))
                done[u] = {"on": TODAY, "result": ("skipped: " if skip else "flagged: ") + why}
                continue
            next_n = max(int(a["id"].split("-")[1]) for a in existing) + 1
            out, bad = [], []
            for k, p in enumerate(rows):
                row = {f: "" for f in header}
                row.update({f: v for f, v in p.items() if f in header})
                row.update({"id": f"FCGED-{next_n + k:04d}", "enforcer_country": S["country"][0], "enforcer_iso": S["country"][1],
                            "enforcer_agency": agency, "mechanism": "capital", "source_tier": "1A", "source_name": S["name"],
                            "primary_source_url": src, "date_accessed": TODAY,
                            "archive_url": "https://web.archive.org/web/*/" + src,
                            "notes": f"Auto-captured from the official release on {TODAY}; v1.0 coding pending.",
                            "scope_status": "census"})
                row["conduct_period"] = row["conduct_period"] or "Pending verification"   # not read from the page; blocks a release, not the site
                row["typology"] = row["typology"] or f"AML/CFT breaches found by {agency}"
                problems = []
                if not row["subject"] or not row["amount"]:
                    problems.append("firm or amount not read")
                elif not FIRM.search(row["subject"]):
                    problems.append("firm's full name not read")
                else:
                    if find_subject(text, row["subject"])[0] != "matched":
                        problems.append("evidence check: firm name not matched")
                    near = [find_amount_near_subject(text, row["amount"], n)[0] for n in (row["subject"], p.get("short", "")) if n]
                    if not set(near) & {"matched", "not_applicable"}:
                        problems.append("evidence check: amount not next to the firm")
                    if find_date(text, row["action_date"], src)[0] not in ("matched", "matched_in_url"):
                        problems.append("evidence check: date not matched")
                errs, _ = validate.check(existing + out + [row])
                problems += [x.split(": ", 1)[1] for x in errs if x.startswith(row["id"] + ":")]
                (bad.append(f"{row['subject'] or '?'}: " + "; ".join(problems)) if problems else out.append(row))
            if bad:   # all or nothing per release, so a joint release is never half-added
                flagged += [(agency, src, b) for b in bad]
                done[u] = {"on": TODAY, "result": "flagged"}
                continue
            existing += out
            have |= {(agency, r["action_date"], r["amount"], r["currency"]) for r in out}
            added += out
            done[u] = {"on": TODAY, "result": "added " + ", ".join(r["id"] for r in out)}
    lines = []
    title = "Would be added" if preview else "Added automatically"
    if added:
        lines += [f"### {title} ({len(added)})", "", "| ID | Date | Enforcer | Firm | Amount | Breach period |",
                  "|---|---|---|---|---|---|"]
        lines += [f"| {r['id']} | {r['action_date']} | {r['enforcer_agency']} | [{r['subject']}]({r['primary_source_url']}) | "
                  f"{r['currency']} {r['amount']}m | {r['conduct_period']} |" for r in added]
        lines += ["", ("Preview: these would be added." if preview else "They are on the site now, tagged *auto-captured*, and stay "
                  "out of the statistics until coded (next quarterly session)."), ""]
    if flagged:
        lines += [f"### Found but not added ({len(flagged)}): add by hand if relevant", ""]
        lines += [f"- [ ] {a}: [{u}]({u}) ({why})" for a, u, why in flagged]
        lines.append("")
    if failed and (added or flagged or preview or date.today().weekday() == 0):   # otherwise only on Mondays, to avoid a daily issue
        lines += ["### Pages that could not be reached", ""] + [f"- {a}: {u} ({e})" for a, u, e in failed]
    if preview and not lines:
        lines = [f"No new AML/CFT actions by MAS, HKMA or the FCA after {CUTOFF} that are not already in the database."]
    if lines:
        head = "**Preview only: nothing was changed.**\n\n" if preview else ""
        lines = [head + f"Auto-capture, {TODAY}. Sources: MAS, HKMA and FCA official pages; releases after {CUTOFF}.", ""] + lines
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    if not preview:
        if added:
            with open(ACTIONS, "a", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=header)
                for r in added:
                    w.writerow(r)
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(state, indent=1, ensure_ascii=False))
    print(f"autocapture: {len(added)} added, {len(flagged)} flagged, {len(failed)} unreachable" + (" (preview)" if preview else ""))


if __name__ == "__main__":
    main(preview="--preview" in sys.argv)
