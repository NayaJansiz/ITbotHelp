#!/usr/bin/env python3
"""
test_live_workflow.py - checks the PATCHED live workflow (live-patch/student-submissions.yml) and the shared guard.
  python tools/test_live_workflow.py
Part 1: the workflow file (YAML parses; trusted tools pinned; shared guard used; no hardcoded repair; push retry; proposals trigger).
Part 2: tools/check_pr_paths.py on a temporary git repo, with the same cases the live guard must accept or reject.
It does NOT contact GitHub and does NOT run the workflow on GitHub (that needs the owner's trial PR).
"""
import os, subprocess, sys, tempfile, shutil

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, '..'))
WF = os.path.join(APP, 'live-patch', 'student-submissions.yml')
GUARD = os.path.join(HERE, 'check_pr_paths.py')
fails = 0

def check(name, ok, detail=''):
    global fails
    print(('PASS  ' if ok else 'FAIL  ') + name + ('' if ok else '  -> ' + str(detail)[:300]))
    if not ok:
        fails += 1

def part1():
    import yaml
    text = open(WF, encoding='utf-8').read()
    try:
        doc = yaml.safe_load(text)
        check('workflow YAML parses', True)
    except Exception as e:
        check('workflow YAML parses', False, e); return
    on = doc.get(True, doc.get('on'))  # PyYAML reads the key `on` as True
    steps = doc['jobs']['process']['steps']
    names = [s.get('name', '') for s in steps]
    def idx(sub):
        for i, s in enumerate(steps):
            if sub in s.get('name', ''):
                return i
        return -1
    pin = idx('tools version is pinned')
    checkout_ix = idx('Check out IT-bot (the database source of truth)')
    trusted = idx("trusted answer-processing tools")
    guard = idx('Reject changes outside student submissions')
    check('a pin check runs before the first checkout', 0 <= pin < checkout_ix, names)
    check('trusted tools checkout comes before the guard', 0 <= trusted < guard, names)
    check('trusted tools use the TOOLS_REF variable (not main)',
          steps[trusted]['with'].get('ref') == '${{ vars.TOOLS_REF }}', steps[trusted].get('with'))
    lect = [s for s in steps if s.get('name') == 'Check out lecture text'][0]
    check('lecture text is pinned (LECTURES_REF or a SHA)', 'vars.LECTURES_REF' in lect['with'].get('ref', ''), lect.get('with'))
    run_guard = steps[guard].get('run', '')
    check('guard calls the shared tools/check_pr_paths.py', 'tools/check_pr_paths.py' in run_guard, run_guard)
    check('no inline copy of the guard in the workflow', 'def allowed' not in text and 'ALLOWED' not in text)
    check('no hardcoded data repair code in the workflow', 'UPDATE questions' not in text and 'refusing automatic repair' not in text and 'original = [' not in text)
    push = [s for s in steps if 'Commit the rebuilt' in s.get('name', '')][0]['run']
    check('push retries up to 3 times with rebase', 'for attempt in 1 2 3' in push and 'git rebase origin/main' in push)
    check('push refuses when main changed bot.db during the run', 'git diff --quiet "$BASE_SHA" origin/main -- bot.db' in push)
    check('no bare git push to main', 'git push origin HEAD:main' in push and 'if git push origin HEAD:main' in push)
    trig = on['pull_request']['paths'], on['push']['paths']
    check("proposals/** triggers the workflow on PR and push",
          all('proposals/**' in p for p in trig), trig)
    check('no unpinned "ref: main" for the tools', 'ref: main' not in text)

def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True, check=True).stdout

def part2():
    tmp = tempfile.mkdtemp(prefix='guardtest-')
    try:
        repo = os.path.join(tmp, 'bot')
        os.makedirs(os.path.join(repo, 'data'))
        os.makedirs(os.path.join(repo, 'intake', '2'))
        open(os.path.join(repo, 'data', 'subjects.json'), 'w').write('{}\n')
        open(os.path.join(repo, 'intake', '2', 'x.json'), 'w').write('{}\n')
        open(os.path.join(repo, 'bot.db'), 'wb').write(b'x')
        os.makedirs(os.path.join(repo, 'sources'))
        open(os.path.join(repo, 'sources', 'manifest.json'), 'w').write('{}\n')
        git(repo, 'init', '-q'); git(repo, 'config', 'user.email', 't@t'); git(repo, 'config', 'user.name', 't')
        git(repo, 'add', '-A'); git(repo, 'commit', '-q', '-m', 'base'); git(repo, 'branch', '-M', 'main')
        cases = [
            ('new proposal + picture + intake file (A)', [('A', 'proposals/2026-12-13-aaaaaaaa.json'), ('A', 'media/0123456789ab.jpg'), ('A', 'intake/2/2026-12-13-aaaaaaaa.json')], 0),
            ('new inbox pdf for a subject', [('A', 'inbox/12/07-git.pdf')], 0),
            ('new source markdown and figure', [('A', 'sources/9/wp-lecture-3.md'), ('A', 'sources/9/figs/p1.png')], 0),
            ('sources/manifest.json modified', [('M', 'sources/manifest.json')], 0),
            ('change to data/subjects.json', [('M', 'data/subjects.json')], 1),
            ('change to bot.db', [('M', 'bot.db')], 1),
            ('new file under the workflows folder', [('A', '.github/workflows/evil.yml')], 1),
            ('intake file without a subject folder', [('A', 'intake/x.json')], 1),
            ('modify an existing intake file (live allowed it; shared guard is add-only)', [('M', 'intake/2/x.json')], 1),
            ('proposal with a bad name', [('A', 'proposals/bad.json')], 1),
            ('media file not named by hash', [('A', 'media/photo.jpg')], 1),
            ('delete an existing file', [('D', 'intake/2/x.json')], 1),
        ]
        for name, changes, want in cases:
            git(repo, 'checkout', '-q', '-B', 'pr', 'main')
            for st, path in changes:
                full = os.path.join(repo, path)
                if st == 'D':
                    git(repo, 'rm', '-q', path)
                elif st == 'M':
                    open(full, 'a').write(' ')
                    git(repo, 'add', path)
                else:
                    os.makedirs(os.path.dirname(full), exist_ok=True)
                    open(full, 'wb').write(b'x')
                    git(repo, 'add', path)
            git(repo, 'commit', '-q', '-m', name, '--allow-empty')
            r = subprocess.run([sys.executable, GUARD, '--base', 'main', '--head', 'pr'], cwd=repo, capture_output=True, text=True)
            check(f'guard exit {want}: {name}', r.returncode == want, (r.stdout + r.stderr).strip())
            git(repo, 'checkout', '-q', 'main')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

part1()
part2()
print('ALL CHECKS PASSED' if fails == 0 else f'{fails} CHECK(S) FAILED')
sys.exit(1 if fails else 0)
