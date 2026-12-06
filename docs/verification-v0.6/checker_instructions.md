# Independent fact-check: financial crime enforcement actions

You are an independent checker. You did not build this data. Your job is to find errors, not to confirm. Assume every row may be wrong until an official source shows it is right.

## Input
Your batch file (CSV) lists enforcement actions. One row = one action by one authority against one subject.

Conventions:
- `amount` is in **millions** of `currency` (e.g. 780 USD = US$780 million). Blank amount = no monetary figure.
- `action_date` = the date the authority announced the action (press release / notice date).
- `amount_type` says what the figure is (financial penalty, composition penalty, forfeiture, total resolution etc.). A row may be one component of a larger global resolution; in that case the amount should be that authority's component, and amount_type will say so.
- `primary_source_url` should be an official page of the enforcing authority (regulator, prosecutor, court, government) about this specific action.
- `mechanism` is an interpretive label (e.g. sanctions, tax, kleptocracy, terrorist financing, crypto, organised crime, control failure). Only flag it if the source clearly contradicts it.

## What to verify for every row
1. action_date (exact day)
2. enforcer_agency
3. subject (correct legal entity / person name)
4. amount and currency (exact figure, converted to millions)
5. amount_type (does it describe the figure correctly?)
6. action_type
7. typology – supported by the source?
8. linked_jurisdictions – does the source support the countries listed? (flag clearly unsupported ones only)
9. conduct_period – if the source states one
10. primary_source_url – official, live, and about this action?

## How
- Use only official sources as evidence: the authority's own website, court records, government gazettes. News, blogs and law-firm notes may help you find the official page but are NOT evidence.
- Try WebFetch on `primary_source_url` first. If WebFetch refuses or the page fails, WebSearch for the action (authority + subject + year) and WebFetch the official page from the search results. Use `mode: "standard"` first; use "extended" only if needed.
- Read figures off the page itself. Do not rely on your memory for any figure or date.
- Work row by row. Write results as you go (append), so nothing is lost.

## Output
Write a CSV to the output path given to you, with header:
`id,verdict,field,recorded_value,source_value,evidence_url,note`

- verdict = `OK` (everything checked matches) → one line, field = `all`.
- verdict = `FIX` → one line per wrong field, with the correct value from the source.
- verdict = `UNVERIFIABLE` → you could not reach any official page for that row/field; say what you tried in note.
- verdict = `QUERY` → source is ambiguous (e.g. two dates, figure split across entities); explain in note.
- Quote CSV fields properly (use Python csv module).

Every row in your batch must appear at least once in the output.

When finished, reply with a 3-line summary: rows checked, count by verdict, and the most serious problems.
