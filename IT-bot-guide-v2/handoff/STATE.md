# STATE (update at the end of every batch)

Last updated: 2026-12-13 by batch B0 (audit + plan).
Baseline: ITbotHelp main 9696b96; live nadeembrijawy/IT-bot main 5abe969.

## Done
- B0: audit of ITbotHelp and the live repo; findings and plan written (`handoff/PLAN.md`). No code or data changed.

## Verified (run here)
- ITbotHelp: `check_bot --strict` on its bot.db (0 ERROR, 316 WARNING), `bot_db_tool verify` shows 3 rows differ from data (the 3 unpublished option fixes), `selftest`, `test_apply`, `test_sources` pass against a fresh lecture-site-engine clone (331 par*.md files exist now).
- Live repo: 40 subjects, 1252 questions (1155 visible), 95 pictured questions, 0 missing picture files. Upstream heads: main, master. The dated upload branch in the page does not exist upstream.

## Not verified
- GitHub Actions on GitHub, GitHub API from the page, Render. Browser tests need jsdom/pdfjs (`npm install jsdom pdfjs-dist@3.11.174`) — not run in B0.

## Decisions (defaults S1-S5 in PLAN.md; owner has not overridden any yet)

## Next
- B1.
