# Owner checklist: trial pull request (do this once, before students use the site)

Nothing here was tested on GitHub. The first real run is this trial. Stop at the first step that fails and send the message in the Actions log.

## 0. Before you start
- [ ] Push the ITbotHelp commit that contains B6 (the `batch6.patch` commit). Copy its full 40-character SHA from GitHub.
- [ ] Do not merge anything into the live repo until step 3 is done.

## 1. Pin the tools (live repo, Settings > Secrets and variables > Actions > Variables)
- [ ] Create variable `TOOLS_REF` = the 40-character SHA from step 0. The live job stops with a clear error if it is missing or not 40 hex characters.
- [ ] Optional: `LECTURES_REF` = a lecture-site-engine commit (default is the commit tested here, `240b921…`).

## 2. Apply the live patch (live repo, through a PR)
- [ ] Create a branch in `nadeembrijawy/IT-bot`, then `git apply IT-bot-guide-v2/live-patch/student-submissions.patch` (the patch is for `.github/workflows/student-submissions.yml`).
- [ ] `python -c "import yaml,sys; yaml.safe_load(open('.github/workflows/student-submissions.yml')); print('ok')"` prints `ok`.
- [ ] Open the PR. Do NOT merge yet.

## 3. Trial submission (a throwaway PR, then close it without merging)
- [ ] From the site page, build ONE new-subject proposal with one picture (name it "TEST - delete me", year 1, semester 1, track shared).
- [ ] Send it with the token button. Check: the fork exists, a branch `submission/<yyyymmdd>-<4 hex>` exists, one commit, and a PR is opened.
- [ ] The PR check (`Student submissions to bot.db`) must show `OK: only new files of the allowed shapes` in the guard step.
- [ ] Open a second PR that changes `data/subjects.json` (or any file outside the allowed shapes). The guard must FAIL with a clear list.
- [ ] Close both test PRs without merging.

## 4. Real merge test (only if step 3 passed)
- [ ] Merge a real student PR, or a proposal you approve. In the Actions log of the push run, check:
  - `Tools pinned to <sha>`
  - the apply report lists the subject (created) and the questions added (hidden)
  - `check_bot` says `ERRORS: 0`
  - `bot.db changed logically; updated the root database.` (or a clear "no changes")
- [ ] If the push step prints `Push rejected ... main moved`, the retry should succeed. If it says `main changed bot.db ... Re-run the workflow`, re-run it from the Actions tab. That is expected, not a bug.

## 5. Render (decide, then do in Render)
- [ ] Decide whether commits that change only `data/`, `bot.db` or `.bot-pipeline-state/` should redeploy the bot. If not, add ignore paths in Render for those folders. NOT checked by us; the commit message and the Render docs are the only sources.

## 6. Clean-up (owner decisions, by PR)
- [ ] Stray `master` branch: delete or keep.
- [ ] Misfiled upload `inbox/12/07-git.pdf` + `sources/12/07-git.md` (Operations Research 2): decide and move.
- [ ] Nested `replies/8/replies/8/*` and `replies/8/sources/8/*`: decide and move.

## If something fails
Copy the failing step name and the first 20 lines of its log. Do not edit `bot.db` by hand. Do not set `TOOLS_REF` to `main`.
