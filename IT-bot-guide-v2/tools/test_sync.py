#!/usr/bin/env python3
"""
test_sync.py - tests for sync_from_live.py (a fake "live" db is built from a modified copy of data/).
  python tools/test_sync.py --data data
Checks: dry run writes nothing | a new subject + new question + changed explanation arrive and `verify` passes |
data/media.json is left alone, a stale subject-<id>.json is removed | a live db that LACKS a question stops the sync
(exit 1, nothing written) and only --force lets it through | a file that is not a bot.db is refused.
"""
import argparse, copy, hashlib, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bot_db_tool as B

def tree_hash(d):
    h = hashlib.sha256()
    for root, _, fs in sorted(os.walk(d)):
        for f in sorted(fs): h.update(os.path.join(root, f).encode()); h.update(open(os.path.join(root, f), 'rb').read())
    return h.hexdigest()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); a = ap.parse_args(); fails = 0
    def check(n, ok, x=''):
        nonlocal fails; print(('PASS  ' if ok else 'FAIL  ') + n + (('  ' + str(x)[:600]) if x and not ok else '')); fails += (not ok)
    run = lambda *args: subprocess.run([sys.executable, os.path.join(HERE, 'sync_from_live.py')] + [str(x) for x in args], capture_output=True, text=True, encoding='utf-8')
    with tempfile.TemporaryDirectory() as td:
        def fresh(name):
            d = os.path.join(td, name); shutil.copytree(a.data, d); open(os.path.join(d, 'media.json'), 'w').write('{"keep": "me"}'); return d
        _, subs, qs = B.load(a.data)
        # fake live: + subject 900 with one question, one explanation changed
        live_d = fresh('live_data'); s2 = copy.deepcopy(subs); s2.append({'id': 900, 'year': 5, 'semester': 2, 'name': 'مادة اختبار', 'track': 'shared'})
        json.dump(s2, open(os.path.join(live_d, 'subjects.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        nid = max(q['id'] for q in qs) + 1
        newq = dict(copy.deepcopy(qs[0]), id=nid, key='f:test00000001', subject_id=900, question='سؤال جديد', options=['أ', 'ب'], correct_index=None, explanation='', needs_review=0, image=None, excluded=1)
        newq.pop('options_raw', None); json.dump([newq], open(os.path.join(live_d, 'questions', 'subject-900.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        f0 = os.path.join(live_d, 'questions', 'subject-%d.json' % qs[0]['subject_id']); rows = json.load(open(f0, encoding='utf-8')); rows[0]['explanation'] = 'شرح جديد من الحي'; json.dump(rows, open(f0, 'w', encoding='utf-8'), ensure_ascii=False)
        live = os.path.join(td, 'live.db'); B.build(live_d, live, force=True, no_media=True)
        # 1 dry run
        d1 = fresh('d1'); before = tree_hash(d1); r = run('--live', live, '--data', d1, '--dry-run', '--no-copy')
        check('dry run: exit 0, reports 1 subject + 1 question added, writes nothing', r.returncode == 0 and 'subjects added 1' in r.stdout and 'questions added 1' in r.stdout and tree_hash(d1) == before, r.stdout + r.stderr)
        # 2 apply
        d2 = fresh('d2'); open(os.path.join(d2, 'questions', 'subject-77.json'), 'w').write('[]'); copy_db = os.path.join(td, 'copy.db')
        r = run('--live', live, '--data', d2, '--bot-db', copy_db)
        _, s_after, q_after = B.load(d2)
        check('apply: new subject, new question and the changed explanation are in data/', r.returncode == 0 and any(s['id'] == 900 for s in s_after) and any(q['key'] == 'f:test00000001' for q in q_after) and any(q['explanation'] == 'شرح جديد من الحي' for q in q_after), r.stdout + r.stderr)
        check('apply: the final verify passes and the live copy was written', 'VERIFY OK' in r.stdout and os.path.isfile(copy_db))
        check('apply: data/media.json untouched; stale subject-77.json removed', json.load(open(os.path.join(d2, 'media.json'))) == {'keep': 'me'} and not os.path.exists(os.path.join(d2, 'questions', 'subject-77.json')))
        # 3 a live db that lost a question
        lost_d = fresh('lost_data'); f1 = os.path.join(lost_d, 'questions', 'subject-%d.json' % qs[0]['subject_id']); rows = json.load(open(f1, encoding='utf-8')); gone = rows.pop(0)['key']; json.dump(rows, open(f1, 'w', encoding='utf-8'), ensure_ascii=False)
        lost = os.path.join(td, 'lost.db'); B.build(lost_d, lost, force=True, no_media=True)
        d3 = fresh('d3'); before = tree_hash(d3); r = run('--live', lost, '--data', d3, '--no-copy')
        check('a live db that lacks a question: exit 1, STOP, nothing written', r.returncode == 1 and 'STOP' in r.stdout and tree_hash(d3) == before, r.stdout + r.stderr)
        r = run('--live', lost, '--data', d3, '--no-copy', '--force')
        check('--force lets it through and the result verifies', r.returncode == 0 and 'VERIFY OK' in r.stdout, r.stdout + r.stderr)
        # 4 not a bot.db
        junk = os.path.join(td, 'junk.db'); open(junk, 'w').write('not sqlite'); d4 = fresh('d4'); before = tree_hash(d4); r = run('--live', junk, '--data', d4, '--no-copy')
        check('a file that is not a bot.db is refused and nothing is written', r.returncode != 0 and tree_hash(d4) == before, r.stdout + r.stderr)
    print('\ntest_sync ' + ('FAILED' if fails else 'OK')); sys.exit(1 if fails else 0)

if __name__ == '__main__': main()
