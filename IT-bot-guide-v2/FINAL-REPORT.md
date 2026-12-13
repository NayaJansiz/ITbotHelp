# FINAL-REPORT — student proposals from the site (after batch B6)

Previous report (2026-10-21, Arabic): `FINAL-REPORT-2026-10-21.md`.
Baseline: ITbotHelp `main` 9696b96. Live bot repo `nadeembrijawy/IT-bot` `main` 5abe969 (read-only in this work).
Nothing was pushed, no Render change, no change to the live repo, no token used.

## 1. What works now (in ITbotHelp, tested here)
- A student can propose a NEW SUBJECT with questions and pictures from the site page (B4), or add questions to an existing subject.
- The page can send that as one pull request from the student's own GitHub account (B5). ZIP and manual upload still work.
- The owner's single writer assigns the subject id, hides new questions, keeps student answers hidden until approved, and binds pictures only when the student chose the picture for a question (B2, B3).
- B6: one shared path guard (`tools/check_pr_paths.py`), used by both the website tests and the live workflow patch.
  Its allowed shapes now match the live guard (no more loose `inbox/` or `sources/` rules).
- B6: `live-patch/student-submissions.yml` (+ `.patch`) is the patched live workflow. It is NOT applied to the live repo.
  Changes: tools pinned to `vars.TOOLS_REF` (job stops if unset), shared guard, no hardcoded `y3:p116` repair,
  `proposals/**` triggers, lecture text pinned, push with 3 rebase retries that refuses if `bot.db` changed on main.

## 2. Verified here (real output)
- `python tools/run_all.py --lectures /home/claude/lectures-repo --node-modules /home/claude/nm` = ALL TESTS PASSED, 17 suites (incl. new `test_live_workflow`: 26 checks).
  (Baseline before B6 changes: 16 suites, ALL TESTS PASSED.)
- Dry run of the PATCHED workflow's own `run:` steps (extracted from the YAML, executed in order on a copy of the live repo,
  with a PR branch that adds one new-subject proposal and its picture):
  - empty `TOOLS_REF` -> job stops at once (exit 1); real 40-char SHA -> continues;
  - guard: `OK: only new files of the allowed shapes`;
  - apply: subject 41 created, 1 question added (hidden), student answer held, picture attached;
  - build: 1253 questions, integrity_check ok, check_bot ERRORS: 0, WARNINGS: 925 (same kinds as before);
  - compare with live: 1 key added, 0 removed, **0 changed fields on existing keys** (so the removed y3:p116 repair changes nothing).
- Live data check (on a copy of live bot.db + live media): `check_bot --strict` = ERRORS: 0.
  All 95 pictured rows have their file; the 5 hidden rows y3:p62..p66 have their picture file present.
  This answers the earlier open question.
- Live `y3:p116` already has the fixed 3 options with correct answer B, so removing the hardcoded repair is safe.
- The patch applies cleanly to the live file at 5abe969 (`git apply --check` on a clean clone).

## 3. NOT verified (say so when reporting)
- GitHub itself: Actions runs, the PR check on a fork PR, `gh api` commit-to-PR lookup, the push retry under a real race.
- Real GitHub API from the site (B5): fork creation, branch, commit, PR. Still mocked tests only.
- Real browser canvas resize, HEIC/EXIF phone photos, Arabic layout on a phone (B4).
- Render: whether pushes that touch only `data/`, `bot.db` or `.bot-pipeline-state` redeploy the bot. Not changed here.
- Pin of `TOOLS_REF`: the owner must set it to the SHA of the batch-6 commit after it is pushed (see OWNER-TRIAL-PR.md).
- Lecture-text pin default `240b921…` is the commit used in these tests; check it is still wanted.

## 4. Owner decisions and items (nothing here was done for you)
1. Apply `IT-bot-guide-v2/live-patch/student-submissions.patch` to `nadeembrijawy/IT-bot` through a PR, review, merge.
2. In the live repo, set Actions variable `TOOLS_REF` = the 40-char SHA of the ITbotHelp commit that holds B6.
3. Decide Render ignore paths (see OWNER-TRIAL-PR.md step 5).
4. Revisions to existing intake/reply files are NO LONGER accepted by the live workflow (the shared guard is add-only).
   The old live guard allowed them. Say if you want them back; that needs a guard change and a test.
5. Stray `master` branch on the live repo: delete or keep.
6. Misfiled uploads (owner decides and moves by PR): `inbox/12/07-git.pdf` + `sources/12/07-git.md` under Operations Research 2;
   nested `replies/8/replies/8/*` and `replies/8/sources/8/*`.
7. 900 visible questions still have `needs_review=1` in live (was 257 on Oct 21). Decide whether acceptable.
8. `y4:m224` and `y4:net12` still have options over 100 characters (4 warnings).
9. Student answers on new questions stay hidden. No tool releases them yet; decide whether you release by hand or via a reply file.
10. A new subject needs a lecture folder in `config/subjects.json` before it gets lecture-based answers.

## 5. Files changed in B6
- `tools/check_pr_paths.py` (tightened to the live shapes), `tools/test_inbox.py` (one path), `tools/test_live_workflow.py` (new), `tools/run_all.py` (registers it).
- `live-patch/student-submissions.yml`, `live-patch/student-submissions.patch` (new).
- Docs: `README.md`, `01-RUNBOOK.md`, `AGENTS.md`, `OWNER-DECISIONS.md`, `FINAL-REPORT.md` (this file), `FINAL-REPORT-2026-10-21.md` (old one, renamed), `handoff/OWNER-TRIAL-PR.md` (new), `handoff/STATE.md`, `handoff/NEXT-PROMPT.md`.
- `data/` and `bot.db`: NOT changed by B6.
