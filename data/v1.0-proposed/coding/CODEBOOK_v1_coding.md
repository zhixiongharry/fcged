# FCGED v1.0 coding manual (for coders)

You code enforcement actions from their **official source only** (regulator, prosecutor, court, government page or PDF). Code only what the source states. Never fill a gap from memory, news or inference. When the source is silent, use the missing-data codes below.

## Missing-data codes (use exactly)
- `ND` = not disclosed: you read the official source and it does not state this.
- `NA` = not applicable (e.g. no amount, no funds flow because the action is a pure designation).
- blank = not coded (do not leave blanks in your output; use ND or NA).

Jurisdiction lists: ISO 3166-1 alpha-3 codes separated by `;` (e.g. `MYS;CHE`). Hong Kong = HKG, Taiwan = TWN, UAE = ARE, UK = GBR, US = USA, BVI = VGB, Cayman = CYM, Seychelles = SYC.

---------------------------------------------------------------------------------------------------
## Layer 1 — What the enforcement action is

### 1. `instrument_class` (one value)
| Code | Use when the action is |
|---|---|
| `admin_penalty` | an administrative/regulatory financial penalty or fine (FCA final notice, HKMA pecuniary penalty, SFC fine, CBUAE financial sanction, BaFin administrative fine, MAS financial penalty) |
| `composition` | a composition penalty (MAS, Singapore) |
| `licence_action` | licence/approval revocation, withdrawal or cessation order with no financial penalty in the same action |
| `criminal_plea_or_conviction` | guilty plea, conviction or criminal fine/sentence of the entity |
| `dpa_npa` | deferred or non-prosecution agreement |
| `civil_settlement` | civil settlement/penalty, incl. OFAC civil penalty settlements, SEC/CFTC settled orders, court-ordered civil penalties after proceedings (e.g. AUSTRAC civil penalty orders) |
| `forfeiture` | civil or criminal forfeiture action/complaint as the main action |
| `charge` | criminal charges or indictment, not yet adjudicated |
| `conditional_warning` | conditional warning in lieu of prosecution |
| `designation` | sanctions designation or a regulatory finding/rule such as FinCEN section 311 |
| `global_resolution` | one row that records a coordinated multi-authority resolution as a whole |

If several instruments appear in one action (e.g. penalty + reprimand + remedial order), code the one carrying the most legal weight in this order: criminal_plea_or_conviction > dpa_npa > global_resolution > civil_settlement > admin_penalty > composition > forfeiture > charge > conditional_warning > licence_action > designation. Mention the others in `notes_coder`.

### 2. `underlying_conduct_status` (one value) — what the source establishes about underlying illicit conduct
| Code | Definition | Typical example |
|---|---|---|
| `control_failure_only` | The authority found deficiencies in AML/CFT/sanctions/tax-reporting **controls**. The source does **not** state that particular transactions or customers were linked to an identified crime or scheme. | HKMA penalty for CDD and monitoring failures |
| `control_failure_linked_scheme` | Control failures **and** the source ties them to transactions/customers of an identified illicit scheme, case or offender (named or clearly described). | MAS 1MDB-related penalties; FCA cum-ex reclaim cases; failures around a named fraudster |
| `offence_admitted_or_proven` | The entity pleaded guilty, was convicted, or admitted a statement of facts (DPA/NPA), or a court made findings of contravention after contested proceedings | BNP 2014 plea; NatWest 2021 conviction; AUSTRAC court-ordered penalty with admitted contraventions |
| `settled_no_admission` | Settlement of *apparent* or alleged violations without admission or adjudication | OFAC civil penalty settlement |
| `alleged_charged` | Charges, indictment or complaint; not adjudicated | DOJ indictment and forfeiture complaint |
| `designation_finding` | Executive designation or regulatory finding about the target | OFAC SDN designation; FinCEN 311 |

