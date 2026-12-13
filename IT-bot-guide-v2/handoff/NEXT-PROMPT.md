Paste this into the next Claude account together with `batch4.patch` (cumulative: B0+B1+B2+B3+B4) and any owner answers.

---
You are continuing a multi-session job on https://github.com/NayaJansiz/ITbotHelp (folder IT-bot-guide-v2). The live bot repo is https://github.com/nadeembrijawy/IT-bot (read-only for you).
1. `git clone` ITbotHelp, `git checkout 9696b96`, then `git am batch4.patch` (cumulative).
   Test setup: `git clone https://github.com/homs-uni/lecture-site-engine ../lectures-repo`; `mkdir ../nm && cd ../nm && npm install jsdom pdfjs-dist@3.11.174`; `pip install pymupdf pillow beautifulsoup4`.
   Baseline: `python tools/run_all.py --lectures ../lectures-repo --node-modules ../nm` must end with ALL TESTS PASSED (15 suites).
2. Read `IT-bot-guide-v2/AGENTS.md`, then `handoff/STATE.md`, then `handoff/PLAN.md`.
3. Do ONLY batch **B5** from the plan (send to GitHub from the page: token in memory only, fork, branch, one commit, PR; mocked-API tests). Plan the files and checks first and show them; wait for my OK before changing anything in `data/`.
4. Never push, never touch Render or the live repo, never print tokens. Show real test output; say what you could not test.
5. When done, give me: the updated cumulative patch (`git format-patch 9696b96 --binary --stdout > batch5.patch`), the updated `handoff/STATE.md`, and this prompt filled for batch B6. If you are running out of usage, stop at a clean point and still give the patch, STATE.md, and a list of what is half done.
My language: English (student-facing text stays Arabic).
---
