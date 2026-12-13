#!/usr/bin/env python3
"""
test_import.py - importing a Telegram export into the new-subject form (site/index.html).
  python tools/test_import.py --data data --lectures ../lecture-site-engine --node-modules <dir with node_modules/jsdom>
1. builds a fixture export (4 polls, one duplicate, one with 7 options, one picture message) with names and dates to be dropped
2. runs tools/smoke_import.js (jsdom): import, tick, add rows, attach one picture, build the ZIP
3. checks the ZIP: only one proposal + one picture; no sender name, date or message id; the picture is bound only to the chosen question
4. parity: tools/ingest_polls.py on the same export finds the same fingerprints; the duplicate is the same question; the 7-option poll is excluded on the page
"""
import argparse, glob, hashlib, json, os, shutil, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..'); sys.path.insert(0, HERE)

def poll(n, q, opts, fwd=''):
    f = f'<div class="forwarded body"><div class="from_name">{fwd}</div></div>' if fwd else ''
    return (f'<div class="message default clearfix" id="message{n}"><div class="body">{f}<div class="media_wrap clearfix"><div class="media_poll"><div class="question bold">{q}</div>'
            f'<div class="details">Anonymous poll</div><div class="answers">' + ''.join(f'<div class="answer">- {o}</div>' for o in opts) + '</div><div class="total">0 votes</div></div></div></div></div>\n')

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); ap.add_argument('--lectures', required=True); ap.add_argument('--node-modules', required=True); a = ap.parse_args()
    fails = 0
    def check(n, ok, x=''):
        nonlocal fails; print(('PASS  ' if ok else 'FAIL  ') + n + (('  ' + str(x)[:600]) if x and not ok else '')); fails += (not ok)
    try:
        from lecturelib import fp_parts
    except ImportError as e:
        print('SKIP  test_import (' + str(e) + ')'); return
    pics = sorted(glob.glob(os.path.join(ROOT, 'tests', 'fixtures', 'media', '*.jpg')))
    if not pics: check('a fixture picture exists (tests/fixtures/media/*.jpg)', False); sys.exit(1)
    pic = pics[0]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
        # ---- 1. fixture export: names, dates and message ids that must NOT reach the proposal
        exp = os.path.join(td, 'export'); os.makedirs(os.path.join(exp, 'photos'))
        shutil.copy(pic, os.path.join(exp, 'photos', 'photo_1.jpg'))
        h = '<html><body><div class="history">\n<div class="message service" id="message1"><div class="body details">Group created</div></div>\n'
        h += poll(10, '1- ما هو بروتوكول HTTP؟', ['طبقة النقل', 'طبقة التطبيقات', 'طبقة الشبكة'], 'Ali Saleh 12.03.2026 10:11:00')
        h += poll(11, '2- ما هو بروتوكول HTTP؟', ['طبقة الشبكة', 'طبقة النقل', 'طبقة التطبيقات'], 'Sara Omar 13.03.2026 09:00:00')   # same question and options, other order = duplicate
        h += poll(12, '3- ما هو IP؟', ['عنوان', 'برنامج'])
        h += poll(13, '4- سؤال بسبعة خيارات', ['أ', 'ب', 'ج', 'د', 'هـ', 'و', 'ز'])
        h += ('<div class="message default clearfix" id="message30"><div class="body"><div class="media_wrap"><a class="photo_wrap" href="photos/photo_1.jpg">'
              '<img class="photo" src="photos/photo_1_thumb.jpg"></a></div></div></div>\n</div></body></html>')
        open(os.path.join(exp, 'messages.html'), 'w', encoding='utf-8').write(h)
        # ---- temp site (new-subject mode needs no packs, but the page loads them)
        site = os.path.join(td, 'site'); os.makedirs(site); shutil.copy(os.path.join(ROOT, 'site', 'index.html'), site)
        b = subprocess.run([sys.executable, os.path.join(HERE, 'build_site.py'), '--data', a.data, '--lectures', a.lectures, '--subject', '11', '--out', os.path.join(site, 'packs')], capture_output=True, text=True, encoding='utf-8')
        check('temp site built', b.returncode == 0, b.stdout + b.stderr)
        out = os.path.join(td, 'out'); os.makedirs(out)
        # ---- 2. jsdom smoke
        r = subprocess.run(['node', os.path.join(HERE, 'smoke_import.js'), site, a.node_modules, exp, pic, out], capture_output=True, text=True, encoding='utf-8')
        print(r.stdout.rstrip()); check('smoke_import.js (jsdom) passed', r.returncode == 0, r.stderr[-400:])
        if r.returncode or not os.path.exists(os.path.join(out, 'import.zip')):
            print('\ntest_import: FAILED'); sys.exit(1)
        # ---- 3. the ZIP
        with zipfile.ZipFile(os.path.join(out, 'import.zip')) as z:
            names = z.namelist(); crc = z.testzip(); raw = {n: z.read(n) for n in names}
        check('zip is valid (CRC of every file)', crc is None, crc)
        pj = [n for n in names if n.startswith('proposals/')]; pm = [n for n in names if n.startswith('media/')]
        check('zip holds exactly one proposal and one picture', len(names) == 2 and len(pj) == 1 and len(pm) == 1, names)
        text = raw[pj[0]].decode('utf-8'); prop = json.loads(text)
        check('proposal is a new-subject file', prop.get('kind') == 'new-subject', prop.get('kind'))
        leaks = [s for s in ['Ali', 'Sara', 'Saleh', 'Omar', '12.03.2026', '13.03.2026', '09:00:00', '10:11:00', 'message10', 'message11', 'message12', 'message13', 'Anonymous poll', 'message30', 'photo_1']
                 if s in text]
        check('privacy: no sender name, date, time, message id or file name from the export in the proposal', not leaks, leaks)
        check('two questions only (the duplicate and the 7-option poll are not in the ZIP)', len(prop['polls']) == 2, [p['question'] for p in prop['polls']])
        p0, p1 = prop['polls']
        check('question numbers are removed and text kept', p0['question'] == 'ما هو بروتوكول HTTP؟' and p1['question'] == 'ما هو IP؟', (p0['question'], p1['question']))
        check('options kept in the typed order', p0['options'] == ['طبقة النقل', 'طبقة التطبيقات', 'طبقة الشبكة'] and p1['options'] == ['عنوان', 'برنامج'], (p0['options'], p1['options']))
        check('only question, options, image (and answer if typed) in each poll', all(set(p) <= {'question', 'options', 'answer', 'image'} for p in prop['polls']), [sorted(p) for p in prop['polls']])
        mid = pm[0].split('/')[1][:-4]
        check('the picture is bound only to the question the student chose', p0.get('image') == mid and 'image' not in p1, (p0.get('image'), p1.get('image'), mid))
        m = prop['media']; check('media entry matches the picture file (name = hash, sha256 equal)', list(m) == [mid] and m[mid]['file'] == f'media/{mid}.jpg' and m[mid]['sha256'] == hashlib.sha256(raw[pm[0]]).hexdigest() and mid == hashlib.sha256(raw[pm[0]]).hexdigest()[:12], m)
        # ---- 4. parity with the Python importer on the same export
        ing = os.path.join(td, 'ing'); os.makedirs(ing)
        ip = subprocess.run([sys.executable, os.path.join(HERE, 'ingest_polls.py'), exp, '--year', '3', '--subject', '11', '--data', a.data, '--media', os.path.join(ing, 'm'), '--out', os.path.join(ing, 'o')], capture_output=True, text=True, encoding='utf-8')
        check('ingest_polls.py runs on the same export', ip.returncode == 0, ip.stderr[-400:])
        pjs = json.load(open(__import__('glob').glob(os.path.join(ing, 'o', '11', '*.json'))[0], encoding='utf-8'))['polls']
        by_msg = {p['msg']: p for p in pjs}
        fp_page = [fp_parts(p['question'], p['options'])[2] for p in prop['polls']]
        check('page and Python give the same fingerprint for the two chosen questions', all(fp in [x.get('fingerprint') for x in pjs] for fp in fp_page), fp_page)
        check('duplicate inside one export: Python keeps the first occurrence and drops the second (as the page does)', 'message11' not in by_msg and by_msg.get('message10', {}).get('fingerprint') == fp_page[0], sorted(by_msg))
        seven = by_msg.get('message13', {})
        check('the 7-option poll exists in the export but is excluded on the page (more than 6 options)', seven.get('fingerprint') and len(seven.get('options', [])) == 7 and seven['fingerprint'] not in fp_page, seven.get('options'))
    print('\ntest_import: ' + ('FAILED' if fails else 'OK')); sys.exit(1 if fails else 0)

if __name__ == '__main__': main()
