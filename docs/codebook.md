# FCGED codebook (v0.6)

## Unit of observation

- One row = one action by one authority against one subject.
- A joint announcement that discloses each firm's amount is split into one row per firm.
- An announcement that names no firms is one row (number of entities in `subject`, combined amount).
- A multi-authority global resolution is one row; separately published components are their own rows, flagged "Do not sum" in `notes`.

## Source tiers

- **1A**: official document (regulator release or notice, court or prosecutor filing, sanctions notice, government publication). All 152 rows' coded values rest on 1A sources.
- **1B**: law-firm brief or blockchain-analytics firm; used only as disclosed context in `notes`.

## Variables

| Variable | Definition |
| --- | --- |
| `id` | Stable identifier (FCGED-####); never reused |
| `action_date` | Date announced/filed (YYYY-MM-DD, or YYYY-MM where the day is unconfirmed) |
| `enforcer_country` | Enforcing jurisdiction(s), short code |
| `enforcer_iso` | ISO 3166 alpha-3 of enforcer(s), ';'-separated |
| `enforcer_agency` | Authority or authorities |
| `action_type` | Penalty, settlement, plea, DPA, designation, 311, charge, forfeiture, licence withdrawal |
| `subject` | Entity subject to the action (individuals as counts) |
| `subject_type` | Bank, private bank, VASP, casino, trust company, etc. |
| `subject_hq` | Headquarters country of subject |
| `amount` | Amount in millions, original currency (blank if none) |
| `currency` | ISO currency |
| `amount_type` | What the amount is: penalty, forfeiture, settlement, seized assets, transaction value… |
| `mechanism` | Primary geopolitical mechanism (taxonomy below) |
| `typology` | Short description of the typology |
| `linked_jurisdictions` | Jurisdictions named by the source as linked to the flows |
| `linked_iso` | ISO alpha-3 of linked jurisdictions (map field) |
| `conduct_period` | Period of underlying conduct as stated by the source |
| `geo_context` | Geopolitical context (interpretive) |
| `source_tier` | 1A official / 1B accepted expert |
| `source_name` | Issuing body of the source |
| `primary_source_url` | Link to the source document |
| `date_accessed` | Date the source was last checked |
| `archive_url` | Wayback Machine lookup for the source |
| `notes` | Caveats, 1B elements, items to confirm |
| `scope_status` | census = enforcer covered completely for its defined universe (FCA, HKMA, MAS); selected = case chosen for salience |

## Mechanism taxonomy

| Code | Name | Definition |
| --- | --- | --- |
| `sanctions` | Sanctions evasion & transshipment | Rerouting of flows or goods to avoid sanctions: USD clearing, front companies, shadow fleets. |
| `klepto` | Kleptocracy & PEP wealth | Capture of state assets by politically exposed persons and the laundering of the proceeds abroad. |
| `cyber` | Crypto & cyber-enabled laundering | Crypto platforms, mixers and cyber theft (incl. state-linked actors) used to move or hide value. |
| `tbml` | Trade-based ML & export-control diversion | Misrepresentation of goods, value or end-user to move value or restricted items. |
| `conflict` | Conflict, scam compounds & TF | Proceeds from conflict zones, scam compounds, trafficking or terrorist financing. |
| `capital` | Capital flight & cross-border criminal proceeds | Criminal or flight capital moved across borders, and the control failures that let it through. |
| `tax` | Tax evasion & offshore secrecy | Institutions helping clients hide assets from tax authorities (FATCA-era enforcement). |

## Coverage

| Enforcer | Universe | Period | Status | Rows | Checked against |
| --- | --- | --- | --- | --- | --- |
| UK Financial Conduct Authority (FCA) | Published FCA financial penalties on firms for AML or financial-crime systems-and-controls failings, including MLR breaches, cum-ex control failings and the NatWest MLR prosecution (excludes: Fines on individuals; actions with no financial penalty (e.g., voluntary restrictions)) | 2015 to 21 Nov 2026 | Census | 28 | FCA FOI response on MLR fines (Aug 2025, Annex A, 2017 to Jul 2025), cross-checked with FCA annual fines pages for 2015, 2016, 2025 and 2026 https://www.fca.org.uk/freedom-information/information-money-laundering-regulations-mlrs-august-2025 |
| Hong Kong Monetary Authority (HKMA) | Every action on the HKMA AML/CFT 'Disciplinary Actions' page (AMLO s.21 and PSSVFO AML actions), one row per institution (excludes: Non-AML conduct actions) | 31 Jul 2015 to 22 Jul 2025 (no later entries as of 22 Nov 2026) | Census | 25 | HKMA AML/CFT Disciplinary Actions page https://www.hkma.gov.hk/eng/key-functions/banking/anti-money-laundering-and-counter-financing-of-terrorism/disciplinary-actions/ |
| Monetary Authority of Singapore (MAS) | MAS-published AML/CFT actions naming a firm: financial and composition penalties, licence revocations and the 1MDB actions (excludes: Unnamed compositions counted only in MAS enforcement-report totals (e.g., S$6.4m for Jul 2017-Dec 2018 is not fully itemised); non-AML conduct actions) | 2016 to 21 Nov 2026 | Census of named, published actions | 36 | MAS Enforcement Actions list (from Mar 2017) and MAS 1MDB media releases (2016-17) https://www.mas.gov.sg/regulation/enforcement/enforcement-actions |
| All other enforcers (US agencies, CBUAE, AUSTRAC, SFC, BaFin, FI, Dutch OM, Singapore Police) | Selected high-salience or geopolitically relevant actions (excludes: Not exhaustive: do not compute shares or trends from these rows) | 2009 to 2026 | Selected (not a census) | 62 | Official releases found through targeted searches  |

## Limitations

- Enforcement counts measure supervisory action and disclosure, not crime.
- Selected rows are not a sample; use census rows for counts, shares and trends.
- Announcement dates differ from conduct periods, often by years.
- `mechanism` and `geo_context` involve judgement; no independent inter-coder test yet.
- Country context values are the latest available, not matched to each action's year.


## Verification fields and controls (from v0.6)

`verification_status` (added to the explorer and downloads at build time):

| Value | Meaning |
| --- | --- |
| `signed_off` | A reviewer confirmed date, enforcer, subject, amount, currency, amount type and source link against the official page, and none has changed since |
| `auto_verified` | Signed off automatically: passes every content rule; date, amount and subject found word for word in the official source, the amount within the same passage as the subject's name. Re-tested on every evidence run |
| `machine_matched` | Date, amount and subject were found word for word in the downloaded official source |
| `needs_review` | At least one of them was not found automatically (wording differs, page needs JavaScript, fetch failed) |
| `not_checked` | No evidence captured yet for the current values |

`data/fcged_evidence.csv` has one line per row and field (`action_date`, `amount`, `subject`): the recorded value, the match status, the verbatim quote, the URL fetched, the page's SHA-256, the capture date and the Wayback snapshot.

Matching rules: dates are searched in day-month-year, month-day-year, numeric (dd/mm/yyyy, dd.mm.yyyy, US m/d/yyyy), ISO, German and Chinese forms; a date found only in the source URL is `matched_in_url` and needs a reviewer note. Amounts (recorded in millions) match a figure in the source when equal at the recorded precision or within 0.05%, in forms such as "S$13.3m", "£21,091,300", "45.000.000 Euro" or "4,25 Mio.". Subjects match when every distinctive word of the name (or its bracketed short form) appears. In a release naming several firms, an amount could match another firm's figure, so automatic sign-off also requires the amount to appear within 500 characters of the subject's name (`amount_with_subject`). Automatic sign-off checks date, amount and subject only; enforcer, action type, typology and conduct period are covered by the content rules and the v0.6 full audit, not by the bot.

Conventions enforced by the build: `conduct_period` holds a year, or reads `Not stated in source`; a value still being checked is marked `Pending verification`, which the website accepts but a release does not; a month-only `action_date` needs a "Date precision" note.
