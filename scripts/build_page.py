"""Build the FCGED explorer (site/index.html) from the CSV files in data/.

The CSVs are the source of truth. Edit a row, push, and the GitHub Action rebuilds and redeploys the page.
Run locally:  python scripts/build_page.py
"""
import csv, html, json, re, sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import validate  # noqa: E402
from signoff_lib import SIGNOFF, evidence_by_row, read, row_status  # noqa: E402
DATA, SITE = ROOT / "data", ROOT / "site"


def num(v):
    """'780' -> 780, '7.5' -> 7.5, '' -> ''."""
    if v is None or v == "":
        return ""
    try:
        f = float(v)
        return int(f) if f.is_integer() and "." not in v else f
    except ValueError:
        return v


def rows(name):
    with open(DATA / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def dt(s):
    p = s.split("-")
    return date(int(p[0]), int(p[1]) if len(p) > 1 else 1, int(p[2]) if len(p) > 2 else 1)


SITE_URL = "https://zhixiongharry.github.io/fcged/"
REPO_RAW = "https://raw.githubusercontent.com/zhixiongharry/fcged/main/"


def dataset_jsonld(rel, actions, census, events, reg, ctx):
    """schema.org Dataset markup so Google Dataset Search can index FCGED. Rebuilt on every build, so counts stay current.
    Rules: developers.google.com/search/docs/appearance/structured-data/dataset"""
    years = sorted(a["action_date"][:4] for a in actions if a.get("action_date"))
    by = {}
    for a in census:
        by[a["enforcer_agency"]] = by.get(a["enforcer_agency"], 0) + 1
    desc = (f"The Financial Crime & Geopolitics Enforcement Database (FCGED) is an open, action-level dataset of "
            f"anti-money laundering, sanctions, tax-evasion and financial-crime enforcement actions ({len(actions)} actions, "
            f"{years[0]}-{years[-1]}). Every action is sourced to an official regulator or court document and coded in three layers: "
            f"what the authority established, the underlying crime and failed controls, and the cross-border channel the source "
            f"documents (for example sanctions evasion, kleptocracy, offshore tax secrecy, transnational organised crime or "
            f"crypto-enabled laundering). Census coverage of every qualifying published action for the UK Financial Conduct "
            f"Authority ({by.get('FCA', 0)}), the Hong Kong Monetary Authority ({by.get('HKMA', 0)}) and the Monetary Authority of "
            f"Singapore ({by.get('MAS', 0)}); other rows are selected cases. Linked tables: {len(events)} dated geopolitical events "
            f"(sanctions, export controls, FATF listings), {len(reg)} regulatory changes, country context for {len(ctx)} countries "
            f"(inequality, governance, FATF status), and official yearly suspicious transaction report totals for Singapore, "
            f"Hong Kong and the UK. Coding is AI-assisted under a written codebook and checked by blind double coding"
            + (" (validation in progress)." if "validation" in rel.get("status", "") else "."))
    csv = lambda name, file, url, what: {"@type": "DataDownload", "name": name, "description": what, "encodingFormat": "text/csv", "contentUrl": url}
    d = {
        "@context": "https://schema.org/", "@type": "Dataset",
        "name": "Financial Crime & Geopolitics Enforcement Database (FCGED)", "alternateName": "FCGED",
        "description": desc, "url": SITE_URL, "version": rel["version"],
        "datePublished": rel["release_date"], "dateModified": date.today().isoformat(),
        "isAccessibleForFree": True, "license": "https://creativecommons.org/licenses/by/4.0/",
        "creator": {"@type": "Person", "name": "Zhi Xiong Harry Teo", "givenName": "Zhi Xiong Harry", "familyName": "Teo",
                    "url": "https://sites.google.com/view/teozhixiongharry"},
        "keywords": ["anti-money laundering", "AML", "counter-terrorist financing", "CFT", "sanctions", "sanctions evasion",
                     "financial crime", "enforcement actions", "regulatory enforcement", "geopolitics", "kleptocracy",
                     "tax evasion", "suspicious transaction reports", "FATF", "Singapore", "Hong Kong", "United Kingdom"],
        "temporalCoverage": f"{years[0]}/{years[-1]}",
        "spatialCoverage": {"@type": "Place", "name": "Worldwide; census coverage for the United Kingdom, Hong Kong and Singapore"},
        "variableMeasured": ["enforcement action date", "enforcing authority", "subject", "action type", "amount (2024 US dollars)",
                             "what the authority established", "control failure areas", "cross-border channel", "evidence grade",
                             "counterpart jurisdictions", "geopolitical event links"],
        "measurementTechnique": "Manual collection from official enforcement notices, coded under a written codebook; blind double coding for validation",
        "distribution": [
            csv("Enforcement actions", "fcged_actions.csv", SITE_URL + "data/fcged_actions.csv", "One row per enforcement action with its official source"),
            csv("Enforcement actions, v1.0 coding", "fcged_actions_v1.csv", REPO_RAW + "data/v1.0-proposed/fcged_actions_v1.csv", "Three-layer v1.0 coding of every action"),
            csv("Geopolitical events", "fcged_geoevents.csv", SITE_URL + "data/fcged_geoevents.csv", "Dated sanctions, export-control and FATF listing events"),
            csv("Regulatory Watch", "fcged_regwatch.csv", SITE_URL + "data/fcged_regwatch.csv", "Regulatory and standard-setting changes"),
            csv("Country context", "fcged_country_context.csv", SITE_URL + "data/fcged_country_context.csv", "Inequality, governance and FATF status by country"),
            csv("Suspicious transaction reports", "fiu_reports.csv", SITE_URL + "data/fiu_reports.csv", "Official yearly STR/SAR totals for Singapore, Hong Kong and the UK"),
        ],
        "sameAs": "https://github.com/zhixiongharry/fcged",
    }
    if rel.get("orcid"):
        d["creator"]["sameAs"] = "https://orcid.org/" + rel["orcid"].split("orcid.org/")[-1]
    if rel.get("doi"):
        d["identifier"] = "https://doi.org/" + rel["doi"]
        d["includedInDataCatalog"] = {"@type": "DataCatalog", "name": "Zenodo", "url": "https://zenodo.org"}
    if rel.get("paper_url"):
        d["citation"] = rel["paper_url"]
    assert 50 <= len(desc) <= 5000, "Dataset description must be 50-5000 characters"
    return d


def main():
    rel = json.loads((ROOT / "release.json").read_text())
    actions = rows("fcged_actions.csv")
    for a in actions:
        a["amount"] = num(a["amount"])
    raw_rows = rows("fcged_actions.csv")
    errs, pending = validate.check(raw_rows)
    if errs:
        sys.exit("Build stopped. Fix these rows in data/fcged_actions.csv:\n" + "\n".join("  " + x for x in errs))
    for x in pending:
        print("pending:", x)
    ev, so = evidence_by_row(), {r["id"]: r for r in read(SIGNOFF)}
    raw_by_id = {r["id"]: r for r in raw_rows}
    for a in actions:
        a["verification_status"] = row_status(raw_by_id[a["id"]], ev, so)

    # events: before/after counts are recomputed from the current actions
    events = rows("fcged_geoevents.csv")
    for e in events:
        mechs, t = set(e["mechanisms"].split(";")), e["target_iso"]
        linked = [a for a in actions if t and t in a["linked_iso"].split(";") and a["mechanism"] in mechs]
        before = [a for a in linked if dt(a["action_date"]) < dt(e["date"])]
        after = [a for a in linked if dt(a["action_date"]) >= dt(e["date"])]
        e["actions_before"], e["actions_after"] = len(before), len(after)
        e["first_action_after"] = min((a["action_date"] for a in after), default="")
        e["lag_days_first_after"] = (dt(e["first_action_after"]) - dt(e["date"])).days if after else ""
        e["linked_action_ids"] = ";".join(a["id"] for a in sorted(linked, key=lambda a: a["action_date"]))

    fatf = {r["iso_numeric"]: [r["fatf_status"], r["jurisdiction"]] for r in rows("fatf_status.csv")}

    ctx, wgi_years = {}, []
    for r in rows("fcged_country_context.csv"):
        ctx[r["iso_numeric"]] = [r["country"], num(r["gini"]), num(r["gini_year"]), num(r["top10_wealth_share_pct"]), num(r["top10_year"]),
                                 num(r["wgi_control_of_corruption"]), r["wgi_cc_year"], num(r["wgi_political_stability"]), r["wgi_pv_year"]]
        if r["wgi_cc_year"]:
            wgi_years.append(r["wgi_cc_year"])

    scope = json.loads((DATA / "fcged_scope.json").read_text(encoding="utf-8"))
    census = [a for a in actions if a["scope_status"] == "census"]
    counts = {"FCA": 0, "HKMA": 0, "MAS": 0}
    for a in census:
        counts[a["enforcer_agency"]] = counts.get(a["enforcer_agency"], 0) + 1
    for s in scope:
        key = "FCA" if "FCA" in s["enforcer"] else "HKMA" if "HKMA" in s["enforcer"] else "MAS" if "MAS" in s["enforcer"] else None
        s["rows"] = counts.get(key, 0) if key else len(actions) - len(census)

    # v1.0 proposed coding: merged by id as extra fields, shown only when the explorer's "v1.0 proposed" view is on.
    # The released v0.6 fields are never overwritten.
    V1 = DATA / "v1.0-proposed"
    v1s = None
    if (V1 / "fcged_actions_v1.csv").exists():
        v06keys = set(actions[0].keys())
        v1 = {r["id"]: r for r in rows("v1.0-proposed/fcged_actions_v1.csv")}
        for a in actions:
            r = v1.get(a["id"], {})
            for k, v in r.items():
                if k not in v06keys:
                    a[k] = v
            for k in v06keys:  # v0.6 fields that v1.0 revises are carried as v1__<field>
                if k in r and k not in ("amount", "verification_status") and r[k] != str(a[k]):
                    a["v1__" + k] = r[k]
        issues = rows("v1.0-proposed/fcged_open_issues_v1.csv")
        v1s = {"summary": json.loads((V1 / "stats" / "summary.json").read_text()),
               "agreement": json.loads((V1 / "stats" / "agreement_summary.json").read_text()),
               "issues_open": sum(1 for i in issues if i.get("status", "open") == "open"), "issues_total": len(issues)}

    # news trends (context only, never part of the actions data). Two sources, each optional:
    #   GDELT global news 2017- (scripts/news_trend.py, monthly job), Guardian 2000- (scripts/news_longrun.py,
    #   monthly job, needs a key)
    nseries, nrun = [], []
    if (DATA / "news_trend.csv").exists() and (DATA / "news_trend_meta.json").exists():
        meta = json.loads((DATA / "news_trend_meta.json").read_text(encoding="utf-8"))
        nrun.append(meta.get("last_run_utc", ""))
        pts = {}
        for r in rows("news_trend.csv"):
            pts.setdefault(r["series"], []).append([r["month"], int(r["matching_articles"]), int(r["monitored_articles"])])
        nseries += [{"key": s["key"], "label": s["label"], "colour": s["colour"], "group": "gdelt", "kind": "share", "res": "m",
                     "points": sorted(pts.get(s["key"], []))} for s in meta["series"]]
    if (DATA / "news_longrun.csv").exists():
        lr, by = rows("news_longrun.csv"), {}
        for r in lr:
            by.setdefault(r["source"], {})[r["year"]] = r
        last = max(int(r["year"]) for r in lr)
        need = {str(y) for y in range(2000, last + 1)}
        srcs = sorted(s for s, ys in by.items() if need <= set(ys) and s == "guardian")  # an outlet is used only if it covers every year
        for s in sorted(set(by) - set(srcs)):
            print(f"news_longrun: {s} left out (not a current source, or missing years: run the news job with 'full' ticked)")
        if srcs:
            lmeta = json.loads((DATA / "news_longrun_meta.json").read_text()) if (DATA / "news_longrun_meta.json").exists() else {}
            nrun.append(lmeta.get("last_run_utc", ""))
            names = {"guardian": "The Guardian"}
            pts = [[y, sum(int(by[s][y]["matching_articles"]) for s in srcs), sum(int(by[s][y]["all_articles"]) for s in srcs),
                    min(int(by[s][y]["complete"]) for s in srcs)] for y in sorted(need)]
            nseries.append({"key": "longrun", "label": "UK news (" + " + ".join(names.get(s, s) for s in srcs) + ")", "colour": "#7A6038",
                            "group": "longrun", "kind": "share", "res": "y", "points": pts, "through": lmeta.get("through", "")})
    for x in nseries:
        if x["res"] == "m" and x["points"]:
            x["through"] = x["points"][-1][0]
    news = {"run": max([d for d in nrun if d], default=""), "series": [x for x in nseries if x["points"]]} if nseries else None
    heads = rows("news_headlines.csv") if (DATA / "news_headlines.csv").exists() else []
    recent = sorted({h["month"] for h in heads}, reverse=True)[:6]   # the page shows six months; the CSV keeps 24
    heads = [h for h in heads if h["month"] in recent]
    fiu = [dict(r, reports=int(r["reports"]), year=int(r["year"])) for r in rows("fiu_reports.csv")] if (DATA / "fiu_reports.csv").exists() else []  # official STR/SAR totals, updated by hand once a year

    ver = rows("fcged_verification.csv")
    reg = rows("fcged_regwatch.csv")
    mp = json.loads((SITE / "map.json").read_text())
    iso = json.loads((SITE / "iso.json").read_text())

    s = (SITE / "template.html").read_text(encoding="utf-8")
    yr = max(wgi_years) if wgi_years else ""
    s = s.replace("__WGIOPTS__", '<option value="cc">Layer: control of corruption (WGI)</option><option value="pv">Layer: political stability (WGI)</option>')
    s = s.replace("__WGICB__", f"<li><code>wgi_control_of_corruption</code>, <code>wgi_political_stability</code>: World Bank Worldwide Governance Indicators (source 3), series GOV_WGI_CC.EST and GOV_WGI_PV.EST, most recent value (mostly {yr}). Estimates run from about −2.5 (weak) to +2.5 (strong); the map shades weaker governance darker. Perception-based composite indicators with confidence intervals; small differences are not meaningful.</li>")
    s = s.replace("__WGILOG__", ", WGI control of corruption and WGI political stability (World Bank)")
    paper = rel.get("paper_url", "")
    doi = rel.get("doi", "")
    extra = (f' Data paper: <a href="{paper}" target="_blank" rel="noopener">read it here</a>.' if paper else "") + \
            (f' DOI: <a href="https://doi.org/{doi}" target="_blank" rel="noopener">{doi}</a>.' if doi else "")
    j = lambda o: json.dumps(o, ensure_ascii=False)
    rep = {"__VERSION__": rel["version"], "__VSTATUS__": rel.get("status", ""), "__DATE__": rel["release_date"], "__DATA__": j(actions), "__REG__": j(reg),
           "__MAP__": json.dumps(mp, separators=(",", ":")), "__ISO__": json.dumps(iso), "__CTXD__": json.dumps(ctx, ensure_ascii=False, separators=(",", ":")),
           "__EV__": j(events), "__FATF__": j(fatf), "__SCOPE__": j(scope), "__VER__": j(ver), "__PAPER__": extra, "__V1S__": j(v1s), "__NEWS__": json.dumps(news, ensure_ascii=False, separators=(",", ":")), "__FIU__": json.dumps(fiu, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"), "__HEADS__": json.dumps(heads, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"),
           "__W__": str(mp["W"]), "__H__": str(mp["H"])}
    ld = dataset_jsonld(rel, actions, census, events, reg, ctx)
    head = (f'<meta name="description" content="{html.escape(ld["description"][:300].rsplit(" ", 1)[0])}…">\n'
            f'<link rel="canonical" href="{SITE_URL}">\n'
            + (f'<meta name="google-site-verification" content="{rel["google_site_verification"]}">\n' if rel.get("google_site_verification") else "")
            + '<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=False, indent=1).replace("</", "<\\/") + "</script>")
    rep["__HEADMETA__"] = head
    (SITE / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      f'<url><loc>{SITE_URL}</loc><lastmod>{date.today().isoformat()}</lastmod></url>\n</urlset>\n', encoding="utf-8")
    for k, v in rep.items():
        s = s.replace(k, v)
    left = re.findall(r"__[A-Z]+__", s)
    if left:
        sys.exit("Unfilled placeholders: " + ", ".join(sorted(set(left))))
    out = SITE / "index.html"
    out.write_text(s, encoding="utf-8")
    print(f"Built {out.relative_to(ROOT)}: {len(actions)} actions ({len(census)} census), {len(events)} events, {len(reg)} regulatory items, {len(ctx)} countries")


if __name__ == "__main__":
    main()
