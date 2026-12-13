# STATE (update at the end of every batch)

Last updated: 2026-12-13 by batch B6 (final planned batch). Baseline: ITbotHelp main 9696b96; live nadeembrijawy/IT-bot main 5abe969.
Apply order: `git am batch6.patch` on 9696b96. It contains B0 + B1 + B2 + B3 + B4 + B5 + B6 (cumulative).

## Done
- B0: audit and plan (`handoff/PLAN.md`).
- B1: sync from live bot.db (`tools/sync_from_live.py`), per-submission branch name on the page, set_repo fix,
  `.github/workflows/sync-live.yml` (not run on GitHub yet). Details in the B1 commit message.
- B2 (new in this batch):
  - PR path guard `tools/check_pr_paths.py` is now the single guard. It ADDS-only allows `intake/`, `replies/`,
    `sources/`, `inbox/`, `proposals/<yyyy-mm-dd>-<8 hex>.json` and `media/<12 hex>.<ext>`; `sources/manifest.json`
    may be modified. Its function `allowed(status, rel)` is what tests call.
  - `tools/apply_pending.py`: new `apply_proposal` for `proposals/*.json` (`kind: "new-subject"`).
    * validates everything first (year 1-5, semester 1-2, track in {ai, networks, shared, software}, name 1-80
      chars one line, 1+ questions, 2-6 unique options, optional `answer` index, optional `image` id that exists
      in the same file, picture file present and sha256 match). Any error = nothing applied.
    * subject id = max id + 1, assigned here. Same (year, semester, normalised name) as an existing subject =
      that subject (noted in NEEDS DECISION).
    * questions added unsolved and hidden: key `f:<fingerprint[:12]>`, excluded=1. A student `answer` is stored as
      correct_index with needs_review=1 and excluded=1 (hidden until the owner releases it).
    * mapping in `data/subjects-applied.json` (proposal path -> subject_id). Replay = no change. A revised
      proposal adds only questions that are new (no update action for proposals yet).
    * `data/subjects.json` is rewritten only when a subject was created.
  - `tools/test_proposals.py` (registered in run_all.py): guard cases in a real git repo; writer cases on temp copies.
  - `tools/test_inbox.py`: its guard assertion now calls `allowed()` (the old constant was removed).
  - `tools/test_apply.py`: the guard fixture picture is now a content-hash name (`aaaaaaaaaaaa.jpg`).
  - `.github/workflows/pr-check.yml` (root): `IT-bot-guide-v2/proposals/**` added to the triggers.
  - `data/` and `bot.db` NOT changed by this batch (verified by `git diff` against B1).

- B3 (pictures end to end, this batch):
  - `lecturelib.picture_problems(path, mid, sha256)`: one rule set for intake, proposals and check-media. Checks: file
    present, 1 to 2,000,000 bytes, extension jpg/jpeg/png/webp, real file signature (JPEG/PNG/WEBP bytes), sha256.
    For PROPOSALS the id must be the first 12 hex of the sha256 and the file name must be that id plus the extension.
    Intake and check-media do not enforce the name rule (old test fixtures use other names; ingest names by content).
  - Proposal `image` on a question = an explicit binding: the picture's `used_by` gets that question key. A question
    that already has a picture (column or existing binding) is NOT changed: the new picture is listed under NEEDS DECISION.
  - `check_bot`: a missing picture on a HIDDEN question is an ERROR (`image-file-missing-hidden`), so a new subject's
    picture is caught before release. Visible-row checks unchanged.
  - `bot_db_tool check-media` uses the same picture rules (prints MISSING / HASH MISMATCH / PROBLEM).
  - `tools/test_proposals.py` now 49 checks (B3 section: bind, build, missing file, wrong type, too big, wrong name,
    existing picture not replaced, existing pictures unchanged compare).

