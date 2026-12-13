# NEXT PROMPT (after B6)

Plan B0 to B6 is complete in ITbotHelp (cumulative patch `batch6.patch` on 9696b96).
There is NO planned next batch. Only do a follow-up if the owner asks for one. Typical follow-ups:
- the owner's trial PR found a problem (paste the Actions log step and the first 20 lines);
- the owner decided one of the open items in `OWNER-DECISIONS.md` (D-B6-3 revisions, Render paths, misfiled uploads);
- real-GitHub test of B5 (`handoff/OWNER-TRIAL-PR.md` steps 3 and 4).

Rules: clone ITbotHelp, `git checkout 9696b96`, `git am batch6.patch`; read `IT-bot-guide-v2/AGENTS.md`, `handoff/STATE.md`, `handoff/PLAN.md`.
Plan first, wait for OK before anything in `data/`. Never push, never touch Render or the live repo, never print tokens.
Run `python tools/run_all.py --lectures <path> --node-modules <path>` and paste the real output.
