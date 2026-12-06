# FCGED v1.0 (proposed): independent QA report

Reviewer: independent QA (did not build the dataset). Date: 2026-12-06.
Scope: paper doc c66a3d91-4e9d (rev 16), methodology doc 2fc3d64b-5ade (rev 12), repo /home/claude/repo/fcged (read-only; all reruns in /tmp/qa_repo).
Format: SEVERITY | location | problem | correct value or fix.

Totals: **5 high, 23 medium, 22 low** (50 issues, including the 2 low issues written inline in §4).

---

## 1. Reproducibility

Result: the three scripts reproduce the repository's outputs exactly. I copied the repo to /tmp/qa_repo and ran build_v1.py, agreement.py and v1_stats.py in that order (exit 0). Then `diff -r /home/claude/repo/fcged /tmp/qa_repo` found no differences. The v0.6 file data/fcged_actions.csv has the same md5 before and after the run (bb22e9b1b3dba6460f6e41b5a2e0149c), and build_v1.py never writes to it. There is no git history, so I could not check it against the original v0.6 release.

- MEDIUM | review/signoff.csv; data/fcged_evidence.csv | The release controls have never run. All 152 sign-off rows read `machine_check = date: not_checked | amount: not_checked | subject: not_checked`, with no decision and no reviewer. data/fcged_evidence.csv does not exist, although the README lists it. | State that no row has machine evidence or sign-off yet, or run capture_evidence.py and the sign-off first.
- LOW | coding/blind_sample_ids.txt; methodology "random.sample, seed 20261206, from the 152 IDs" | The 40 IDs come back only from `random.sample(sorted(ids), 40)`. The v0.6 file order gives 12 of 40, and no script does the draw. | Document "sorted IDs", or add the draw to agreement.py.
- LOW | wb_fx_cpi.json, fcged_open_issues_v1.csv, references_v1.csv | These are hand-made inputs, and no script fetches the World Bank data. Paper §9 says the scripts regenerate "every figure from these inputs", which holds only once these files are given. | Add a fetch script for FX/CPI, or say these files are fixed inputs.
- LOW | scripts/agreement.py `counterpart()` | Agreement on counterparts is measured on a different construct from the published field: it does not drop the enforcer's own jurisdiction. For example, FCGED-0001 was scored CHE;USA against USA. | Reuse build_v1's definition, after fixing the bug in §3.
- LOW | build_v1.py console line | It prints "changes to v0.6 values 56", but 41 of those 56 lines adjudicate new v1 fields, so only 15 v0.6 values changed (which the paper states correctly). | Relabel the counter.

## 2. Numbers (paper abstract and §§3–8; methodology validation, change log, roadmap)

Verified correct against stats/ and the data:
- Totals: 152/151; census 88 (FCA 28, HKMA 25, MAS 35); 126 and 140; 63 and 82 (announcements and cases, all and census); 55 (63%), 32, 1; 26 (30%); 20/82; 52/151; 40/139.
- Instruments: 27+1; 25; 26/8/1.
- Penalties and lag: medians £12.2m, HK$6.0m, S$1.1m; 15.6 (3.0–69.5), 0.82 (0.48–1.28), 0.96 (0.32–1.99); ratios 19× and 16×; lags 4.8/3.3/2.3 with their IQRs and n; 13 MAS excluded.
- All 24 control-area percentages; 52/88 = 59% and 10/88 = 11%; 70 "capital" rows in v0.6 census.
- Agreement table (all eight rows) and 81/64/7 confidence ratings; 15 corrections in 14 rows; 11 open issues; 33 new fields.
- Event links: 31 links, 15 actions, 7 events, 16/11/0/2/0/2.
- Change-log table: 102/102, 46/46, 41/17, 15/14; 139 rows changed beyond the new fields; no v0.6 date, amount or subject changed.

Mismatches:
- HIGH | Abstract; §7 ("27 of 31 links … conduct ended before") | The headline is mechanically inflated in two ways.
  - 16 of the 27 links are actions announced *before* the event, which must concern earlier conduct. Of the 15 links announced after the event, 11 concern conduct that had ended.
  - 10 of the 31 links match only because `cross_border_unspecified` is mapped to the event tag "capital". These are all the Russia links: FCGED-0008, 0020, 0043, 0044, 0133 × GE-005/GE-009. The paper itself excludes `cross_border_unspecified` from "specific channels".
  - HSBC (0002) is linked to GE-007 (FATF Myanmar listing) only by joining its TOC code (Mexican cartels) to MMR, which comes from its sanctions target.
  - Fix: report announced-after links only, and match target and channel on the same documented role. Without cbu-only links there are 21 links, 10 actions and 5 events (DPRK, Iran, Myanmar). 12 of those links are announced after the event, and 8 of the 12 concern conduct that had ended.