- B4 (site form, this batch):
  - `site/index.html`: new always-visible card "✍️ اقترح أسئلة يدوياً" (ONE card with a mode switch instead of two cards): mode "existing"
    (questions for the subject picked above) or "new" (name 1-80, year, semester, track ai/networks/software/shared). Rows: question, 2-6 options,
    optional answer, optional picture. Limits 50 questions / 10 pictures. Arabic errors. Duplicate question (fingerprint) is skipped and reported;
    same year+name subject gets a warning. `pictureResizer()` = canvas, max 1280 px JPEG, quality steps down until <= 2,000,000 bytes.
    Picture id = first 12 hex of sha256 of the resized bytes, file `media/<id>.jpg`. Output ZIP (`pr-form-<sha8>.zip`): `proposals/<date>-<sha8>.json`
    or `intake/<sid>/<date>-<sha8>.json`, plus `media/`. `makeZip` now accepts `bytes`. The send card (fork / upload / PR links) opens after a build.
  - `tools/apply_pending.py` `apply_intake`: a "new" poll may now carry `answer` (held: needs_review=1, hidden) and `image` (a media id of the same
    file; bound only if the question has no picture, else NEEDS DECISION). Old intake files behave as before.
  - `tools/test_forms.py` + `tools/smoke_forms.js` (registered in run_all): form -> ZIPs -> guard -> apply on a temp repo -> replay.
  - `data/` and `bot.db` NOT changed.

- B5 (send from the page, this batch):
  - `site/index.html` send card: token field `#ghToken` (type=password, never stored: not in localStorage/sessionStorage, cleared after success, sent only
    to api.github.com as a Bearer header) + button `#btnSend`. `ghSend()` steps: GET /user -> GET upstream ref heads/main -> ensure fork (GET; if 404:
    POST forks and poll up to 12 x 2.5 s; if it exists: merge-upstream, errors ignored) -> NEW branch `submission/<yyyymmdd>-<4 hex>` created from the
    UPSTREAM sha (retry once with a new name on 422) -> blobs (utf-8 text, base64 pictures) -> ONE tree (base = upstream commit tree) -> ONE commit
    (parent = upstream sha) -> PATCH branch ref -> POST pull request to upstream main with a generated body. `currentFiles()` sends what the manual path
    would: the form output (`formOut`), or the Claude reply pack (replies/<id>/..jsonl + .summary.md, plus intake/sources for the quick card).
  - Arabic errors for: no files, bad token (401), rate limit (403 with x-ratelimit-remaining 0, or 429), missing permission (403), repo/fork not found (404),
    rejected (422), network failure. Each error mentions that the manual path above still works. The old buttons are unchanged.
  - `tools/smoke_send.js` + `tools/test_send.py` (in run_all): MOCKED GitHub API. 15 checks: happy path with existing fork, call order, branch name,
    blobs/encodings, single commit with every ZIP path, PR head/base/body, token only to api.github.com, second submission = new branch, fork created +
    polled, bad token stops after 1 call, rate limit, no token in storage.
  - `data/` and `bot.db` NOT changed.

- B6 (live workflow patch, docs, final report, this batch):
  - `live-patch/student-submissions.yml` (full patched file) and `live-patch/student-submissions.patch` (diff vs live 5abe969). NOT applied to the live repo.
    Changes: `TOOLS_REF` pin required (fail closed), trusted checkout before guard, shared guard `tools/check_pr_paths.py`, no hardcoded y3:p116 repair,
    `proposals/**` triggers, lecture text pinned (default 240b921...), push with 3 rebase retries that refuses if main changed bot.db/.bot-pipeline-state.
  - `tools/check_pr_paths.py` tightened to the live shapes (intake/<n>/x.json, replies/<n>/x.jsonl|.summary.md, sources/<n>/x.md, sources/<n>/figs/x.(jpg|jpeg|png),
    inbox/<n>/x.pdf, proposals/<date>-<sha8>.json, media/<12hex>.<ext>; M only sources/manifest.json). Edits to existing intake/reply files are now refused (decision D-B6-3).
  - `tools/test_live_workflow.py` (new, in run_all): 26 checks (workflow rules + guard accept/reject on a temp git repo). `tools/test_inbox.py`: one path updated.
  - Docs: FINAL-REPORT.md rewritten in English (old one renamed FINAL-REPORT-2026-10-21.md); README, 01-RUNBOOK, AGENTS, OWNER-DECISIONS got B6 sections;
    `handoff/OWNER-TRIAL-PR.md` (new owner checklist); NEXT-PROMPT.md says no planned batch remains.
  - `data/` and `bot.db` NOT changed by B6.