### 3. `crime_typology_primary` and `crime_typology_secondary` — the underlying illicit activity **the source documents**
Codes: `money_laundering`, `sanctions_violation`, `tax_evasion_or_tax_fraud`, `corruption_bribery_embezzlement`, `fraud_scam`, `narcotics`, `illegal_gambling`, `human_trafficking_forced_labour`, `terrorist_financing`, `cyber_theft_hacking`, `export_control_violation`, `none_documented`.
- For `control_failure_only` rows, primary = `none_documented` (the source documents control failures, not a crime).
- For `control_failure_linked_scheme`, code the scheme's crime as the source describes it (e.g. 1MDB = `corruption_bribery_embezzlement` if the source says misappropriation/corruption; otherwise `money_laundering`).
- Secondary: a second documented typology, else `NA`.

### 4. `control_failure_areas` (multi, `;`-separated, or `NA` if the action is not about controls)
`cdd` (customer due diligence / KYC / identification and verification), `edd_high_risk` (enhanced due diligence for high-risk customers), `pep`, `sow_sof` (source of wealth / source of funds), `ongoing_monitoring` (CDD refresh, ongoing customer monitoring), `transaction_monitoring`, `suspicious_reporting` (STR/SAR filing), `sanctions_screening`, `correspondent_banking`, `wire_transfer`, `record_keeping`, `governance_risk_assessment` (risk assessment, policies, senior management oversight, MLRO), `tax_reporting` (CRS/FATCA due diligence and reporting), `other`.
Code every area the source names. Do not infer areas the source does not mention.

---------------------------------------------------------------------------------------------------
## Layer 2 — Geopolitical mechanism

### 5. `geo_mechanism_primary` and `geo_mechanism_secondary`
The cross-border political-economy channel that the **source documents**. Not the general importance of the financial centre.

| Code | Use when the source documents |
|---|---|
| `sanctions_evasion` | dealings with sanctioned countries, persons or regimes, or evasion of sanctions |
| `export_control_diversion` | diversion of controlled goods/technology or false end-user representations |
| `kleptocracy_grand_corruption` | proceeds of corruption/embezzlement by public officials or state funds (incl. PEP wealth where corruption is stated) |
| `tax_secrecy_offshore` | cross-border tax evasion, offshore secrecy structures, cum-ex/dividend-withholding fraud, FATCA/CRS non-compliance |
| `transnational_organised_crime` | drug trafficking organisations, scam compounds, illegal gambling networks, forced labour or other organised criminal proceeds moved across borders |
| `terrorism_conflict` | terrorist financing or financing linked to armed conflict |
| `cyber_crypto_state` | crypto-asset or cyber-enabled laundering, incl. state-linked hacking |
| `cross_border_unspecified` | the source documents **foreign** customers, counterparties or funds flows, but no specific channel above |
| `none_documented` | the source documents no cross-border or geopolitical channel (purely domestic controls failure, or the source is silent on where customers or funds were) |

Rule: `none_documented` is a valid and expected value. Do not upgrade an action to a geopolitical channel because the institution is international or because you know the wider story. Secondary = `NA` if none.

### 6. `mechanism_evidence` (one value)
- `A_stated`: the official source for this row explicitly states the channel (e.g. "1MDB-related transactions", "Iranian customers", "cum-ex trades").
- `B_linked_official`: this row's source refers to a named case/scheme, and **another official source** (give its URL in `geo_evidence`) establishes the channel.
- `C_inferred`: researcher interpretation without an official statement. Use sparingly; such codes are excluded from main analyses.
- `NA`: for `none_documented`.

### 7. `coding_confidence`: `high` | `medium` | `low` — your confidence that another trained coder would code Layers 1–2 the same way from the same source.

---------------------------------------------------------------------------------------------------
## Layer 3 — Documented geography (each: ISO3 list, `ND` or `NA`)

Only jurisdictions **the official source states** in that role. Nationality of an accused person is NOT a funds jurisdiction.

