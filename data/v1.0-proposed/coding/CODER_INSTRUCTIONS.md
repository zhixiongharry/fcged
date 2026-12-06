# Task: code enforcement actions for FCGED v1.0

1. Read `/home/claude/v1/CODEBOOK_v1_coding.md` in full. It is the only coding standard. Follow it literally.
2. Your batch CSV lists actions (one per row) with their basic facts and official source link(s).
3. For each row, open the official source (`primary_source_url`; `other_official_url` if given; for SFC `apps.sfc.hk/...gateway...doc?refNo=X` pages also try `https://apps.sfc.hk/edistributionWeb/api/news/list-content?refNo=X&lang=EN`, and for FCA press releases also the Final Notice PDF linked from them). Use WebFetch; if WebFetch refuses a URL, WebSearch for it (authority + subject + year) and WebFetch the official page from the results. Use only official pages (regulator, prosecutor, court, government) as evidence. News and law-firm notes may help you find a page but are never evidence.
4. Code every field below from what the source states. Ask the fetch tool precise questions (e.g. "Quote the sentences that state where the customers or funds were located, the period of the failures, and each breach area"), because it returns a summary, not the page.
5. Write results as you go with Python's csv module (append), so nothing is lost. Every input row must appear exactly once in your output.

Output CSV header (exact order):
`id,inclusion_check,instrument_class,underlying_conduct_status,crime_typology_primary,crime_typology_secondary,control_failure_areas,geo_mechanism_primary,geo_mechanism_secondary,mechanism_evidence,coding_confidence,booking_jurisdiction,customer_jurisdictions,funds_origin,funds_transit,funds_destination,bo_jurisdictions,target_jurisdictions,geo_evidence,conduct_start,conduct_end,evidence_url,issues_v06,notes_coder`

Rules that matter most:
- `none_documented` and `ND` are normal, expected answers. Most supervisory penalties for control failures document no geopolitical channel. Do not upgrade a code because the institution is international or because you know the wider story from outside the source.
- Nationality of an accused person is not a funds jurisdiction.
- If you cannot reach any official page for a row, still output the row: code only what the batch row itself proves (instrument from action_type), put `ND` elsewhere, `coding_confidence` = `low`, and explain in `notes_coder`.
- Work independently. Do not look at any other file in /home/claude except the codebook, these instructions and your batch.

When finished, reply in at most 5 lines: rows coded, counts of `underlying_conduct_status` and `geo_mechanism_primary`, number of rows with any non-ND geography, and the most important `issues_v06` found.
