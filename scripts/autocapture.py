"""Weekly auto-capture of new AML/CFT enforcement actions from the three census enforcers (MAS, HKMA, FCA).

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
    "FCA": {"list": "https://www.fca.org.uk/news/search-results?np_category=press%20releases",
            "link": r"/news/press-releases/[^/?#]+/?$",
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
         or re.search(r"breaches\s+(?:included|comprised)\s*:?\s*(.{30,600})", text, re.I | re.S))
    if not m:
        return ""
    s = re.sub(r"\(\s*[a-z]{1,3}\s*\)\s*", "", m.group(1))
    s = re.split(r"\n\s*\d+\s|\s\d+\s+(?:A|The|MAS|HKMA|FCA)\s|\n[A-Z][A-Za-z]{1,12}\n", s)[0]
    s = re.sub(r"\s+", " ", s).strip(" ;:.")
    s = re.sub(r";\s*and\s+", "; ", s)
    if len(s) > 240:
        s = s[:240].rsplit(" ", 1)[0].rstrip(",;") + "…"
    return s[:1].upper() + s[1:]


def definitions(text):
    """Map short names to full names: 'CIMB Bank Berhad, Singapore Branch (CIMBS)' -> {'CIMBS': 'CIMB Bank …'}."""
    out = {}
    for full, ab in re.findall(r"([A-Z][\w&.,'\- ]{2,120}?)\s*\((?:the\s+)?[\"']?([A-Z][A-Za-z0-9&\-]{1,14})[\"']?\)", text):
        full = re.sub(r"^(?:The|the|on|against|and)\s+", "", full.strip(" ,;"))
        out.setdefault(ab, full)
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
    if agency == "HKMA":
        m = re.search(r"/(\d{4})(\d{2})(\d{2})-\d+/?$", url)
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""
    m = re.search(r"First published:\s*(\d{2})/(\d{2})/(\d{4})", text)
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else ""


def parse(agency, url, text):
    """Return (rows, reason). rows is a list of partial rows; reason explains an empty list."""
    if not AML.search(text):
        return [], "not an AML/CFT action"
    when = pub_date(agency, url, text)
    if not when:
        return [], "publication date not found on the page"
    if when <= CUTOFF:
        return [], f"dated {when}, before the census cut-off"
    defs = definitions(text)
    rows = []
    if agency == "MAS":
        pen = r"(?:composition|financial|civil)\s+penalt(?:y|ies)"
        hits = [h for h in re.finditer(rf"{pen}\s+(?:of|amounting to)\s+(S?\$\s?[\d.,]+(?:\s*million)?)(\s+in total)?\s+(?:was\s+|were\s+)?(?:imposed\s+)?on\s+([A-Z][^;()]{{1,140}}?)(?=\s*\(|,|\s+for\b|\.)", text)
                if not h.group(2)]
        kind = "Composition penalty" if re.search(r"composition", text, re.I) else "Financial penalty"
        for h in hits:
            who = h.group(3).strip()
            full = defs.get(who, who)
            ab = who if who in defs else next((k for k, v in defs.items() if v == full), "")
            win = text[h.start(): h.start() + 700]
            act = kind
            if ab and re.search(rf"reprimand\w*\s+(?:to\s+)?{re.escape(ab)}['’]s\s+(?:Chief Executive Officer|CEO)", text):
                act += " + reprimand (CEO)"
            rows.append({"subject": full, "short": ab, "amount": millions(h.group(1)), "currency": "SGD", "amount_type": kind,
                         "action_type": act, "subject_type": (ab and appositive_type(text, ab)) or type_from_name(full),
                         "conduct_period": period_in(win) or (period_in(text) if len(hits) == 1 else ""),
                         "typology": failures_in(win) or (failures_in(text) if len(hits) == 1 else "")})
    elif agency == "HKMA":
        pens = re.findall(r"pecuniary penalty of\s+(HK\$\s?[\d.,]+(?:\s*million)?)", text)
        who = re.search(r"disciplinary action against\s+([A-Z][^()]{2,140}?)\s*\(", text)
        if len(pens) != 1 or not who:
            return [], "not a single-firm release with one pecuniary penalty: add by hand"
        ordinance = "PSSVFO s.33Q" if re.search(r"Stored Value Facilit", text) else "AMLO s.21"
        parts = (["Reprimand"] if re.search(r"reprimand", text, re.I) else []) + \
                (["remedial order"] if re.search(r"remedial", text, re.I) else []) + [f"pecuniary penalty ({ordinance})"]
        full = who.group(1).strip()
        rows.append({"subject": full, "amount": millions(pens[0]), "currency": "HKD", "amount_type": "Pecuniary penalty",
                     "action_type": " + ".join(parts)[0].upper() + " + ".join(parts)[1:], "subject_type": type_from_name(full),
                     "conduct_period": period_in(text), "typology": failures_in(text)})
    else:
        h = re.search(r"(?:has\s+)?fined\s+([A-Z][^()£]{2,140}?)\s*(?:\([^)]{1,40}\)\s*)?£\s?([\d,.]+\s*(?:million|m\b)?)", text)
        if not h:
            return [], "no 'fined <firm> £…' sentence: add by hand"
        full = h.group(1).strip().rstrip(",")
        if re.match(r"(?:Mr|Ms|Mrs|Miss|Dr)\b", full) or not FIRM.search(full):
            return [], "fine on an individual (outside the FCA census)"
        if len(re.findall(r"\bfined\s+[A-Z]", text)) > 1:
            return [], "release names more than one fine: add by hand"
        rows.append({"subject": full, "amount": millions("£" + h.group(2)), "currency": "GBP", "amount_type": "Financial penalty",
                     "action_type": "Financial penalty", "subject_type": type_from_name(full),
                     "conduct_period": period_in(text), "typology": failures_in(text)})
    if not rows:
        return [], "no penalty sentence naming a firm: add by hand"
    for r in rows:
        r["action_date"] = when
    return rows, ""


def main(preview=False):
    existing = list(csv.DictReader(open(ACTIONS, encoding="utf-8")))
    header = list(existing[0].keys())
    known = {re.sub(r"/+$", "", a["primary_source_url"]) for a in existing}
    state = json.loads(STATE.read_text()) if STATE.exists() else {"processed": {}}
    done = state["processed"]
    next_n = max(int(a["id"].split("-")[1]) for a in existing) + 1
    added, flagged, failed = [], [], []
    for agency, S in SOURCES.items():
        try:
            links = candidates(fetch(S["list"]), S["list"], S["link"])
        except Exception as e:
            failed.append((agency, S["list"], str(e)[:150]))
            continue
        for item in links:
            u = re.sub(r"/+$", "", item["url"])
            if u in known or u in done:
                continue
            try:
                text = html_to_text(fetch(item["url"]))
            except Exception as e:
                failed.append((agency, item["url"], str(e)[:150]))
                continue
            time.sleep(1)
            rows, why = parse(agency, item["url"], text)
            if not rows:
                skip = why.startswith(("not an AML", "dated ", "fine on an individual"))
                if not skip:
                    flagged.append((agency, item["url"], why))
                done[u] = {"on": TODAY, "result": ("skipped: " if skip else "flagged: ") + why}
                continue
            next_n = max(int(a["id"].split("-")[1]) for a in existing) + 1
            out, bad = [], []
            for k, p in enumerate(rows):
                row = {f: "" for f in header}
                row.update({f: v for f, v in p.items() if f in header})
                row.update({"id": f"FCGED-{next_n + k:04d}", "enforcer_country": S["country"][0], "enforcer_iso": S["country"][1],
                            "enforcer_agency": agency, "mechanism": "capital", "source_tier": "1A", "source_name": S["name"],
                            "primary_source_url": item["url"], "date_accessed": TODAY,
                            "archive_url": "https://web.archive.org/web/*/" + item["url"],
                            "notes": f"Auto-captured from the official release on {TODAY}; v1.0 coding pending.",
                            "scope_status": "census"})
                row["conduct_period"] = row["conduct_period"] or validate.NOT_STATED
                row["typology"] = row["typology"] or f"AML/CFT breaches found by {agency}"
                problems = []
                if not row["subject"] or not row["amount"]:
                    problems.append("firm or amount not read")
                else:
                    if find_subject(text, row["subject"])[0] != "matched":
                        problems.append("evidence check: firm name not matched")
                    near = [find_amount_near_subject(text, row["amount"], n)[0] for n in (row["subject"], p.get("short", "")) if n]
                    if not set(near) & {"matched", "not_applicable"}:
                        problems.append("evidence check: amount not next to the firm")
                    if find_date(text, row["action_date"], item["url"])[0] not in ("matched", "matched_in_url"):
                        problems.append("evidence check: date not matched")
                errs, _ = validate.check(existing + out + [row])
                problems += [x.split(": ", 1)[1] for x in errs if x.startswith(row["id"] + ":")]
                (bad.append(f"{row['subject'] or '?'}: " + "; ".join(problems)) if problems else out.append(row))
            if bad:   # all or nothing per release, so a joint release is never half-added
                flagged += [(agency, item["url"], b) for b in bad]
                done[u] = {"on": TODAY, "result": "flagged"}
                continue
            existing += out
            added += out
            done[u] = {"on": TODAY, "result": "added " + ", ".join(r["id"] for r in out)}
    lines = []
    if added:
        lines += [f"### Added automatically ({len(added)})", "", "| ID | Date | Enforcer | Firm | Amount | Breach period |",
                  "|---|---|---|---|---|---|"]
        lines += [f"| {r['id']} | {r['action_date']} | {r['enforcer_agency']} | [{r['subject']}]({r['primary_source_url']}) | "
                  f"{r['currency']} {r['amount']}m | {r['conduct_period']} |" for r in added]
        lines += ["", ("Preview: these would be added." if preview else "They are on the site now, tagged *auto-captured*, and stay "
                  "out of the statistics until coded (next quarterly session)."), ""]
    if flagged:
        lines += [f"### Found but not added ({len(flagged)}): add by hand if relevant", ""]
        lines += [f"- [ ] {a}: [{u}]({u}) ({why})" for a, u, why in flagged]
        lines.append("")
    if failed:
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
