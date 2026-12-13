# PLAN — "propose from the site": new subject, new questions, pictures, PR from the page

Baseline verified 2026-12-13: ITbotHelp `main` = 9696b96. Live bot repo `nadeembrijawy/IT-bot` `main` = 5abe969 (read-only clone; heads: `main`, stray `master`).
Rules for every batch: `AGENTS.md` (no push, no Render, no token, never hand-edit bot.db, plan then tests, paste real output).

## Goal
A student with no repo access uses the site to (1) propose a NEW SUBJECT with its questions and pictures, (2) add NEW QUESTIONS and pictures to an EXISTING subject, (3) send it as a pull request to the live repo for owner approval. After the merge the single writer applies it. Also fix what is broken in the upload/branch flow.

## Findings (V = verified by running/looking, C = read from code)
1. V: The page sends students to `github.com/<user>/IT-bot/upload/student-submission/next-upload-2026-11-03`. That branch does NOT exist upstream (heads: main, master), so a fresh fork has no such branch and the upload link fails. The branch name is also dated and shared, so a second submission reuses stale history.
2. V: `tools/set_repo.py` cannot edit the page any more (regex looks for `var REPO..., BRANCH...`; the page has `REPO, DATA_BRANCH, UPLOAD_BRANCH`). Tests `smoke_oneshot.js`/`smoke_quick.js` hardcode the dated branch.
3. C: No path creates a subject. `ingest_polls`, `ingest_inbox`, `register_sources`, the PR path guard and the live workflow guard all require an existing numeric subject id.
4. V: ITbotHelp `data/` is stale vs live `bot.db` (guide: 1136 visible; live: 1155 visible, 1252 total). The site is built from ITbotHelp `data/`, so it cannot list anything students merged into live. Never build a database from ITbotHelp `data/` for deployment; always start from `export` of the live bot.db.
5. C: Live workflow `student-submissions.yml` checks out `NayaJansiz/ITbotHelp@main` unpinned: a merge here changes live behaviour at once.
6. C: Live workflow has the same path guard re-implemented inline (second copy of `tools/check_pr_paths.py`); they already differ.
7. C: Live workflow hardcodes a repair of `y3:p116` that aborts the run ("refusing automatic repair") if the row ever differs.
8. C: Final step `git push origin HEAD:main` has no rebase/retry; a human push during a run fails it.
9. C: A picture next to a poll is only "proposed"; it is bound only via a reply `img` field. `.bot-pipeline-state/media.json` is `{}`, so no picture has ever gone through this path. There is no way to attach a picture to a question typed by hand.
10. V: Misfiled uploads in live: `inbox/12/07-git.pdf` + `sources/12/07-git.md` (Git lecture under Operations Research 2); nested `replies/8/replies/8/*` and `replies/8/sources/8/*` (Algorithms lecture text never registered as `sources/8/`). Owner decides; nothing is moved without approval.
11. C: Root `.github/workflows/` is the active copy; `IT-bot-guide-v2/.github/workflows/` is an older divergent copy (+ `check-bot.yml`). Easy to edit the wrong one.
12. Not testable here: GitHub Actions, GitHub API calls, Render. Every GitHub-facing step needs one real trial PR by the owner.

## Defaults chosen (owner may override; batches assume these)
- S1 Sending from the page: the student pastes a GitHub classic token (`public_repo`), kept in memory only, never stored. The page syncs/creates the fork, makes a NEW branch `submission/<yyyymmdd>-<sha8>` from current upstream main, commits all files in one commit, opens the PR. The ZIP stays as fallback. (Alternative later: a small proxy holding a bot token.)
- S2 New subject id is assigned by the single writer at merge (max id + 1), never by the student. Same (year, semester, normalised name) as an existing subject = treated as that subject.
- S3 New questions arrive hidden and unsolved (existing `new` behaviour). A student-typed answer is stored as STUDENT, `needs_review=1`, visible only after owner approval as today.
- S4 Pictures: the student attaches a picture to a question on purpose, so that binding is explicit (not "proposed"). Page resizes to max 1280 px JPEG; files go to `media/<sha12>.jpg` (add-only).
- S5 Pin the tools checkout in the live workflow to a commit SHA, bumped by an owner PR. Note: any commit on the live repo redeploys the bot unless Render ignores those paths.

