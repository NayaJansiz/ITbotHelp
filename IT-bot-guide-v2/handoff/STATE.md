# STATE (update at the end of every batch)

Last updated: 2026-12-13 by batch B2. Baseline: ITbotHelp main 9696b96; live nadeembrijawy/IT-bot main 5abe969.
Apply order: `git am batch2.patch` on 9696b96. It contains B0 + B1 + B2 (cumulative).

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

## Verified (run here, 2026-12-13)
- `python tools/run_all.py --lectures /home/claude/lectures-repo --node-modules /home/claude/nm` = ALL TESTS PASSED,
  14 suites, 0 skipped (incl. new test_proposals, 33 checks in it).
- `bot_db_tool verify bot.db data --no-media`: VERIFY OK (40 subjects, 1252 questions, integrity_check ok).
- `check_bot bot.db --strict` here: 90 image-file-missing ERRORs, the SAME as on the B1 baseline, because this
  copy of the repo has an EMPTY `media/` (0 files). Expected. The check must be run with the live media folder.
- A proposed subject, after `apply --apply`, builds into bot.db with its questions (test_proposals).

## Not verified
- GitHub Actions (pr-check with the new trigger, sync-live, pages, data-writer), GitHub's UI, Render.
- `check_bot --strict` with the real live media folder (0 ERROR still to be confirmed by the owner).
- Live repo: the live workflow still has its own copy of the old guard (B6 replaces it).
- Pictures: a proposal's `image` is only CHECKED (must exist in the file), not bound to the question. Binding and
  type checks (jpg/png/webp, max size) are B3.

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
- A new subject needs a lecture folder in `config/subjects.json` before it gets lecture-based answers; until then
  its answers are NOT-FOUND/INFERRED. Owner decides the folder.
- Student answers on new questions (proposal `answer`) stay hidden. There is no tool yet that releases them. Decide
  whether the owner releases them by hand or through a reply file.

## Decisions (defaults S1-S5 in PLAN.md; none overridden yet)

## Next
- B3 (pictures end to end). Start from `handoff/PLAN.md` and `handoff/NEXT-PROMPT.md`.