- MEDIUM | Abstract and §6.4 ("20 of 82 census cases") | Case grouping does not follow the paper's own case rule. The nine MAS 4 Jul 2025 rows (FCGED-0028–0036) arise from the Aug 2023 case but have case_id NA, and §6.1/6.3 call them that case. | Grouping them gives **12 of 74** (16%). Also grouping Wirecard (0055–0058) gives 12 of 72. Also grouping the 7 FCA cum-ex rows, all Solo Group clients, gives 6 of 66.
- MEDIUM | §6.5 ("38 of 151"; table: United States 9 / 3) | A build bug puts the co-enforcer USA in counterpart_jurisdictions of FCGED-0012, 0018 and 0037 (see §3). | United States selected = **0** (t8: 9 actions, not 12). Rows with any counterpart = **37 of 151**.
- MEDIUM | §8 and roadmap step 7 ("42 of 151 actions state no conduct end") | Only **41** have conduct_end = ND. The 42nd, FCGED-0019, is silently dropped as a negative lag: its month-only end 2022-08 is set to the 15th, after the 8 Aug 2022 action. | Say 41, and disclose the negative-lag exclusion (or use the 1st or the action date for same-month ends).
- MEDIUM | Abstract and §6.2 ("2025 US$"); methodology "expressed in 2025 USD" | us_cpi ends in **2024** (max key 2024). amount_usd_2025 is therefore 2024 US$, and 2025–26 amounts are not deflated at all. | Relabel as "2024 US$" or add 2025 CPI. Disclose this in the §8 amounts limitation.
- MEDIUM | §3 ("1MDB … nine actions across MAS and US authorities") | The nine rows are 7 MAS, 1 DOJ/SEC/Fed (0016) and 1 Singapore CAD/AGC (0111). | "…across MAS, US and Singapore criminal authorities".
- MEDIUM | §5 Facts ("Six rows had a wrong or unofficially sourced date, subject or amount") | This cannot be reproduced from data/fcged_verification.csv.
  - 96 rows are marked "corrected".
  - 17 rows changed a date, subject or amount: 6 action_date, 9 subject, 2 amount, plus an amount added to 0073.
  - 23 primary_source_url values were replaced, and 46 conduct_period values changed.
  - The "earlier 30-row sample" has no file in the repo.
  - Fix: give the counts by field, or define "six" and list the IDs. Say that the checkers were AI instances (as the file records), not humans.
- LOW | §3 ("FCA (28 actions, 2015 to 2026)") | The last FCA census action is 2025-12-12. | "2015 to 2025".
- LOW | §3 ("authorities in nine jurisdictions … FINMA appears once") | enforcer_iso has 10 distinct codes including CHE. | "nine jurisdictions plus Switzerland (once, jointly)".
- LOW | §3 (list of selected-row authorities) | The list omits the UK FCDO (0037) and the FCA's joint resolutions (0012, 0018). | Add them.
- LOW | §6.6 ("79%") | 70/88 = 79.5%. | **80%**.
- LOW | §6.6 ("reclassified 102 of 152 … capital→none 81") | The denominators are mixed: 102 includes out-of-scope FCGED-0091, but 81 is in-scope only. On all 152 rows the capital→none count is **82**. | Use one base.
- LOW | §6.5 ("Census jurisdictions come almost entirely from the seven FCA cum-ex cases") | Only 7 of the 16 census rows with counterparts are cum-ex. RUS, CYP, EST, LVA, BGD, KWT, QAT, IRQ, MOZ and IRN come from other rows, and ARE's 6 includes SCB 0106. | "The most frequent census jurisdictions come from the cum-ex cases."
- LOW | §5 ("Two rules caused it") | 7 rows disagreed on channel. 4 were the remittance rule (0079, 0080, 0082, 0083), 2 the B rule (0030, 0035), and 1 was neither (Swedbank 0043, cbu vs none). | "Two rules caused six of seven."
- LOW | Abstract ("Most actions linked …") | The unit is links (31), not actions (15). | "Most links".
- LOW | §4 ("13 control areas"); methodology lists 12 names | The codebook has 13 named areas plus `other`, and t5 shows 12 named plus `other` (tax_reporting is never used). | Harmonise.
- LOW | Methodology, Statistical methods ("Selected rows appear only in case tables"; "ND is excluded from denominators") | Both are contradicted. The paper reports 52/151, 38/151 and all-in-scope lags, and the 151 includes the 2 ND rows (0047, 0093). | Either drop the rules or apply them: 52 of 149 coded.

