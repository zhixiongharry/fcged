# One-time setup (about 20 minutes)

0. **Clearance first.** Confirm with your employer's outside-activity policy before publishing under your name. A DOI is permanent.

1. **Create the repository.** On github.com: New repository → name `fcged` → Public → do not add a README → Create.

2. **Upload the files.** On the new repo page: "uploading an existing file" → drag in everything from this folder, including the hidden `.github` folder and `.zenodo.json` (on a Mac press Cmd+Shift+. to show hidden files) → Commit.
   If drag-and-drop skips `.github`, use GitHub Desktop or run in this folder:
   `git init && git add . && git commit -m "FCGED v0.6" && git branch -M main && git remote add origin https://github.com/YOUR-USERNAME/fcged.git && git push -u origin main`

3. **Turn on the website.** Settings → Pages → Source: **GitHub Actions**. Then Actions tab → "Build and deploy site" → Run workflow. After about a minute the site is live at `https://YOUR-USERNAME.github.io/fcged/`.

4. **Allow the bots to write.** Settings → Actions → General → Workflow permissions → **Read and write** → Save. (Needed for the monthly monitor and the quarterly refresh.)

5. **Seed the monitor.** Actions → "Monthly enforcement monitor" → Run workflow. The first run only records what is already on each page; from next month it opens an issue when something new appears.

6. **Embed in Google Sites.** Edit your Financial Crime & Geopolitics page → Insert → Embed → **By URL** → paste the github.io link → Insert, then drag it to full width. Every future update on GitHub shows up on your Site automatically.

7. **Capture evidence.** Actions → "Capture evidence" → Run workflow (tick "snapshot"). It downloads every official source, finds each row's date, amount and subject word for word, and **signs off automatically** every row where all of them are found (decision `auto_confirmed`, reviewer `fcged-bot`). About 30 minutes.

8. **Review only what the bot could not confirm** (rows with a blank `decision` in `review/signoff.csv`; see below). Until every row is signed off, the release step refuses to run.

9. **Get the DOI.** Sign in at zenodo.org with GitHub → Account → GitHub → switch on `fcged`. Then on GitHub: Actions → "Publish release" → Run workflow. It runs the release gate and, only if everything passes, creates release `v<version>`; Zenodo mints a DOI within minutes. Put the concept DOI in `release.json` (`"doi"`) and in `CITATION.cff`, commit, and the site shows it. Never create a release by hand: that skips the gate.

## Verify and sign off

**Automatic.** After each evidence run, the bot signs off a row by itself when: the row passes every content rule with nothing pending; its date, amount and subject all appear word for word in the downloaded official source (the date in the page text, not just the link); and the amount sits in the same passage as the subject's name, so a joint release cannot lend it another firm's figure. The bot re-tests its own sign-offs on every run and withdraws any the evidence no longer supports. These rows are labelled `auto_verified` on the site and counted separately in the release notes.

**By hand, only for the rest** (about 2 minutes a row). Open `review/signoff.csv` in Excel (or the GitHub editor) and filter `decision` to blanks. Each line shows the row's values, the source link, what the machine found (`machine_check`) and the quotes it took from the source. A human decision always overrides the bot, so you can also spot-check and overrule any `auto_confirmed` row.

1. Open `primary_source_url`. Check date, enforcer, subject, amount, currency and amount type against the page.
2. Fill in `decision` (`confirmed`, or `needs_fix`), `reviewer` (your initials) and `reviewed_on` (YYYY-MM-DD).
3. If `machine_check` shows anything other than `matched` or `not_applicable`, write in `reviewer_note` where you found it (for example "PDF p.3, para 4.2"). For `needs_fix`, write what is wrong and the correct value, then fix `data/fcged_actions.csv`.
4. Save as CSV (UTF-8) and commit.

A sign-off stays valid only while the signed values are unchanged. If anyone edits that row's date, enforcer, subject, amount, currency, amount type or source link, its sign-off is cleared automatically and must be redone.

Rows with `Pending verification` in any field also block a release: resolve them from the official source first.

## Auto-capture (every evening, nothing to do)

The **Auto-capture new actions** workflow reads the MAS, HKMA and FCA enforcement pages and adds each new AML/CFT action against a firm dated after the census cut-off (21 Nov 2026). A row is added only when the date, firm, amount, breach period and failures are all read from the official release, the evidence matcher finds the same values on the page, and the row passes every content rule. Joint releases are split by firm, all or nothing. Added rows show an *auto-captured* tag and are left out of every statistic until coded in the quarterly session. Releases it cannot read with certainty (several firms with one penalty, a PDF, an individual) are listed in an issue "Auto-capture YYYY-MM-DD" to add by hand. To see what it would add without changing anything: Actions → Auto-capture new actions → Run workflow (preview is ticked by default).

## Each quarter (30 to 60 minutes)

