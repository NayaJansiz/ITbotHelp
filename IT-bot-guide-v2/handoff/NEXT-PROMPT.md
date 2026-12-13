Paste this into the next Claude account together with `batchN.patch` (cumulative) and, if you have them, any owner answers.

---
You are continuing a multi-session job on https://github.com/NayaJansiz/ITbotHelp (folder IT-bot-guide-v2). The live bot repo is https://github.com/nadeembrijawy/IT-bot (read-only for you).
1. `git clone` ITbotHelp, then `git am` the attached cumulative patch(es) on top of main 9696b96.
2. Read `IT-bot-guide-v2/AGENTS.md`, then `handoff/STATE.md`, then `handoff/PLAN.md`.
3. Do ONLY batch **B<N>** from the plan. Plan the files and checks first and show them; wait for my OK before changing `data/`.
4. Never push, never touch Render or the live repo, never print tokens. Show real test output; say what you could not test.
5. When done, give me: the updated cumulative patch (`git format-patch 9696b96`), the updated `handoff/STATE.md`, and this prompt filled for batch B<N+1>. If you are running out of usage, stop at a clean point and still give the patch, STATE.md, and a list of what is half done.
My language: English (student-facing text stays Arabic).
---