## 3. Internal consistency of fcged_actions_v1.csv

Checks that passed:
- No invalid ISO3 code in any geography, HQ or enforcer field (checked against pycountry).
- No conduct_start after conduct_end.
- No amount_usd on a non-sanction class, and every sanction-class amount is converted.
- Census rows are FCA/HKMA/MAS only.
- `none_documented` ↔ evidence NA is consistent (83/83), and every specific mechanism has grade A or B.
- Announcement groups share a date, and different URLs are merged only for HKMA 19 Nov 2021.
- No script sums totals and components.

Issues:
- MEDIUM | FCGED-0069 (Starling, census) | Its layers contradict each other: control_failure_only + crime none_documented, yet geo = sanctions_evasion (A). It counts in the census "26". The coder flagged it as borderline and it is listed in open issues. | Either code it control_failure_only/none_documented with no channel, or code it linked_scheme with sanctions_violation. Under the first, the census specific count is **25/88**.
- MEDIUM | FCGED-0073 (CBUAE CRS/FATCA) | control_failure_only + none_documented, yet geo = tax_secrecy_offshore (A). The coder notes "no evasion scheme documented". The codebook files reporting failures under a "geopolitical channel", which breaks its own layer separation. | Remove FATCA/CRS non-compliance from the channel definition, and code it as a control area (tax_reporting).
- MEDIUM | FCGED-0022, 0027, 0152 (subject_type "Individuals") | These are in_scope although the inclusion rule excludes "actions against individuals only". All three carry specific channels. | Mark them out_of_scope or change the rule. With them out, the all in-scope count is **49 of 148**.
- MEDIUM | build_v1.py step 3 (`x != r["enforcer_iso"]`) | The comparison uses the joined string, so a co-enforcer stays in counterpart_jurisdictions: FCGED-0012 (USA), 0018 (USA), 0037 (USA). | Split enforcer_iso on ";" before excluding.
- MEDIUM | case_id for FCGED-0028–0036, 0055–0058 and the 7 cum-ex rows (0112, 0114, 0125, 0131, 0132, 0140, 0141) | These rows are NA although they share one scheme. | Create CASE-SG-2023, CASE-WIRECARD and (if the Final Notices confirm Solo Group for all 7) CASE-SOLO-CUMEX.
- MEDIUM | FCGED-0111 | enforcer_agency is still "MAS", while the reason for moving it out of the census is "not MAS". The release also shows MAS issued GSSP a s.101 SFA direction. | Set enforcer_agency to "CAD / AGC (MAS direction)" and reword the reason: the MAS direction is not a census instrument.
- LOW | FCGED-0015, 0021, 0064 | offence_admitted_or_proven with crime none_documented. This is defensible (regulatory contraventions), but the codebook has no rule for it. | Add one.
- LOW | FCGED-0047 | inclusion_check = ND, which the dictionary does not allow (in_scope/out_of_scope). v1_stats counts it as in-scope. | Code it in_scope pending, or add ND to the dictionary.
- LOW | amount_class vs amount_role | 16 rows have class resolution_total but only 3 have that role. 0106 is role component with class penalty, while 0113 is component/component_payment. | Harmonise.
- LOW | FCGED-0002; FCGED-0044 | 0002 has conduct_start ND although conduct_period now reads "Mid-1990s–Sep 2006". 0044 still has conduct_period "Not stated in source" while v1 codes 2015–2019-03. | Align them, and log the change.
- LOW | FCGED-0144 (and 0091) | The CBUAE PDF gives no currency, so AED is assumed. Open issues list this only for 0076, 0084 and 0087. | Add these rows.

## 4. Source spot-check (random.seed(77); random.sample of sorted non-blind IDs, k = 8)

Sample: FCGED-0141, 0044, 0056, 0034, 0041, 0033, 0144, 0021. Only official pages were used.