On 6 January, April, July and October, the **Quarterly summary** workflow opens one issue, "FCGED quarterly summary YYYY-Qn": a bottom line, a status table and a short to-do list with a time estimate. Read it; if it says "Nothing to do this quarter", close it. Add new actions in one batch and push once. Exception: add a major action (large fine, sanctions case) as soon as the monthly monitor flags it. Otherwise it points to exactly what needs you:

- **New actions found by the monitor** (issue "Monthly check YYYY-MM"): for each real AML/sanctions action from a census enforcer, add a row to `data/fcged_actions.csv` from the official release (or paste the link into Claude to draft it), then close that issue. Evidence capture then checks the new row by itself.
- **Rows waiting for your sign-off**: open `review/signoff.csv`, filter `decision` to blanks and sign them off (see above).
- **New rows not yet coded for v1.0**: paste the source links into Claude to draft the coding.

To see the summary at any time: Actions → Quarterly summary → Run workflow. The monitor still runs monthly and writes a heartbeat file (`state/last_monitor_run.txt`), so GitHub never pauses the scheduled jobs for inactivity.

Corrections to facts (date, amount, subject, source link, typology, notes) are made directly in `data/fcged_actions.csv`. The frozen v0.6 baseline in `data/archive/` is never edited; `build_v1.py` logs every difference from it in the change log.

## Each quarter (release)

While `release.json` has `"status": "preliminary"`, the release gate warns that a DOI would be minted for a preliminary version: delete that line once the author check of the 40-action sample is done. Then bump `version` and `release_date` in `release.json`, add a changelog line in `site/template.html`, sign off any new or changed rows, then Actions → "Publish release" → Run workflow. If the run fails, its summary lists every blocking item. Zenodo creates the new version DOI from the release.

## News trends (News trends tab, and a summary under Start here > Coverage at a glance)

Context only: none of it enters the actions table. Each part is optional:

- **Global news (GDELT, 2017 on).** Free, no key. First time: Actions → "Monthly news trend" → Run workflow, tick **full**. Then it runs by itself on the 2nd of each month.
- **UK news (The Guardian, 2000 on).** One free key from open-platform.theguardian.com/access (developer key). Save it in Settings → Secrets and variables → Actions → New repository secret, named `GUARDIAN_API_KEY`. Then run "Monthly news trend" once with **full** ticked (about 10 minutes). Run it with **full** again whenever you change the key. (The New York Times closed its developer APIs to new sign-ups in December 2026, so it is not used.)
- **AML/CFT headlines (News trends tab).** Free, no key. The **Daily news headlines** job runs every evening and adds the new English-language stories of the last three days (title, link, outlet, country, date; no article text). Singapore and Hong Kong have searches of their own. The site shows the latest six months; `data/news_headlines.csv` keeps 24.

- **Reported suspicious activity (News trends tab).** Official yearly totals of suspicious transaction reports from Singapore (STRO), Hong Kong (JFIU) and the UK (UKFIU), in `data/fiu_reports.csv`, one row per year with its source link. Once a year, when each unit publishes its new figure, add a row (year, unit, reports, period, status `official`, source title, link), commit and push. Rows marked `to_confirm` came from a report citing the official document: check them against the original and change the status to `official`.

The search terms are fixed and published with the data; changing one changes the whole line, so run with **full** afterwards and note it in the changelog.

## Google Dataset Search (one time, about 10 minutes)

Every build adds schema.org Dataset markup, a description and a sitemap to the explorer page, so Google can list FCGED in Dataset Search (datasetsearch.research.google.com). Counts, dates, version and DOI update by themselves.

1. **Check the markup.** Open search.google.com/test/rich-results, paste `https://zhixiongharry.github.io/fcged/` and run it. It should find one "Dataset" item with no critical errors (warnings about `contactType` can be ignored).
2. **Tell Google the site exists.** Open search.google.com/search-console → Add property → **URL prefix** → `https://zhixiongharry.github.io/fcged/`. Choose the **HTML tag** method and copy only the code inside `content="..."`. Add it to `release.json` as `"google_site_verification": "PASTE-CODE"`, commit and push, wait for the site to rebuild, then click Verify.
3. **Submit the sitemap.** In Search Console → Sitemaps, enter `sitemap.xml` and submit. Then URL Inspection → paste the site address → Request indexing.
4. **Optional, recommended:** create a free ORCID iD at orcid.org and add it to `release.json` as `"orcid": "0000-0000-0000-0000"`. Google and academics use it to link the dataset to you.

Listing can take days to weeks. When the DOI exists, put it in `release.json` as before: the markup then adds it automatically.

## If something breaks

Actions tab → the red run → open the failed step: the build names the row and the problem. The build refuses placeholders ("see source", "to confirm"), links outside `data/official_domains.txt`, non-official source tiers, partial dates without a "Date precision" note and other content errors; fix the row and commit again. A monitor line under "could not be reached" means that site blocked the robot that day; check that page by hand.
