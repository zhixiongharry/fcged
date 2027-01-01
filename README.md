# FCGED: Financial Crime & Geopolitics Enforcement Database

An action-level dataset of AML, sanctions, tax-evasion and financial-crime enforcement, each action sourced to an official document and coded for its geopolitical context. v0.6: 152 actions (2009–2026), census coverage for the UK FCA, HKMA and MAS (89 rows), plus geopolitical events, a Regulatory Watch and country context.

**Explorer:** https://YOUR-USERNAME.github.io/fcged/ · **Codebook:** `docs/codebook.md` · **Cite:** `CITATION.cff`

## How this repository runs itself

| What | When | Automatic? |
| --- | --- | --- |
| Rebuild and publish the explorer | Every push that changes `data/` | Yes |
| Check FCA, HKMA, MAS, CBUAE, AUSTRAC, OFAC and FATF pages for new items | 1st of each month | Yes, opens a GitHub issue to review |
| Add AML/CFT headlines to the News trends tab (Singapore and Hong Kong first) | Every evening | Yes; context only, never an enforcement row |
| Refresh World Bank Gini and governance scores | Quarterly | Yes, commits and republishes |
| Find each row's date, amount and subject word for word in its official source; archive the source | When the actions file changes, and monthly | Yes, updates `data/fcged_evidence.csv` and `review/signoff.csv` |
| Add new AML/CFT actions by MAS, HKMA and the FCA against firms | Every evening | Yes: facts read from the official release and checked against it; tagged *auto-captured* and kept out of the statistics until coded. Anything it cannot read with certainty goes to a GitHub issue |
| Add any other enforcement row | After you verify the official source | No (by hand) |
| Sign-off of each row | After each evidence run | Yes, where date, amount and subject are all found in the source; the rest need a reviewer (SETUP.md) |
| New DOI version on Zenodo | When "Publish release" passes the release gate | Yes, after the one-time Zenodo link |

## Add or fix a row

1. Open `data/fcged_actions.csv` on GitHub and click the pencil (or edit locally).
2. Add the row with the next unused ID (`FCGED-0153`, ...). Never reuse or renumber an ID.
3. Commit. The build checks the row against the content rules in `scripts/validate.py` (no placeholders, official domains only, valid dates, amounts and codes) and republishes. If a check fails, the Actions tab says which row and why.
4. The Capture evidence workflow then looks for the row's date, amount and subject in the source. Sign the row off in `review/signoff.csv` before the next release.

## Data files

| File | Contents |
| --- | --- |
| `data/fcged_actions.csv` | Enforcement actions |
| `data/fcged_geoevents.csv` | Geopolitical events (before/after counts are computed at build) |
| `data/fcged_regwatch.csv` | Regulatory Watch |
| `data/fcged_country_context.csv` | Gini, WID top-10% wealth share, WGI scores |
| `data/fatf_status.csv` | FATF lists (update by hand after each plenary: Feb, Jun, Oct) |
| `data/fcged_verification.csv` | Verification log: every row checked, with changes and evidence links |
| `data/fcged_scope.json` | Census universes and the official lists checked against |
| `data/fcged_evidence.csv` | Machine evidence: verbatim quote, page hash and snapshot for each row's date, amount and subject |
| `data/official_domains.txt` | The only domains accepted as primary sources |
| `review/signoff.csv` | Sign-off, one line per row (automatic or by a reviewer); required for a release |

## Quality controls

1. **Content rules** (`scripts/validate.py`), on every build: placeholders, unofficial domains, non-1A sources, malformed dates, amounts and codes stop the build.
2. **Machine evidence** (`scripts/capture_evidence.py`): the source is downloaded and the recorded date, amount and subject must appear in it word for word; the quote, page hash and a Wayback snapshot are stored.
3. **Sign-off** (`review/signoff.csv`): automatic (`auto_confirmed`) when date, amount and subject are all found word for word in the source, with the amount next to the subject's name; otherwise a reviewer confirms the row against the source. Any later change to a signed value voids the sign-off.
4. **Release gate** (`scripts/check_release.py`): a release, and so a DOI, is created only when 1–3 pass for every row.

## Use it correctly

Use census rows (`scope_status = census`) for counts and trends. Amounts are millions of the original currency; never add different `amount_type`s. Enforcement counts measure supervisory action, not crime.

## Licence

CC BY 4.0. Independent research using public information; views are the author's own and do not represent any employer. Not legal or investment advice.

## Proposed v1.0 (work in progress)

`data/v1.0-proposed/` holds the proposed v1.0: the same 152 actions recoded from their official sources in three layers (legal outcome, conduct and control failures, documented geopolitical channel with evidence grade), role-specific jurisdictions, announcement and case identifiers, USD amounts, a full change log against v0.6, a blind double-coding test, and all statistics. Regenerate with:

```
python scripts/build_v1.py     # dataset + change log
python scripts/agreement.py    # double-coding agreement
python scripts/v1_stats.py     # every table in the paper
```

v0.6 in `data/` is unchanged. v1.0 is released only after a human second coder repeats the reliability test (see the methodology document).

The explorer shows **v1.0 only**, with a status line ("validation in progress", from `"status"` in `release.json`) until codebook 1.0.2 and the second validation round are complete. The author's blind check of the 40-action sample is in `data/v1.0-proposed/coding/validation/`. `data/fcged_actions.csv` is the live data (v0.6 facts plus later corrections); `data/archive/fcged_actions_v0.6.csv` is the frozen v0.6 baseline that every change is logged against. On each push the site build reruns `build_v1.py` and `v1_stats.py`, so new rows appear at once (flagged "Not coded" until their v1.0 coding is added). Each quarter (6 Jan, Apr, Jul, Oct) the **Quarterly summary** workflow posts one issue with a bottom line, a status table and a to-do list.

v1.0.1 (follow-up pass): six of the sixteen open issues closed (N26, Guosen, TMF, J.P. Morgan source link, Ghana International Bank Decision Notice, cum-ex grouping). `fcged_open_issues_v1.csv` now has `status` and `resolution` columns.