| ID | Source read | Result |
|---|---|---|
| 0141 Mako (FCA) | FCA press release + Final Notice | Agree on status, period (16 Dec 2013–16 Nov 2015, FN §2.2), DNK/BEL target (§2.9), customers BVI/CYM/UAE/US 401(k) (§4.39), and the 5 control areas. The typology tax_evasion_or_tax_fraud is stronger than the source: the FCA says "highly suggestive", with no fraud finding. |
| 0044 SEB (FI) | FI release + decision PDF | Agree: 2015–Q1 2019 (p.2); funds from RUS/CYP (p.20, p.24); no ML determination (p.5). |
| 0056 DBS (MAS 2023) | MAS release | Agree on S$2.6m, Jul 2015–Feb 2020, 11 customers, and the areas. fraud_scam is an inference: the DBS section does not mention fraud, and the release refers only to Wirecard "irregularities". |
| 0034 UOBKH, 0033 LGT (MAS 2025) | MAS release + SPF 16 Aug 2023 | Agree on amounts (S$2.85m, S$1m), breaches and conduct ND (the dates are examination dates). The B grade is supported by SPF: "overseas organised crime activities including scams and online gambling". The MAS release itself names no crime. |
| 0041 Guosen (SFC) | SFC Annual Report 2018-19 (the release is a JS shell) | Agree: HK$15.2m and third-party deposits. The day of the action is unconfirmed on an official page (already in open issues). |
| 0144 CBUAE exchange house | CBUAE PDF | Agree: unnamed firm, AML/CFT policy failures, no period. The currency is not stated. |
| 0021 Crown (Fed. Court) | Judgment [2023] FCA 782 | Agree on status, typology none, period 1 Mar 2016–1 Mar 2022 and A$450m. One role error: Macau and London casinos are deposit channels (para 44), and the judgment does not state where the funds came from. |

Overall, all 8 rows agree on conduct status, crime typology, mechanism and grade. There is 1 geography role error (LOW | FCGED-0021 | funds_origin MAC;GBR | move to funds_transit, or ND). Two typologies are inferred beyond the text (LOW | 0141, 0056 | crime typology stronger than the source | add an "alleged/suspected" qualifier, or ND for the crime with the scheme noted).

Targeted checks outside the sample:
- FCGED-0006 BSI: the MAS release indeed does not mention 1MDB, so removing it from the case is correct.
- FCGED-0111: MAS did act (s.101 SFA direction); see §3.

## 5. Overclaims and missing limitations

- HIGH | §7 ("Only these show conduct responding to an event") | This is a causal claim in a section that disclaims causality. Conduct that starts after an event does not show a response to it. | Delete it, or say "only these began after the event".
- HIGH | §7 and abstract ("enforcement … is overwhelmingly retrospective") | The claim rests on the inflated 27/31 (see §2). | Restate on announced-after links with channel-specific matches only.
- HIGH | Abstract, §6.4 ("26 (30%) document a specific geopolitical channel") | The headline is fragile.
  - 9 of the 26 are B grades set by compiler adjudication. First-pass coders coded all nine 0028–0036 as none; the blind coder saw only 2 of them.
  - 7 are cum-ex reclaim fraud labelled "offshore tax secrecy".
  - 1 is the inconsistent Starling row.
  - Excluding the adjudicated B rows and Starling leaves 16/88 (18%).
  - Fix: report this sensitivity range, and say the channel definition bundles domestic-regulatory tax issues (cum-ex, CRS/FATCA).
- HIGH | §2 ("What it adds … a link … to dated sanctions, export-control and FATF events") | This novelty claim is not met. The export-control events (GE-006, GE-010) have 0 links. The FATF links are spurious: GE-007 links only HSBC 2012 through TOC/MMR cross-matching, and GE-009 links only via cross_border_unspecified. | Drop "export-control and FATF", or fix the linking.
- MEDIUM | Abstract and §5 ("independent AI coders"; "codebook can be applied consistently by independent coders") | The coders are the same model and are not independent. The reported kappas exclude variables with weak agreement:
  - control_failure_areas: exact-set agreement 19/40 (47.5%); governance_risk_assessment κ = 0.51; other κ = 0.36.
  - mechanism_evidence: 33/40.
  - Table 6.3 is built on control_failure_areas.
  - Fix: report these values, and drop "independent".