| Field | Meaning |
|---|---|
| `booking_jurisdiction` | where the penalised entity/branch that committed the failings is located (e.g. Credit Suisse AG Singapore Branch → `SGP`) |
| `customer_jurisdictions` | where the customers or counterparties involved are stated to be based or resident (or their nationality only if the source frames the risk by nationality, e.g. "Iranian customers") |
| `funds_origin` | stated origin of the funds |
| `funds_transit` | stated intermediate jurisdictions the funds passed through |
| `funds_destination` | stated destination of the funds |
| `bo_jurisdictions` | stated jurisdiction of beneficial owners / controllers of customer structures |
| `target_jurisdictions` | sanctioned/targeted country or regime involved (e.g. `IRN`, `PRK`, `RUS`), or the jurisdiction where the scheme's victim/state is (e.g. `MYS` for 1MDB) |

`geo_evidence`: one short paraphrase per coded field with a locator, e.g. "customer: 'customers in Iran' (para 4.2); target: IRN". Max ~300 characters. If all are ND/NA, write `none stated`.

---------------------------------------------------------------------------------------------------
## Dates
- `conduct_start`, `conduct_end`: the period of the relevant conduct or failures **as stated in the source**: `YYYY`, `YYYY-MM` or `YYYY-MM-DD`; `ND` if not stated. If several periods, take the earliest start and the latest end, and list the parts in `notes_coder`.
- Do not use the inspection date as the conduct period unless the source says the failures were found as at that date (then use `ND` and note it).

---------------------------------------------------------------------------------------------------
## Other output fields
- `evidence_url`: the official URL(s) you actually read (`;`-separated).
- `issues_v06`: any factual problem you notice in the v0.6 values given to you (date, amount, subject, typology, linked jurisdictions, conduct_period). Write `none` if none.
- `notes_coder`: anything another coder needs to understand your choice (≤ 300 characters).

## Inclusion test (report, do not delete rows)
- `inclusion_check`: `in_scope` if the action is a financial-crime enforcement action (AML/CFT, sanctions, tax-evasion facilitation, financial-crime controls) by a public authority with an official source; else `out_of_scope` with the reason in `notes_coder`.

---------------------------------------------------------------------------------------------------
## Version 1.0.1 rules (added after the double-coding test and the independent QA review, 6 Dec 2026)

These rules settle the disagreements found in the blind test and the inconsistencies found in QA. They were applied to all rows by adjudication (see `adjudication.csv`).

R1. **Licensed activity is not a flow.** A firm's licensed cross-border business (e.g. remittance, cross-border wires) is not a documented cross-border flow. Code `cross_border_unspecified` only when the source describes foreign customers, counterparties or funds involved in the failings.

R2. **Grade B across an announcement.** When an announcement ties several firms' failings to the same named case, and another official source establishes that case's channel, every row of that announcement takes the channel with grade `B_linked_official`, and the rows share a `case_id`.

R3. **Layer consistency.** On a `control_failure_only` row, `geo_mechanism_primary` is `none_documented` or `cross_border_unspecified`. A specific channel requires that the source ties the failings to that channel; the row is then `control_failure_linked_scheme`. Exposure alone (e.g. one designated person held an account) does not make a channel.

R4. **Tax reporting.** CRS/FATCA due-diligence or reporting failures are the control area `tax_reporting`, not the channel `tax_secrecy_offshore`. That channel requires a documented cross-border tax-evasion or tax-fraud scheme (e.g. cum-ex reclaims).

R5. **Offences without a predicate crime.** A contested-court finding or plea of regulatory contraventions (e.g. AML programme failures) is `offence_admitted_or_proven` with `crime_typology_primary` = `none_documented` when no underlying crime is established.

R6. **Characterised, not proven.** For `control_failure_linked_scheme` rows, `crime_typology_primary` records the scheme as the authority characterises it, which may be suspected rather than proven (e.g. the FCA's "highly suggestive of financial crime" for cum-ex).

R7. **Individuals.** Actions against individuals only are `out_of_scope`. Actions that also proceed against property in rem (e.g. a forfeiture complaint) stay in scope.

R8. **Role discipline for geography.** Deposit or payment channels (e.g. casinos where funds were deposited) are `funds_transit`, not `funds_origin`, unless the source states the origin.