## B7 (import a Telegram export into the new-subject form) — apply: `git am batch7.patch` on 9696b96
- site/index.html: import block (file picker, poll checklist, duplicates and invalid polls marked, "add selected").
  Import fills the form rows (question + options only). Sender, date and message id are NOT kept. Pictures are never bound
  from the export; the student picks a picture per row as before. Max 50 rows; export file max 20 MB. New-subject mode only.
  fAddRow(question, options) takes optional prefill values.
- Duplicate rule (page and ingest_polls.py): the first occurrence is kept, later copies are dropped.
- tools/smoke_import.js + tools/test_import.py (registered in run_all): 1 import check set, privacy leaks, picture binding, parity.
- Windows fixes applied in the repo: test_media.py (with-block around Image.open), test_quick.py (ignore_cleanup_errors, zip closed).
- Verified here (Linux, same tools as the Windows PC): run_all = ALL TESTS PASSED, 18 suites, 0 skipped. test_import OK (14 checks in the test).
- NOT verified: a real Telegram export (desktop or phone, any language other than the fixture); the import on Windows browsers; Arabic layout of the import list.
- Known limit: export formats from Telegram mobile may differ from the Desktop format used by tgParse. Test with one real export first.

## Verified (run here, 2026-12-13)
- B6: `run_all.py --lectures /home/claude/lectures-repo --node-modules /home/claude/nm` = ALL TESTS PASSED, 17 suites, 0 skipped (test_live_workflow: 26 checks).
- B6 dry run of the PATCHED workflow's own run: steps (extracted from the YAML, run in order on a copy of live 5abe969 with a PR branch holding one new-subject proposal + picture):
  empty TOOLS_REF stops at once; with a 40-hex pin: guard OK; apply: subject 41 created, 1 question hidden, student answer held, picture attached;
  build 1253 questions, integrity ok, check_bot ERRORS 0; compare with live: 1 added, 0 removed, 0 changed fields on existing keys.
- B6: live bot.db + live media (copied): `check_bot --strict` ERRORS: 0, WARNINGS: 925. All 95 pictured rows have a file, incl. the 5 hidden rows y3:p62..p66 (owner question closed).
- B6: live y3:p116 already has the fixed 3 options (correct index 1); the hardcoded repair removal changes nothing.
- B6: `git apply --check` of the live patch succeeds on a clean clone of live 5abe969.
- B5: `run_all.py` = ALL TESTS PASSED, 16 suites, 0 skipped (test_send: 15 checks).
- B4: `python tools/run_all.py --lectures ../../lectures-repo --node-modules /home/claude/nm` = ALL TESTS PASSED, 15 suites, 0 skipped
  (test_forms: 18 checks incl. 11 in the jsdom smoke).
- `python tools/run_all.py --lectures /home/claude/lectures-repo --node-modules /home/claude/nm` = ALL TESTS PASSED,
  14 suites, 0 skipped (incl. new test_proposals, 33 checks in it).
- `bot_db_tool verify bot.db data --no-media`: VERIFY OK (40 subjects, 1252 questions, integrity_check ok).
- `check_bot bot.db --strict` here: 90 image-file-missing ERRORs, the SAME as on the B1 baseline, because this
  copy of the repo has an EMPTY `media/` (0 files). Expected. The check must be run with the live media folder.