- MEDIUM | §6.3 ("Each centre's enforcement has its own signature … MAS on source-of-wealth checks, which fits its private-wealth market") | This is interpretation built on the least reliable variable. MAS's most frequent area is transaction monitoring (66%), not SoW (51%), and differences in release format are not ruled out. | Soften it, and add a disclosure caveat.
- MEDIUM | §5 and methodology Validation ("Release controls … run on every build and release") | Nothing has run: all sign-offs read not_checked. | Present them as planned.
- MEDIUM | Methodology Validation ("both now closed by explicit rules") | CODEBOOK_v1_coding.md contains neither the remittance rule nor the "apply B across an announcement" rule. | Add both, and version the codebook.
- MEDIUM | §2 ("They have not been tested outside US enforcement") | This is an unsupported claim about the literature. | Qualify it or cite a review.
- MEDIUM | Missing limitation | Every coded value, the v0.6 fact audit and the blind coding are AI-only. The adjudicator is a single compiler. No human has validated any v1 value. Only the reliability part of this is disclosed. | Add it to §8.
- MEDIUM | Missing limitation | Case grouping is incomplete (see §3), so case-level shares overstate independent events. | Add it to §8.
- MEDIUM | Missing limitation | Event matching uses set intersection across roles and channels, and it treats `cross_border_unspecified` as matching "capital" events. | Disclose it or fix it.
- MEDIUM | Missing limitation | The CPI base year is mislabelled, and 2025–26 amounts are nominal. | Add it.
- MEDIUM | Missing limitation | Three in-scope rows breach the individuals exclusion, and three SFC rows (0041, 0093, and 0047 at BaFin) were coded without the primary release. | Add both.
- LOW | §1 ("an open, source-linked census of published AML enforcement in three financial centres") | MAS coverage excludes unnamed compositions (fcged_scope.json), and the FCA frame relies on an FOI covering 2017–Jul 2025. | Say "census of named, published actions".

## 6. The ten questions

1. **Are the classifications logically consistent?** Mostly, but not fully. Three rows contradict across layers (0069, 0073; 0015/0021/0064 have no rule). Three rows breach the inclusion rule. case_id breaks the case rule (§3).
2. **Is the dataset replicable?** The computation is: scripts reproduce the outputs byte for byte. The coding is only partly replicable. The blind draw needs sorted IDs, the codebook lacks the two adjudication rules, and κ is not reported for control areas (47.5% exact agreement).
3. **Is the geography supported?** At row level, mostly. The spot-check found 1 role error in 8 rows, and SEB, Mako and Crown were otherwise confirmed. But counterpart_jurisdictions has a co-enforcer bug (3 rows), and the §6.5 table is wrong for the USA.
4. **Are the statistics reproducible?** Yes. Every paper number traces to stats/ except the 6 corrections, the 30-row sample, 42 (should be 41), 79% (should be 80%), "2025 US$" (actually 2024) and FCA "to 2026".
5. **Are the conclusions supported?** The descriptive findings on instruments, penalties and conduct status are. The geopolitical share is fragile (16–26 of 88; 12/74 by case). The event-timing conclusion is not supported as stated.
6. **Has the recode introduced new biases?** Yes:
   - Adjudication added 9 B-grade channels that no first-pass coder chose.
   - Generic cbu is matched to "capital" events.
   - The channel definition absorbs domestic tax and reporting failures.
   - All coding was done by a single model.
7. **Are the limitations honest?** Partly. The paper is honest on human reliability, selection and the event list. It omits AI-only fact checking, unrun release controls, the CPI base, the case-grouping gaps and the weak control-area reliability.
8. **Is geopolitics central to the method?** Only nominally. 52/88 census actions document no channel, and the specific channels come from 3 schemes (1MDB, the SG 2023 case, cum-ex) plus 3 rows. Cum-ex and CRS/FATCA are labelled geopolitical by definition. The event layer has no valid census links outside SCB 0106.
9. **Is it academically defensible?** As a descriptive data paper on legal outcomes and penalties, yes, after the fixes. The geopolitical and timing claims are not yet defensible.
10. **Is v1.0 suitable for public research use?** Not yet. First fix the HIGH items, the counterpart bug, the case grouping, the inclusion breaches and the CPI label. Then run the human second coder (roadmap step 1) and the release controls (step 3). Until then, release it only as a clearly marked proposal or working dataset.
