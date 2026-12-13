#!/usr/bin/env python3
"""
test_forms.py - B4: the manual proposal form on site/index.html, end to end.
  python tools/test_forms.py --data data --lectures ../lectures-repo --node-modules ../nm
 1. builds a temp site (subject 11), runs tools/smoke_forms.js (jsdom) which fills the form and downloads two ZIPs
 2. every path in each ZIP passes the PR guard (check_pr_paths.allowed)
 3. the ZIPs are merged into a temp copy of the repo with apply_pending --apply: new subject created hidden (answer held, picture bound),
    new question in subject 11 (answer held, picture bound), the duplicate was not sent, replay = no change.
The real data/ is never written. The browser canvas resize is NOT covered (jsdom has none).
"""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, HERE)
from check_pr_paths import allowed

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); ap.add_argument('--lectures', required=True); ap.add_argument('--node-modules', required=True); a = ap.parse_args()
    fails = 0
    def check(n, ok, x=''):
        nonlocal fails; print(('PASS  ' if ok else 'FAIL  ') + n + (('  ' + str(x)[:600]) if x and not ok else '')); fails += (not ok)
    td = tempfile.mkdtemp(prefix='forms-test-'); site = os.path.join(td, 'site'); os.makedirs(site); out = os.path.join(td, 'out'); os.makedirs(out)
    shutil.copy(os.path.join(ROOT, 'site', 'index.html'), site)
    b = subprocess.run([sys.executable, os.path.join(HERE, 'build_site.py'), '--data', a.data, '--lectures', a.lectures, '--subject', '11', '--out', os.path.join(site, 'packs')], capture_output=True, text=True, encoding='utf-8')
    check('temp site built', b.returncode == 0, b.stdout + b.stderr)
    pic = sorted(glob.glob(os.path.join(ROOT, 'tests', 'fixtures', 'media', '*.jpg')))[0]
    r = subprocess.run(['node', os.path.join(HERE, 'smoke_forms.js'), site, a.node_modules, pic, out], capture_output=True, text=True, encoding='utf-8')
    print(r.stdout.rstrip()); check('smoke_forms.js (jsdom) passed', r.returncode == 0, r.stderr[-400:])
    if r.returncode: sys.exit(1)
    repo = os.path.join(td, 'repo'); os.makedirs(repo); data = os.path.join(repo, 'data'); shutil.copytree(a.data, data)
    for f in ('applied.json', 'media.json', 'aliases.json', 'subjects-applied.json'):
        if os.path.exists(os.path.join(data, f)): os.remove(os.path.join(data, f))
    shutil.rmtree(os.path.join(data, 'provenance'), ignore_errors=True)
    shutil.copytree(os.path.join(ROOT, 'config'), os.path.join(repo, 'config')); shutil.copytree(os.path.join(ROOT, 'sources'), os.path.join(repo, 'sources'))
    for z in ('new.zip', 'existing.zip'):
        zf = zipfile.ZipFile(os.path.join(out, z)); names = zf.namelist()
        check(f'{z}: every path passes the PR path guard', all(allowed('A', n) for n in names), names)
        zf.extractall(repo)
        for n in names:
            if n.startswith('media/'):
                sha = hashlib.sha256(zf.read(n)).hexdigest(); check(f'{z}: {n} is named by its own sha256', os.path.basename(n).startswith(sha[:12]))
    def run(*x): return subprocess.run([sys.executable, os.path.join(HERE, 'apply_pending.py'), '--data', data, '--root', repo, '--lectures', a.lectures, '--packs', os.path.join(repo, 'nopacks'), '--config', os.path.join(repo, 'config', 'subjects.json')] + list(x), capture_output=True, text=True, encoding='utf-8')
    d = run(); check('dry run exit 0, no errors', d.returncode == 0 and 'errors: 0' in d.stdout, d.stdout[-700:] + d.stderr[-300:])
    before = len(json.load(open(os.path.join(data, 'subjects.json'), encoding='utf-8')))
    ap1 = run('--apply'); check('apply exit 0', ap1.returncode == 0, ap1.stdout[-900:] + ap1.stderr[-300:])
    subs = json.load(open(os.path.join(data, 'subjects.json'), encoding='utf-8')); new = [s for s in subs if s['name'] == 'مادة تجريبية للاختبار']
    check('new subject created (year 2, semester 1, networks)', len(subs) == before + 1 and len(new) == 1 and (new[0]['year'], new[0]['semester'], new[0]['track']) == (2, 1, 'networks'), new)
    rows = json.load(open(os.path.join(data, 'questions', f'subject-{new[0]["id"]}.json'), encoding='utf-8')) if new else []
    check('new subject: 2 questions, all hidden', len(rows) == 2 and all(r['excluded'] == 1 for r in rows), rows)
    ans = [r for r in rows if r['correct_index'] == 1]; check('student answer held for review (needs_review=1)', len(ans) == 1 and ans[0]['needs_review'] == 1)
    media = json.load(open(os.path.join(data, 'media.json'), encoding='utf-8'))
    used = {k for m in media.values() for k in m['used_by']}
    check('pictures bound on purpose: new-subject question and subject-11 question', len(used) == 2, used)
    q11 = json.load(open(os.path.join(data, 'questions', 'subject-11.json'), encoding='utf-8')); mine = [r for r in q11 if r['question'].startswith('سؤال جديد كلياً')]
    check('subject 11: exactly the 1 new question added (duplicate not sent), hidden, answer held', len(mine) == 1 and mine[0]['excluded'] == 1 and mine[0]['correct_index'] == 2 and mine[0]['needs_review'] == 1, mine)
    snap = lambda: hashlib.sha256(b''.join(open(p, 'rb').read() for p in sorted(glob.glob(os.path.join(data, '**', '*.json'), recursive=True)))).hexdigest()
    h1 = snap(); run('--apply'); check('replay = no change', h1 == snap())
    print('\ntest_forms ' + ('FAILED' if fails else 'OK')); sys.exit(1 if fails else 0)

if __name__ == '__main__': main()
