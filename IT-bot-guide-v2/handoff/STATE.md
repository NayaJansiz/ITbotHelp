# STATE (update at the end of every batch)

Last updated: 2026-12-13 by batch B1. Baseline: ITbotHelp main 9696b96; live nadeembrijawy/IT-bot main 5abe969.
Apply order: `git am batch1.patch` on 9696b96 (it contains B0 + B1, cumulative).

## Done
- B0: audit and plan (`handoff/PLAN.md`).
- B1:
  - `tools/sync_from_live.py` (+ `tools/test_sync.py`, registered in `run_all.py`): refreshes `data/` and the `bot.db` copy from the live bot.db; read-only on live; stops if live has fewer rows; keeps media.json/aliases/provenance; ends with a lossless verify.
  - `data/` and `bot.db` now = live bot.db (40 subjects, 1252 questions, 1155 visible). `SNAPSHOT.md` regenerated against the live media folder (51 files).
  - `.github/workflows/sync-live.yml` (root, active): weekly + manual, fetches the raw live bot.db, commits data/ + bot.db with pull --rebase retry, then dispatches pages.yml. NOT run on GitHub yet.
  - Page: the dated shared branch is gone. Upload links now open the fork's `main` (`/upload/main[/replies/<id>|/inbox/<id>]`); every page load shows a fresh branch name `submission/<yyyymmdd>-<4 hex>` (read-only box `#branchName`) that the student types into GitHub's "Create a new branch for this commit and start a pull request" box; the PR button compares `main...<user>:<that branch>` on the live repo.
  - `set_repo.py` fixed (edits `REPO` + `DATA_BRANCH`); `test_tools` and both smoke tests updated.
  - `test_tools` NOT-FOUND assertion relaxed to ">= 1" (real data can add natural NOT-FOUNDs; the invented-quote check is still exactly 1).

## Verified (run here, 2026-12-13)
- `run_all.py --lectures <fresh lecture-site-engine clone> --node-modules <jsdom+pdfjs-dist@3.11.174>`: ALL 13 suites pass, none skipped.
- `bot_db_tool verify bot.db data --no-media`: VERIFY OK. `check_bot bot.db --strict` (with the live media folder next to it): 0 ERROR, 925 WARNING.
- Without the media folder `check_bot --strict` shows 90 `image-file-missing` ERRORs because THIS repo has no `media/`; that is expected, not a data fault.

## Not verified
- GitHub Actions (sync-live, pages, data-writer), GitHub's upload/commit form wording ("Create a new branch for this commit and start a pull request") and where "Propose changes" lands (upstream vs fork) - written from memory of the GitHub UI; the owner's trial PR must confirm.
- Render.

## Findings for the owner (no action taken)
- Live shows 900 of 1155 visible questions with `needs_review=1` (was 257 on Oct 21): answers from paraphrase/inferred/student sources stay visible but flagged, by design. Decide if that is acceptable.
- `y4:m224` and `y4:net12` still have options longer than 100 chars in LIVE (4 `option-clipped` warnings); the Oct 21 shortened wording was never committed anywhere and its exact text is not in the repo, so I did not invent it. `y3:p116` is already fixed in live.
- Still open from B0: stray `master` branch upstream; `inbox/12/07-git.pdf` + `sources/12/07-git.*` under Operations Research 2; nested `replies/8/replies/8/*` and `replies/8/sources/8/*`.
- The old workflow in ITbotHelp (`data-writer.yml`, intake/replies in THIS repo) and `sync-live.yml` assume different writers; sync assumes the live repo is the only writer of questions.

## Decisions (defaults S1-S5 in PLAN.md; none overridden yet)

## Next
- B2 (proposal format, shared path guard, writer assigns subject id). Start from `handoff/PLAN.md`.
