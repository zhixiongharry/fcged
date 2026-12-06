# Phase 1: critical review of FCGED v0.6 (working notes)

Severity: H = undermines a main claim; M = limits use; L = presentation/consistency.

## Concept and theory
- H: No theoretical framework or literature review. The paper asserts a gap without engaging prior datasets (Corporate Prosecution Registry, Violation Tracker, fine tallies, Basel AML Index, FSI, sanctions databases) or theory (financial statecraft, weaponised interdependence, IFF, kleptocracy, offshore finance, AML-regime effectiveness).
- H: No research questions. "Three uses" are not questions; findings are descriptive without a question they answer.
- M: "Geopolitics" is in the title, but 113 of 152 rows (74%) and 70 of 89 census rows (79%) are coded `capital` ("capital flight and cross-border criminal proceeds, incl. control failures"), a residual category that, for most census rows, records an AML control failure with no documented cross-border channel.

## Classification
- H: Conflation of control failure with crime. `mechanism` mixes the regulatory finding (e.g. CDD failures) with a geopolitical channel. A HKMA penalty for CDD failures and a DOJ guilty plea for sanctions evasion both sit in a single mechanism field with no record of what was legally established.
- H: No distinction between admitted/proven offences, settlements without admission, allegations/charges and administrative designations (e.g. Prince Group indictment and forfeiture complaint vs BNP plea vs OFAC designation).
- M: One mechanism per row; no secondary mechanism; no evidence-strength or confidence flag; `geo_context` is free-text interpretation in the same table as facts.
- M: 45 distinct `action_type` strings and 35 `amount_type` strings: not analysable without normalisation.

## Geography
- H: `linked_jurisdictions` mixes roles (customer location, funds origin, sanctioned country, nationality of accused, reclaim jurisdiction) in one field; 49 of 152 rows populated; map "links" therefore have no consistent meaning.
- M: No distinction between institution HQ, booking location of the penalised entity and regulator; `subject_hq` is free text (e.g. "Hong Kong (CCB, China)").
- M: No convention separating "not disclosed" from "none" (domestic).

## Unit of analysis and integrity
- H: Overlapping observations without identifiers: global resolutions and their components (SCB 2019: FCGED-0012/0106; CS 2021: 0018/0113; Goldman 2020: 0016/0111), coordinated same-day actions (Prince Group/Huione: 0037/0038/0152) and multi-firm announcements (MAS 4 Jul 2025: 9 rows; HKMA 19 Nov 2021: 4 rows) are only flagged in notes. No announcement or case identifiers, so counts of actions, announcements and cases cannot be separated.
- H: Many rows from the same underlying scheme (1MDB: at least 10 rows across MAS and DOJ/SEC) inflate "geopolitical" counts if read as independent events.
- M: Amounts in nominal local currency only; no conversion; medians compared across currencies. Non-sanction figures (assets seized; FinCEN "illicit proceeds laundered" US$4bn for Huione, FCGED-0038; forfeiture complaint value) sit in the same `amount` field as penalties.
- M: Census definitions differ (FCA: firm penalties incl. criminal prosecution; HKMA: AMLO s.21 and SVF actions; MAS: named actions incl. licence revocations and a CAD/AGC conditional warning, FCGED-0111, which is not an MAS enforcement action).

## Validation
- M: v0.6 audit was thorough for facts but AI-run and adjudicated by the compiler; no inter-coder reliability for interpretive fields; release controls built but never run live; 4 values pending.

## Statistics
- M: Descriptives limited to counts and medians in local currency; no instrument mix, no conduct-status breakdown, no lag analysis, no uncertainty statement; chart caption still says v0.5.

## Events
- H: Before/after counts use announcement dates only. Most linked actions concern conduct that predates the event, so "after" mixes enforcement timing with conduct timing. Linking uses the mixed `linked_iso` and the broad mechanism, so links are not role-specific. 12 curated events, no selection rule.

## Minor
- L: Abstract says "authorities in 10 jurisdictions" (enforcer_country has 8 single countries plus joint US/UK and US/UK/CH). Doc title and chart caption still v0.5. "2026 covers only to 21 November" now stale (data accessed to 6 Dec 2026).
