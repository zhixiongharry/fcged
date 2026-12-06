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

## Each month (10 minutes)

Open the issue the monitor created. For each link that is a real AML/sanctions action from a census enforcer: open the official release, add the row, tick the box. Close the issue. The Capture evidence workflow then runs by itself on the new rows; sign them off before the next release.

## Each quarter (release)

Bump `version` and `release_date` in `release.json`, add a changelog line in `site/template.html`, sign off any new or changed rows, then Actions → "Publish release" → Run workflow. If the run fails, its summary lists every blocking item. Zenodo creates the new version DOI from the release.

## If something breaks

Actions tab → the red run → open the failed step: the build names the row and the problem. The build refuses placeholders ("see source", "to confirm"), links outside `data/official_domains.txt`, non-official source tiers, partial dates without a "Date precision" note and other content errors; fix the row and commit again. A monitor line under "could not be reached" means that site blocked the robot that day; check that page by hand.
