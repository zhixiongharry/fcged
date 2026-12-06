"""Find a row's recorded date, amount and subject verbatim in the text of its official source.

Pure functions only (no network), so they can be tested offline: python scripts/selftest.py
"""
import re
import unicodedata
from html.parser import HTMLParser

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
MONTHS_DE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
             "November", "Dezember"]
SCALE = {"billion": 1e9, "bn": 1e9, "b": 1e9, "milliarden": 1e9, "mrd": 1e9,
         "million": 1e6, "millions": 1e6, "mn": 1e6, "m": 1e6, "mio": 1e6, "millionen": 1e6}
GENERIC = {"limited", "ltd", "plc", "inc", "llp", "llc", "co", "company", "corporation", "corp", "the", "and", "of",
           "group", "holdings", "holding", "pte", "sa", "ag", "nv", "se", "gmbh", "bhd", "na", "n.a", "branch",
           "singapore", "hong", "kong", "hk", "liquidation", "in", "uk", "international", "financial", "bank"}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.skip += 1
        elif tag in ("p", "br", "div", "li", "tr", "h1", "h2", "h3", "h4", "td", "th", "section", "article"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.skip:
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.out.append(data)


def html_to_text(html):
    p = _Text()
    p.feed(html)
    return normalise("".join(p.out))


def normalise(t):
    t = unicodedata.normalize("NFKC", t).replace(" ", " ").replace("’", "'")
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return re.sub(r"\s*\n\s*", "\n", t).strip()


def quote_around(text, start, end, width=160):
    """The sentence-ish window around a match, for the evidence quote."""
    a = max(text.rfind("\n", 0, start), text.rfind(". ", 0, start - 1), start - width)
    b_candidates = [x for x in (text.find("\n", end), text.find(". ", end)) if x != -1]
    b = min(b_candidates + [end + width])
    return re.sub(r"\s+", " ", text[max(a, 0):b + 1]).strip(" .\n") + "."


# ---------- dates ----------
def date_patterns(iso):
    """Regexes for one recorded date (YYYY-MM-DD or YYYY-MM) in the formats regulators use."""
    p = [int(x) for x in iso.split("-")]
    y, m = p[0], p[1]
    mon, mde = MONTHS[m - 1], MONTHS_DE[m - 1]
    ab = mon[:3]
    pats = []
    if len(p) == 3:
        d = p[2]
        dd, mm = f"{d:02d}", f"{m:02d}"
        day = rf"0?{d}(?:st|nd|rd|th)?"
        pats += [
            rf"\b{day}\s+(?:{mon}|{ab}\.?)\s*,?\s+{y}\b",           # 16 August 2023 / 16 Aug 2023
            rf"\b(?:{mon}|{ab}\.?)\s+{day},?\s+{y}\b",               # August 16, 2023
            rf"\b0?{d}\.\s*{mde}\s+{y}\b",                             # 16. August 2023 (German)
            rf"\b{dd}\.{mm}\.{y}\b|\b{d}\.{m}\.{y}\b",                 # 16.08.2023
            rf"\b{dd}/{mm}/{y}\b|\b{d}/{m}/{y}\b",                     # 16/08/2023 (UK, HK, SG)
            rf"\b{m}/{d}/{y}\b|\b{mm}/{dd}/{y}\b",                     # 8/16/2023 (US)
            rf"\b{y}-{mm}-{dd}\b",
            rf"\b{y}年0?{m}月0?{d}日",                                  # Chinese
        ]
    else:
        pats += [rf"\b(?:{mon}|{ab}\.?)\s+{y}\b", rf"\b{mde}\s+{y}\b"]
    return [re.compile(x, re.I) for x in pats]


def url_date_patterns(iso):
    p = iso.split("-")
    if len(p) < 3:
        return []
    y, m, d = p
    return [re.compile(rx) for rx in (rf"{y}[_/-]?{m}[_/-]?{d}", rf"{y[2:]}{m}{d}(?!\d)")]


def find_date(text, iso, url=""):
    for rx in date_patterns(iso):
        mt = rx.search(text)
        if mt:
            return "matched", quote_around(text, mt.start(), mt.end())
    for rx in url_date_patterns(iso):
        if rx.search(url):
            return "matched_in_url", f"Date appears in the source URL: {url}"
    return "not_found", ""


# ---------- amounts ----------
_NUM = re.compile(
    r"(?<![\w.])(\d{1,3}(?:[,  ]\d{3})+(?:\.\d+)?|\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:[.,]\d+)?)"
    r"(?:\s*(billion|bn|b|milliarden|mrd\.?|millions?|mn|m|mio\.?|millionen))?(?![\w])", re.I)


def amounts_in(text):
    """Yield (value, start, end) for every money-like number in the text."""
    for mt in _NUM.finditer(text):
        raw, unit = mt.group(1), (mt.group(2) or "").lower().rstrip(".")
        if unit in ("b", "m") and not re.search(r"[$£€¥]|[A-Z]{2,3}\s*$", text[max(0, mt.start() - 4):mt.start()]):
            unit = ""  # bare "m"/"b" counts only right after a currency sign ("£12m", "US$1.1b")
        if unit:
            if re.fullmatch(r"\d+,\d{1,2}", raw):              # German decimal comma: 4,25 Mio.
                raw = raw.replace(",", ".")
            elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", raw):
                raw = raw.replace(".", "").replace(",", ".")
            else:
                raw = raw.replace(",", "").replace(" ", "").replace(" ", "")
            try:
                yield float(raw) * SCALE[unit], mt.start(), mt.end()
            except ValueError:
                continue
        else:
            if re.fullmatch(r"\d{1,3}([,  ]\d{3})+(\.\d+)?", raw):
                v = float(re.sub(r"[,  ]", "", raw))
            elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", raw):   # 45.000.000 or 4.250.000,00
                v = float(raw.replace(".", "").replace(",", "."))
            else:
                continue
            if v >= 10000:
                yield v, mt.start(), mt.end()


def amount_matches(value, recorded):
    """recorded is in millions, as a string ('13.3', '147.1902', '1000')."""
    target = float(recorded) * 1e6
    dp = len(recorded.split(".")[1]) if "." in recorded else 0
    if round(value / 1e6, dp) == round(float(recorded), dp):
        return True
    return abs(value - target) <= 0.0005 * target


def find_amount(text, recorded):
    if not recorded:
        return "not_applicable", ""
    for v, s, e in amounts_in(text):
        if amount_matches(v, recorded):
            return "matched", quote_around(text, s, e)
    return "not_found", ""


# ---------- subjects ----------
def _tokens(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return [t for t in re.findall(r"[a-z0-9]+(?:[.&'][a-z0-9]+)*", s) if t not in GENERIC and len(t) > 1]


def subject_candidates(subject):
    """The subject, its bracketed short form, and the name before any '(…)'."""
    out = [subject]
    inner = re.findall(r"\(([^)]*)\)", subject)
    outer = re.sub(r"\([^)]*\)", "", subject).strip(" ,;")
    out += [outer] + [x for x in inner if not re.search(r"liquidation|formerly|case", x, re.I)]
    return [c for c in dict.fromkeys(out) if c]


def subject_is_named(subject):
    s = subject.lower()
    return not (("unnamed" in s) or re.match(r"^(\d+|two|three|four|five|six|seven|eight|nine|ten)\b", s))


def find_subject(text, subject):
    if not subject_is_named(subject):
        return "not_applicable", ""
    low = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    for cand in subject_candidates(subject):
        toks = _tokens(cand)
        if not toks:
            continue
        # every distinctive word must appear, and the first one anchors the quote
        if all(re.search(rf"(?<![a-z0-9]){re.escape(t)}(?![a-z0-9])", low) for t in toks):
            mt = re.search(rf"(?<![A-Za-z0-9]){re.escape(toks[0])}(?![A-Za-z0-9])", text, re.I)
            if mt:
                return "matched", quote_around(text, mt.start(), mt.end())
            return "matched", f"All name words found in the source: {cand}"
    return "not_found", ""


# ---------- amount next to the subject ----------
def find_amount_near_subject(text, recorded, subject, window=500):
    """In releases naming several firms, the amount must sit in the same passage as this subject's name."""
    if not recorded or not subject_is_named(subject):
        return "not_applicable", ""
    for v, s, e in amounts_in(text):
        if not amount_matches(v, recorded):
            continue
        part = text[max(0, s - window):e + window]
        if find_subject(part, subject)[0] == "matched":
            return "matched", quote_around(text, s, e)
    return "not_found", ""