## Batches (one per Claude session; each ends with patch + STATE.md + next prompt)

### B1 — Truth sync and small fixes (python + page constants)
Do: export live bot.db into `data/` (new tool flag or script `tools/sync_from_live.py`, read-only on the live clone); keep the 3 pending option fixes (y3:p116, y4:m224, y4:net12) only if still different in live; replace the dated `UPLOAD_BRANCH` with a value computed at submit time (`submission/<date>-<sha8>`); fix `set_repo.py` + the two smoke tests; make root workflows the documented active copy (README note in the nested copy).
Done when: `bot_db_tool verify <live bot.db> data` = VERIFY OK; `run_all.py` green (skips listed); `set_repo.py` round-trips on the page.

### B2 — Proposal format, shared guard, writer (python only)
Do: define `proposals/<date>-<sha8>.json` (`kind: new-subject`, subject {year, semester, name, track}, polls, media, optional lecture text) and extend `intake` polls with an explicit `image` media id and optional student answer. Extend `check_pr_paths.py` (allowed: `proposals/*.json`, `media/<file>`), and make it the ONLY guard (live workflow will call it). Extend `apply_pending.py`: dedupe subject, assign id, write `data/subjects.json` + questions, record mapping in `subjects-applied.json` (state), idempotent on replay.
Done when: new tests (in `selftest.py`/`test_apply.py` style) cover: new subject, duplicate subject, two proposals in one run (distinct ids), replay twice = no change, bad track/year rejected, guard allows/blocks the right paths.

### B3 — Pictures end to end
Do: media entries in proposals bound to questions on purpose; sha256/size/type checks (jpg/png/webp, max size); `bot_db_tool build` expands to `image`; `check_bot --strict` fails on a missing file; stitched-image behaviour unchanged for old rows.
Done when: test builds a DB where the new subject's pictured question has a real file, `check_bot --strict` 0 ERROR, removing the file gives ERROR; existing 95 pictures unchanged in `--compare`.

### B4 — Site forms (page + jsdom tests)
Do: two new cards on `site/index.html`: "new subject" (name, year, semester, track) and "add questions" (paste/type question, options, optional answer, optional picture, many rows). Client-side picture resize. Output = proposal/intake files + ZIP fallback. Arabic UI text, same style as the page. Subject list must come from refreshed data (B1).
Done when: `test_site.py`, `smoke_*.js` updated and green; manual-entry round trip (page output -> `apply_pending` dry run) passes in a test.

### B5 — Send to GitHub from the page
Do: token field (memory only), steps: read upstream main sha, ensure fork (create/wait, `merge-upstream`), create branch, upload files in one commit (Git Data API, blobs for pictures), open PR with a generated body (summary of changes), show the PR link. Clear errors in Arabic (bad token, rate limit, fork not ready). Keep the old buttons as fallback.
Done when: mocked-API tests cover happy path, token error, existing fork, second submission (new branch each time). State plainly that real GitHub is untested until the owner's trial PR.

### B6 — Live workflow patch + docs + final report
Do: a patch FOR the live repo (`student-submissions.yml`): call the shared guard, remove the hardcoded y3:p116 step, pin the tools SHA, push with `git pull --rebase` retry (max 3), handle new-subject proposals, upload picture checks. Update `README.md`, `01-RUNBOOK.md`, `AGENTS.md`, `OWNER-DECISIONS.md`; owner trial-PR checklist; list of items needing owner (stray `master`, misfiled `07-git`, nested `replies/8/*`, Render ignore paths).
Done when: workflow YAML parses; a local dry run of the workflow's Python steps on a copy of the live repo passes; `FINAL-REPORT` rewritten with what was and was not verified.

## Handoff protocol (so any Claude account can continue)
Files do not survive between chats, so each batch ends with these three things for the owner to carry:
1. `batchN.patch` = `git format-patch` of ALL commits since ITbotHelp 9696b96 (cumulative, not just this batch).
2. `handoff/STATE.md` updated (done / verified / not verified / next / decisions made).
3. The prompt in `handoff/NEXT-PROMPT.md` filled with the next batch number.
Next account: clone ITbotHelp, `git am` the cumulative patch, read `handoff/STATE.md` and `handoff/PLAN.md`, do ONLY the next batch.
If a session stops early (usage limit), the last message must still list: files touched, commands run with results, what is half done.