- A proposed subject, after `apply --apply`, builds into bot.db with its questions (test_proposals).

## Not verified
- B4: the real canvas resize in a browser (jsdom has no canvas; the test swaps in a resizer that returns the fixture bytes). Phone photos with
  EXIF rotation, HEIC files and very large photos are untested. Try one real phone photo.
- B4: Arabic layout of the new card on a phone (no visual check was made); RTL/spacing of the option inputs.
- B5: REAL GitHub. Never contacted. Unproven assumptions to try in the owner's trial PR: (1) a classic `public_repo` token may create the fork and the
  branch; (2) a commit in the FORK may use the UPSTREAM sha as parent (true for forks in the same network, not tried); (3) `merge-upstream` on an old fork;
  (4) the PR check workflow runs on a PR from a fork and passes for a ZIP-shaped submission; (5) CORS: api.github.com allows browser calls with
  an Authorization header (documented as allowed, not tried from this page); (6) a PR already open from the same branch is not possible (new branch each time).
- B5: very large submissions (50 pictures-worth) make one API call per file; slow phone connections untested.
- GitHub Actions (pr-check with the new trigger, sync-live, pages, data-writer), GitHub's UI, Render.
- `check_bot --strict` with the real live media folder (0 ERROR still to be confirmed by the owner).
- Live repo: the live workflow still has its own copy of the old guard (B6 replaces it).
- `check_bot --strict` on the REAL live media folder: not run here. In this copy the empty `media/` now gives 95 ERRORs
  (90 visible as before + 5 HIDDEN rows: y3:p62..p66 and f:8f44cb4965e7, all pictures missing here).
  Owner must confirm that the live media folder has those 5 files; if not, the hidden rows need fixing before release.

## Interfaces (for B4 site and B5 sending)
Proposal file `proposals/<yyyy-mm-dd>-<sha8>.json`:
  {"kind": "new-subject",
   "subject": {"year": 2, "semester": 1, "name": "<Arabic name, 1-80 chars>", "track": "networks"},
   "polls": [{"question": "...", "options": ["...", "..."], "answer": 1 (optional, index),
              "image": "<media id>" (optional)}],
   "media": {"<sha12>": {"file": "media/<sha12>.jpg", "sha256": "<64 hex>", "original_names": [], "caption": ""}}}
Allowed tracks: ai, networks, shared, software. Years 1-5. Semester 1 or 2.

## Findings for the owner (no action taken)
- Live shows 900 of 1155 visible questions with `needs_review=1` (was 257 on Oct 21). Decide if acceptable.
- `y4:m224` and `y4:net12` still have options over 100 characters in LIVE (4 `option-clipped` warnings).
- Still open from B0: stray `master` branch upstream; `inbox/12/07-git.pdf` + `sources/12/07-git.*` under
  Operations Research 2; nested `replies/8/replies/8/*` and `replies/8/sources/8/*`.
- Picture consent: proposal pictures are bound only when the student sets `image` explicitly; nothing binds from a poll
  export (unchanged from the old rule).
- A new subject needs a lecture folder in `config/subjects.json` before it gets lecture-based answers; until then
  its answers are NOT-FOUND/INFERRED. Owner decides the folder.
- Student answers on new questions (proposal `answer`) stay hidden. There is no tool yet that releases them. Decide
  whether the owner releases them by hand or through a reply file.

## Decisions (defaults S1-S5 in PLAN.md; none overridden yet)

## Next
- No batch is planned after B6. Follow-ups only if the owner asks (see handoff/NEXT-PROMPT.md).
- Owner steps (not done by us): apply live-patch to nadeembrijawy/IT-bot by PR; set repo variable TOOLS_REF to the B6 commit SHA; run handoff/OWNER-TRIAL-PR.md.
- Still unverified: GitHub Actions, real GitHub API from the page (B5), real canvas/phone photos (B4), Render redeploy behaviour.
