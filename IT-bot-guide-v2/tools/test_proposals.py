#!/usr/bin/env python3
"""
test_proposals.py - B2: NEW-SUBJECT proposals (proposals/<date>-<sha8>.json) and the one PR path guard.
  python tools/test_proposals.py --data data --lectures ../lecture-site-engine
Works on temp copies: the real data/ folder is never written. Needs git, Python 3.8+ and the picture fixtures
in tests/fixtures/media (no packages beyond the tools themselves).
"""
import argparse, glob, hashlib, json, os, shutil, sqlite3, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, HERE)
from lecturelib import flatn

def tree_hash(path):
    h = hashlib.sha256()
    for dp, dn, fn in sorted(os.walk(path)):
        dn.sort()
        for f in sorted(fn):
            p = os.path.join(dp, f); h.update(os.path.relpath(p, path).encode()); h.update(open(p, 'rb').read())
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); ap.add_argument('--lectures', required=True); a = ap.parse_args()
    DATA = os.path.abspath(a.data); LEC = os.path.abspath(a.lectures); fails = 0
    def check(n, ok, x=''):
        nonlocal fails; print(('PASS  ' if ok else 'FAIL  ') + n + (('  ' + str(x)[:600]) if x and not ok else '')); fails += (not ok)

    # ---------- 1. the PR path guard, in a real git repository ----------
    with tempfile.TemporaryDirectory() as g:
        sh = lambda *c: subprocess.run(list(c), cwd=g, capture_output=True, text=True)
        def w(rel, text='{}'):
            os.makedirs(os.path.dirname(os.path.join(g, rel)) or g, exist_ok=True); open(os.path.join(g, rel), 'w', encoding='utf-8').write(text)
        sh('git', 'init', '-q', '-b', 'main'); sh('git', 'config', 'user.email', 'a@b'); sh('git', 'config', 'user.name', 't')
        w('data/subjects.json', '[]'); w('proposals/2026-12-13-ffffffff.json'); sh('git', 'add', '-A'); sh('git', 'commit', '-qm', 'base')
        cases = [
            ('new proposal, its picture and an intake file -> allowed', ['A proposals/2026-12-13-aaaaaaaa.json', 'A media/0123456789ab.jpg', 'A intake/2/2026-12-13-aaaaaaaa.json'], True),
            ('proposal file with a bad name -> blocked', ['A proposals/notes.json'], False),
            ('proposal that is not .json -> blocked', ['A proposals/2026-12-13-aaaaaaaa.txt'], False),
            ('media named by something other than a content hash -> blocked', ['A media/evil.sh'], False),
            ('new file under data/ -> blocked', ['A data/questions/subject-99.json'], False),
            ('edit data/subjects.json -> blocked', ['M data/subjects.json'], False),
            ('edit a proposal that already exists -> blocked (only NEW files)', ['M proposals/2026-12-13-ffffffff.json'], False),
        ]
        for name, changes, want in cases:
            sh('git', 'checkout', '-qb', 'case', 'main')
            for ch in changes:
                st, rel = ch.split(' ', 1)
                if st == 'A': w(rel, '{"x": 1}' if rel.endswith('.json') else 'x')
                else: w(rel, '{"changed": true}')
            sh('git', 'add', '-A'); sh('git', 'commit', '-qm', name)
            r = subprocess.run([sys.executable, os.path.join(HERE, 'check_pr_paths.py'), '--base', 'main'], cwd=g, capture_output=True, text=True)
            check('PR guard: ' + name, (r.returncode == 0) == want, r.stdout + r.stderr)
            sh('git', 'checkout', '-q', 'main'); sh('git', 'branch', '-D', 'case')

    # ---------- 2. the writer on temp copies ----------
    def proposal(name, year=2, sem=1, track='networks', polls=None, media=None, kind='new-subject'):
        polls = polls if polls is not None else [
            {'question': 'ما هي وحدة قياس التيار ؟', 'options': ['الفولت', 'الأمبير', 'الأوم'], 'answer': 1},
            {'question': 'ما هي وظيفة المقاومة ؟', 'options': ['تخزين الشحنة', 'تحديد التيار', 'توليد الجهد']},
            {'question': 'أي مما يلي عنصر فعال ؟', 'options': ['المقاومة', 'الترانزستور', 'المكثف']},
        ]
        return {'kind': kind, 'subject': {'year': year, 'semester': sem, 'name': name, 'track': track}, 'polls': polls, 'media': media or {}}

    def new_env():
        td = tempfile.mkdtemp(prefix='proposals-test-'); data = os.path.join(td, 'data')
        shutil.copytree(DATA, data)
        for f in ('applied.json', 'media.json', 'aliases.json', 'subjects-applied.json'):
            if os.path.exists(os.path.join(data, f)): os.remove(os.path.join(data, f))
        shutil.rmtree(os.path.join(data, 'provenance'), ignore_errors=True)
        for d in ('media', 'proposals', 'intake', 'replies'): os.makedirs(os.path.join(td, d))
        for f in glob.glob(os.path.join(ROOT, 'tests', 'fixtures', 'media', '*.jpg')): shutil.copy(f, os.path.join(td, 'media'))
        return td, data

    def put(td, name, obj):
        p = os.path.join(td, 'proposals', name)
        json.dump(obj, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 'proposals/' + name

    def run(td, data, *args):
        return subprocess.run([sys.executable, os.path.join(HERE, 'apply_pending.py'), '--data', data, '--root', td, '--lectures', LEC,
                               '--packs', os.path.join(td, 'nopacks')] + list(args), capture_output=True, text=True)

    def subjects(data): return json.load(open(os.path.join(data, 'subjects.json'), encoding='utf-8'))
    def rows(data, sid): return json.load(open(os.path.join(data, 'questions', f'subject-{sid}.json'), encoding='utf-8'))
    def applied_state(data, f): return json.load(open(os.path.join(data, f), encoding='utf-8')) if os.path.exists(os.path.join(data, f)) else {}
    NAME_A = 'مختبر الإلكترونيات'
    BASE_MAX = max(s['id'] for s in subjects(DATA))

    # 2a. new subject: dry run writes nothing; --apply creates subject, questions, mapping; second run is a no-op
    td, data = new_env(); rel = put(td, 'proposal-aaaaaaaa.json'.replace('proposal-', '2026-12-13-'), proposal(NAME_A, track='networks'))
    before = tree_hash(data)
    r = run(td, data)
    check('dry run: new subject reported as created, exit 0', r.returncode == 0 and f'subject {BASE_MAX + 1} (created)' in r.stdout, r.stdout[-400:])
    check('dry run: data/ untouched', tree_hash(data) == before)
    r = run(td, data, '--apply')
    sid = BASE_MAX + 1; subs = {s['id']: s for s in subjects(data)}
    check('apply: subject gets id max+1 with the given fields', r.returncode == 0 and subs.get(sid, {}).get('name') == NAME_A and subs[sid]['track'] == 'networks' and subs[sid]['year'] == 2 and subs[sid]['semester'] == 1, r.stdout[-400:])
    rs = rows(data, sid)
    check('apply: three unsolved, hidden questions with f: keys', len(rs) == 3 and all(x['excluded'] == 1 and x['key'].startswith('f:') for x in rs), rs)
    check('apply: student answer kept with needs_review=1 and correct_index, others unsolved', rs[0]['correct_index'] == 1 and rs[0]['needs_review'] == 1 and rs[1]['correct_index'] is None and rs[1]['needs_review'] == 0, [x['correct_index'] for x in rs])
    check('apply: mapping recorded in subjects-applied.json', applied_state(data, 'subjects-applied.json') == {rel: {'subject_id': sid}}, applied_state(data, 'subjects-applied.json'))
    check('apply: proposal recorded in applied.json', rel in applied_state(data, 'applied.json'))
    snap = tree_hash(data)
    r = run(td, data, '--apply')
    check('replay: nothing pending, data/ unchanged', 'files pending: 0' in r.stdout and r.returncode == 0 and tree_hash(data) == snap, r.stdout[-300:])

    # 2b. the same subject again (other spacing) -> the SAME subject, no duplicate; its new question is added there
    rel2 = put(td, '2026-12-13-bbbbbbbb.json', proposal('مختبر    الإلكترونيات', track='networks', polls=[{'question': 'ما هو المكثف ؟', 'options': ['عنصر يخزن الشحنة', 'عنصر يقاوم التيار']}]))
    r = run(td, data, '--apply')
    subs2 = subjects(data)
    check('duplicate subject: no new subject, question added to the existing one', r.returncode == 0 and len(subs2) == len(subjects(DATA)) + 1 and len(rows(data, sid)) == 4 and 'already exists as' in r.stdout, r.stdout[-400:])

    # 2c. revision of an applied proposal: the same subject again, only the new question is added
    prop = json.load(open(os.path.join(td, rel))); prop['polls'].append({'question': 'ما هو الصمام الثنائي ؟', 'options': ['يسمح بمرور التيار في اتجاه واحد', 'يخزن الشحنة']})
    json.dump(prop, open(os.path.join(td, rel), 'w', encoding='utf-8'), ensure_ascii=False)
    r = run(td, data, '--apply')
    check('revision: reprocessed, same subject, one more question', r.returncode == 0 and 'files pending: 1' in r.stdout and len(subjects(data)) == len(subs2) and len(rows(data, sid)) == 5, r.stdout[-300:])

    # 2d. two new subjects in one run -> two distinct ids
    td, data = new_env()
    put(td, '2026-12-13-cccccccc.json', proposal('تطبيقات الشبكات', year=3, sem=2, track='networks'))
    put(td, '2026-12-13-dddddddd.json', proposal('برمجة متقدمة 2', year=4, sem=1, track='software'))
    r = run(td, data, '--apply')
    new_ids = sorted(s['id'] for s in subjects(data) if s['id'] > BASE_MAX)
    check('two proposals in one run -> ids max+1 and max+2', r.returncode == 0 and new_ids == [BASE_MAX + 1, BASE_MAX + 2], (new_ids, r.stdout[-300:]))

    # 2e. bad input: nothing is applied, subjects.json unchanged, no subject file created
    bad = [
        ('track not allowed', proposal(NAME_A, track='biology'), 'track must be one of'),
        ('year 9', proposal(NAME_A, year=9), 'year must be a number from 1 to 5'),
        ('semester 3', proposal(NAME_A, sem=3), 'semester must be 1 or 2'),
        ('empty name', proposal('   '), 'subject name must be'),
        ('wrong kind', proposal(NAME_A, kind='new-question'), 'kind must be'),
        ('one option only', proposal(NAME_A, polls=[{'question': 'س ؟', 'options': ['أ']}]), 'needs 2 to 6 non-empty options'),
        ('same option twice', proposal(NAME_A, polls=[{'question': 'س ؟', 'options': ['أ', 'أ ']}]), 'two options are the same'),
        ('answer out of range', proposal(NAME_A, polls=[{'question': 'س ؟', 'options': ['أ', 'ب'], 'answer': 5}]), 'answer must be the index'),
        ('picture reference not in file', proposal(NAME_A, polls=[{'question': 'س ؟', 'options': ['أ', 'ب'], 'image': 'nope'}]), 'is not in this file'),
        ('picture file missing', dict(proposal(NAME_A), media={'abc123abc123': {'file': 'media/abc123abc123.jpg', 'sha256': 'x' * 64}}), 'is missing'),
    ]
    for label, obj, want in bad:
        td, data = new_env(); subs_before = subjects(data)
        put(td, '2026-12-13-eeeeeeee.json', obj)
        r = run(td, data, '--apply')
        check(f'bad input ({label}): rejected, nothing applied', r.returncode == 1 and want in r.stdout and subjects(data) == subs_before and not os.path.exists(os.path.join(data, 'questions', f'subject-{BASE_MAX + 1}.json')), r.stdout[-400:])
    td, data = new_env(); open(os.path.join(td, 'proposals', '2026-12-13-ffffffff.json'), 'w').write('{ not json')
    r = run(td, data, '--apply')
    check('bad input (not JSON): rejected', r.returncode == 1 and 'not valid JSON' in r.stdout, r.stdout[-300:])
    td, data = new_env(); fake = os.path.join(td, 'media', 'abc123abc123.jpg'); shutil.copy(glob.glob(os.path.join(ROOT, 'tests', 'fixtures', 'media', '*.jpg'))[0], fake)
    put(td, '2026-12-13-eeeeeeee.json', dict(proposal(NAME_A), media={'abc123abc123': {'file': 'media/abc123abc123.jpg', 'sha256': 'x' * 64}}))
    r = run(td, data, '--apply')
    check('bad input (picture sha256 mismatch): rejected', r.returncode == 1 and 'does not match its sha256' in r.stdout, r.stdout[-300:])

    # 2e2. a valid picture: merged into media.json, NOT bound to any question (binding is B3)
    td, data = new_env(); pic = sorted(glob.glob(os.path.join(td, 'media', '*.jpg')))[0]
    h = hashlib.sha256(open(pic, 'rb').read()).hexdigest(); mid = h[:12]
    shutil.move(pic, os.path.join(td, 'media', mid + '.jpg'))
    put(td, '2026-12-13-aaaaaaaa.json', proposal(NAME_A, polls=[{'question': 'ما هذا الشكل ؟', 'options': ['أ', 'ب'], 'answer': 0, 'image': mid}],
        media={mid: {'file': f'media/{mid}.jpg', 'sha256': h, 'original_names': ['x.jpg'], 'caption': 'الشكل'}}))
    r = run(td, data, '--apply')
    mj = applied_state(data, 'media.json')
    qkey = next(x['key'] for x in rows(data, BASE_MAX + 1) if x['question'] == 'ما هذا الشكل ؟')
    check('valid picture: merged into media.json and bound to ITS question (explicit image)', r.returncode == 0 and mid in mj and mj[mid]['used_by'] == [qkey] and mj[mid]['sha256'] == h, (r.stdout[-300:], mj))

    # 2g. B3 pictures end to end: bind, build, check, missing file, bad files, existing pictures untouched
    from check_bot import connect, run_checks
    def picture_env(name_hint='x'):
        td, data = new_env(); pic = sorted(glob.glob(os.path.join(td, 'media', '*.jpg')))[0]
        h = hashlib.sha256(open(pic, 'rb').read()).hexdigest(); mid = h[:12]
        shutil.move(pic, os.path.join(td, 'media', mid + '.jpg'))
        return td, data, mid, h
    def build_db(td, data, name):
        out = os.path.join(td, name)
        rb = subprocess.run([sys.executable, os.path.join(HERE, 'bot_db_tool.py'), 'build', data, out, '--force', '--media-dir', os.path.join(td, 'media')], capture_output=True, text=True)
        return out, rb
    def issues_of(db):
        conn = connect(db); out = run_checks(conn, os.path.dirname(os.path.abspath(db)), None); conn.close(); return out

    td, data, mid, h = picture_env()
    put(td, '2026-12-13-aaaaaaaa.json', proposal(NAME_A, polls=[{'question': 'ما هذا الشكل ؟', 'options': ['أ', 'ب'], 'answer': 0, 'image': mid}],
        media={mid: {'file': f'media/{mid}.jpg', 'sha256': h, 'original_names': [], 'caption': 'الشكل'}}))
    old_db, rbo = build_db(td, data, 'old.db')                  # the state before the apply (no media.json yet)
    r = run(td, data, '--apply'); assert r.returncode == 0, r.stdout[-400:]
    newdb, rbn = build_db(td, data, 'new.db')
    check('B3 build: bot_db_tool build runs with the picture', rbn.returncode == 0, rbn.stdout + rbn.stderr)
    con = sqlite3.connect(newdb); img = con.execute('SELECT image FROM questions WHERE question=?', ('ما هذا الشكل ؟',)).fetchone(); con.close()
    check('B3 build: the pictured question gets its file in the image column', img and img[0] == f'media/{mid}.jpg', img)
    qk = next(x['key'] for x in rows(data, BASE_MAX + 1) if x['question'] == 'ما هذا الشكل ؟')
    check('B3 check: no image problem for the new subject (file present)', not [x for x in issues_of(newdb) if x[1] == qk], issues_of(newdb)[:3])
    os.remove(os.path.join(td, 'media', mid + '.jpg'))
    hid = [x for x in issues_of(newdb) if x[1] == qk]
    check('B3 check: picture file removed -> ERROR on the hidden new question (caught before release)', len(hid) == 1 and hid[0][0] == 'ERROR' and hid[0][2] == 'image-file-missing-hidden' and hid[0][3].endswith(mid + '.jpg'), hid)
    shutil.copy(glob.glob(os.path.join(ROOT, 'tests', 'fixtures', 'media', '*.jpg'))[0], os.path.join(td, 'media', mid + '.jpg'))
    # existing pictures: the old rows keep exactly the same image values after the apply
    oc = sqlite3.connect(old_db); nc = sqlite3.connect(newdb)
    old_img = dict(oc.execute('SELECT key, image FROM questions WHERE image IS NOT NULL AND image!=""').fetchall())
    new_img = dict(nc.execute('SELECT key, image FROM questions WHERE image IS NOT NULL AND image!=""').fetchall()); oc.close(); nc.close()
    changed = [k for k in old_img if new_img.get(k) != old_img[k]]
    check('B3 compare: every existing picture unchanged (count and values)', len(old_img) > 0 and not changed and len(old_img) == len([k for k in new_img if k in old_img]), (len(old_img), changed[:3]))

    # bad picture files: wrong type, too big, not named by its content -> rejected, nothing applied
    td, data, mid, h = picture_env()
    open(os.path.join(td, 'media', mid + '.png'), 'wb').write(open(os.path.join(td, 'media', mid + '.jpg'), 'rb').read())
    hp = hashlib.sha256(open(os.path.join(td, 'media', mid + '.png'), 'rb').read()).hexdigest()
    put(td, '2026-12-13-aaaaaaaa.json', proposal(NAME_A, media={mid: {'file': f'media/{mid}.png', 'sha256': hp}}))
    r = run(td, data, '--apply'); check('B3 bad file: a JPEG saved as .png is rejected', r.returncode == 1 and 'content is not a real png file' in r.stdout, r.stdout[-300:])
    td, data, mid, h = picture_env()
    big = os.path.join(td, 'media', mid + '.jpg'); open(big, 'wb').write(b'\xff\xd8\xff' + b'0' * 2_000_000)
    hb = hashlib.sha256(open(big, 'rb').read()).hexdigest(); bmid = hb[:12]; os.rename(big, os.path.join(td, 'media', bmid + '.jpg'))
    put(td, '2026-12-13-aaaaaaaa.json', proposal(NAME_A, media={bmid: {'file': f'media/{bmid}.jpg', 'sha256': hb}}))
    r = run(td, data, '--apply'); check('B3 bad file: a picture over the size limit is rejected', r.returncode == 1 and 'bytes (allowed' in r.stdout, r.stdout[-300:])
    td, data, mid, h = picture_env()
    put(td, '2026-12-13-aaaaaaaa.json', proposal(NAME_A, media={'abcdefabcdef': {'file': f'media/{mid}.jpg', 'sha256': h}}))
    r = run(td, data, '--apply'); check('B3 bad file: an id that is not the content name is rejected', r.returncode == 1 and 'is not named by its content' in r.stdout, r.stdout[-300:])
    check('B3 bad file: nothing applied in these cases', not os.path.exists(os.path.join(data, 'applied.json')))

    # an existing question that ALREADY has a picture: the new picture is not attached (owner decides)
    with_pic = next(x for x in json.load(open(os.path.join(DATA, 'questions', 'subject-2.json'), encoding='utf-8')) if x.get('image'))
    td, data, mid, h = picture_env(); sub2 = subjects(DATA); s2 = next(s for s in sub2 if s['id'] == 2)
    put(td, '2026-12-13-aaaaaaaa.json', proposal(s2['name'], year=s2['year'], sem=s2['semester'], track=s2['track'],
        polls=[{'question': with_pic['question'], 'options': with_pic['options'], 'image': mid}],
        media={mid: {'file': f'media/{mid}.jpg', 'sha256': h}}))
    r = run(td, data, '--apply'); mj = applied_state(data, 'media.json')
    check('B3 existing picture: the question already has one -> new picture NOT attached, decision listed', r.returncode == 0 and 'NOT attached' in r.stdout and with_pic['key'] not in mj.get(mid, {}).get('used_by', []), r.stdout[-300:])

    # 2f. a proposed subject survives a real database build
    td, data = new_env(); put(td, '2026-12-13-aaaaaaaa.json', proposal(NAME_A, track='networks')); run(td, data, '--apply')
    db = os.path.join(td, 'bot.db')
    rb = subprocess.run([sys.executable, os.path.join(HERE, 'bot_db_tool.py'), 'build', data, db, '--force'], capture_output=True, text=True)
    if rb.returncode == 0 and os.path.exists(db):
        con = sqlite3.connect(db)
        got = con.execute('SELECT name, track FROM subjects WHERE id=?', (BASE_MAX + 1,)).fetchone()
        n = con.execute('SELECT COUNT(*) FROM questions WHERE subject_id=?', (BASE_MAX + 1,)).fetchone()[0]; con.close()
        check('build: new subject and its 3 questions are in bot.db', got == (NAME_A, 'networks') and n == 3, (got, n))
    else:
        check('build: bot_db_tool build runs on the applied data', False, rb.stdout + rb.stderr)

    print('\ntest_proposals ' + ('FAILED' if fails else 'OK')); sys.exit(1 if fails else 0)

if __name__ == '__main__': main()
