#!/usr/bin/env python3
"""
apply_pending.py - the SINGLE WRITER of data/ (Part 2C/3). Python 3.8+, no packages.

Students may ADD new files and revise previously applied intake/reply files in a pull request:
  intake/<subject>/<date>-<sha8>.json      polls from a Telegram export (tools/ingest_polls.py)
  replies/<subject>/<pack>-<sha8>.jsonl    Claude's answers after the student's review (+ <pack>-<sha8>.summary.md)
  proposals/<date>-<sha8>.json             a NEW subject with its questions (kind "new-subject", from the site page)
  sources/ , media/                        lecture text, figure pages and pictures (content-hash names)
This tool applies every new or changed intake/reply file, ONE AT A TIME, in the order the files were
added to git (fallback: path), with the same machine checks as merge_answers.py, and writes a report.

  python tools/apply_pending.py --data data --lectures ../lecture-site-engine            # dry run: report only, nothing written
  python tools/apply_pending.py --data data --lectures ../lecture-site-engine --apply --report report.md

What it does per file
  intake : media entries are merged into data/media.json (the file must exist under media/ and match its sha256);
           poll 'update'  -> question/options changed, correct_index re-mapped by option TEXT (done by ingest_polls),
                             hide_for_review -> answer cleared + needs_review=1 (re-solved by the pack workflow);
           poll 'new'     -> new row with key f:<hash12> (unsolved, hidden); a fingerprint that already exists under another
                             key is recorded in data/aliases.json instead of creating a duplicate;
           'unchanged'    -> nothing. Existing pictures are never replaced; rows absent from an export are never deleted.
           Proposed pictures (proposed_media) are only proposals and change nothing here.
  replies: merge_answers.py validates each answer; after an owner-approved merged PR, all reply files are replayed chronologically and each newer valid answer replaces the previous one. NOT-FOUND is a no-op; then
           picture bindings the student CONFIRMED (reply field `img`, `img_edited`) are written to data/media.json used_by.
A proposal: the subject id is assigned here (max id + 1), never by the student. A subject with the same
  (year, semester, normalised name) as an existing one is the SAME subject (no duplicate). Questions are added
  unsolved and hidden (key f:<fingerprint12>); a student answer is kept with needs_review=1 and stays hidden
  until the owner decides. Mapping: data/subjects-applied.json. Picture references are checked here; binding
  comes later.
Exit code 1 = structural ERROR (missing or altered picture, unknown subject, merge failure).
The report also lists NEEDS DECISION items (conflicts, STUDENT edits, FIGURE answers, rejected lines): approvers decide, no error.
"""
import argparse, collections, hashlib, json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from lecturelib import load_subject, save_subject, fp_parts, strip_num, flatn, picture_problems
from merge_answers import parse_reply

TRACKS = {'ai', 'networks', 'shared', 'software'}                    # the values used in data/subjects.json
PROPOSAL_RE = re.compile(r'proposals/\d{4}-\d{2}-\d{2}-[0-9a-f]{8}\.json')

def sha_file(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
def jload(p, default):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else default
def jsave(p, obj):
    json.dump(obj, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)

def git_last_changed_time(root, rel):
    """Commit time on main's first-parent history when this reply file last changed."""
    try:
        r = subprocess.run(['git', '-C', root, 'log', '-1', '--first-parent', '--format=%ct', '--', rel], capture_output=True, text=True)
        value = r.stdout.strip()
        return int(value) if value.isdigit() else None
    except Exception:
        return None

def find_pending(root, applied, replay_replies=False):
    """-> (pending [(rel path, sha)], errors). Changed intake and answer files are reprocessed as revisions."""
    files = []
    for kind, pats in (('intake', ('.json',)), ('replies', ('.jsonl', '.txt'))):
        base = os.path.join(root, kind)
        if not os.path.isdir(base): continue
        for sdir in sorted(os.listdir(base)):
            d = os.path.join(base, sdir)
            if not os.path.isdir(d) or not sdir.isdigit(): continue
            for fn in sorted(os.listdir(d)):
                if fn.endswith(pats): files.append(f'{kind}/{sdir}/{fn}')
    pdir = os.path.join(root, 'proposals')
    if os.path.isdir(pdir):
        for fn in sorted(os.listdir(pdir)):
            if PROPOSAL_RE.fullmatch(f'proposals/{fn}'): files.append(f'proposals/{fn}')
    if replay_replies:
        # Historical reply files may also be nested one level too deep from old uploads.
        # Re-scan replies recursively only during an owner-approved replay.
        replies_root = os.path.join(root, 'replies')
        for current, dirs, names in os.walk(replies_root):
            dirs.sort()
            for fn in sorted(names):
                if fn.endswith(('.jsonl', '.txt')):
                    rel = os.path.relpath(os.path.join(current, fn), root).replace(os.sep, '/')
                    if rel not in files: files.append(rel)
        # Legacy uploads that were merged into the repository root before the path guard was fixed.
        # They are considered only during an owner-approved historical replay.
        for fn in sorted(os.listdir(root)):
            if re.fullmatch(r'quick-[0-9a-f]{8}\.jsonl', fn): files.append(fn)
    pend, errs = [], []
    for rel in files:
        h = sha_file(os.path.join(root, rel))
        if rel in applied:
            if replay_replies and (rel.startswith('replies/') or re.fullmatch(r'quick-[0-9a-f]{8}\.jsonl', rel)):
                pend.append((rel, h))
            elif applied[rel] != h:
                # Reprocess a revised intake or answer file. Intake poll actions
                # are idempotent: unchanged rows do nothing, updates target stable
                # question keys, and new questions are deduplicated by fingerprint.
                # Replies are revalidated by merge_answers; the PR still requires review.
                if rel.startswith(('intake/', 'replies/', 'proposals/')):
                    pend.append((rel, h))
                else:
                    errs.append(f'{rel}: this already-applied file type cannot be edited')
        else: pend.append((rel, h))
    # The latest main-branch change time makes the newest submitted file win.
    # Files changed in the same merge commit have no intrinsic ordering; path is a stable tie-break.
    pend.sort(key=lambda x: (git_last_changed_time(root, x[0]) or 0, x[0]))
    return pend, errs

class Ctx:
    def __init__(self, a, work):
        self.a, self.work = a, work
        self.media = jload(os.path.join(work, 'media.json'), {})
        self.aliases = jload(os.path.join(work, 'aliases.json'), {})
        self.subs = {s['id']: s for s in json.load(open(os.path.join(work, 'subjects.json'), encoding='utf-8'))}
        self.next_id = 1 + max([r['id'] for f in os.listdir(os.path.join(work, 'questions')) for r in json.load(open(os.path.join(work, 'questions', f), encoding='utf-8'))] or [0])
        self.errors, self.decide, self.lines = [], [], []
        self.skipped = set()
        self.prop_map = jload(os.path.join(work, 'subjects-applied.json'), {})   # proposal path -> {'subject_id': n}
        self.subs_changed = False
    def rows(self, sid): return load_subject(self.work, sid)

def apply_intake(ctx, rel, root):
    j = json.load(open(os.path.join(root, rel), encoding='utf-8')); sid = int(j['subject']); c = collections.Counter()
    if sid not in ctx.subs: ctx.errors.append(f'{rel}: unknown subject {sid}'); return
    if int(os.path.basename(os.path.dirname(rel))) != sid: ctx.errors.append(f'{rel}: file is in folder {os.path.dirname(rel)} but says subject {sid}'); return
    for mid, m in (j.get('media') or {}).items():             # pictures first: a missing/altered/wrong-type picture rejects the whole file
        probs = picture_problems(os.path.join(root, m['file']), None, m.get('sha256'))
        if probs: ctx.errors.append(f'{rel}: picture {m["file"]} {probs[0]}'); return
    for mid, m in (j.get('media') or {}).items():
        e = ctx.media.setdefault(mid, {'file': m['file'], 'sha256': m['sha256'], 'original_names': [], 'caption': '', 'used_by': []})
        e['original_names'] = sorted(set(e.get('original_names', [])) | set(m.get('original_names', [])))
        if m.get('caption') and not e.get('caption'): e['caption'] = m['caption']
        c['pictures'] += 1
    rows = ctx.rows(sid); byk = {r['key']: r for r in rows}; byfp = {fp_parts(r['question'], r['options'])[2]: r for r in rows}; bindings = []
    for p in j.get('polls', []):
        act, key = p.get('action'), p.get('key')
        if act == 'unchanged': c['unchanged'] += 1; continue
        if act == 'update':
            r = byk.get(key)
            if r is None: ctx.errors.append(f'{rel}: update for unknown key {key}'); continue
            old_q = r['question']; num = re.match(r'^\s*\d+\s*[-_ـ.)\]:]+\s*', old_q)
            new_q = (num.group(0) if num else '') + p['question']
            if new_q != old_q: r['question'] = new_q
            if p['options'] != r['options']:
                was_solved = r['correct_index'] is not None
                r['options'] = p['options']; r['correct_index'] = p.get('correct_index')
                if was_solved and r['correct_index'] is None:         # the old correct option text no longer exists
                    r['needs_review'] = 1; r['excluded'] = 1
                    ctx.decide.append(f'{key}: options changed and the old correct option no longer exists -> answer cleared, hidden until re-solved')
            c['update'] += 1
        elif act == 'new':
            fp = p['fingerprint']; hit = byfp.get(fp)
            if hit is not None or key in byk:
                keys = sorted(set(ctx.aliases.get(fp, [])) | {key} | ({hit['key']} if hit else set()))
                if len(keys) > 1: ctx.aliases[fp] = keys
                c['alias (already known)'] += 1; continue
            row = {'id': ctx.next_id, 'key': key, 'subject_id': sid, 'question': p['question'], 'options': p['options'], 'correct_index': None,
                   'explanation': None, 'needs_review': 0, 'answer_source': 0, 'image': None, 'long_question': 0, 'excluded': 1, 'pre_text': None}
            if 'answer' in p and isinstance(p['answer'], int) and not isinstance(p['answer'], bool) and 0 <= p['answer'] < len(p['options']):
                row['correct_index'] = p['answer']; row['needs_review'] = 1; c['student answer (held)'] += 1
                ctx.decide.append(f'{rel}: question {p["question"][:60]!r} has a student answer; hidden until the owner decides')
            if p.get('image') in (j.get('media') or {}): bindings.append((p['image'], key, row))
            ctx.next_id += 1; rows.append(row); byk[key] = row; byfp[fp] = row; c['new'] += 1
        else: ctx.errors.append(f'{rel}: poll with unknown action {act!r}')
    save_subject(ctx.work, sid, rows)
    for mid, qkey, row in bindings:                              # a picture is attached only to a question WITHOUT one
        has_one = bool(row.get('image')) or any(qkey in m.get('used_by', []) for m in ctx.media.values())
        if has_one: ctx.decide.append(f'{rel}: question {qkey} already has a picture; picture {mid} is NOT attached (owner decision)'); continue
        ctx.media[mid]['used_by'] = sorted(set(ctx.media[mid]['used_by']) | {qkey}); c['picture attached'] += 1
    ctx.lines.append(f'- `{rel}`: ' + ', '.join(f'{k} {v}' for k, v in c.items()))

def apply_proposal(ctx, rel, root):
    """A student's NEW subject. Everything is validated first; nothing changes unless the whole file is valid."""
    errs = []
    try:
        j = json.load(open(os.path.join(root, rel), encoding='utf-8'))
    except Exception as e:
        ctx.errors.append(f'{rel}: not valid JSON ({e})'); return
    if j.get('kind') != 'new-subject': errs.append('kind must be "new-subject"')
    s = j.get('subject') if isinstance(j.get('subject'), dict) else {}
    year, sem, track = s.get('year'), s.get('semester'), s.get('track')
    name = s.get('name').strip() if isinstance(s.get('name'), str) else ''
    if not (isinstance(year, int) and not isinstance(year, bool) and 1 <= year <= 5): errs.append('year must be a number from 1 to 5')
    if not (isinstance(sem, int) and not isinstance(sem, bool) and sem in (1, 2)): errs.append('semester must be 1 or 2')
    if not name or len(name) > 80 or '\n' in name: errs.append('subject name must be 1 to 80 characters on one line')
    if track not in TRACKS: errs.append(f'track must be one of {sorted(TRACKS)}')
    polls = j.get('polls') if isinstance(j.get('polls'), list) else []
    if not polls: errs.append('a new subject needs at least one question')
    media = j.get('media') if isinstance(j.get('media'), dict) else {}
    for mid, m in media.items():                                   # pictures: content-named, real image, size and type limits, sha256
        if not m.get('file'): errs.append(f'picture {mid}: no file given'); continue
        errs += [f'picture {mid} ({m["file"]}) {x}' for x in picture_problems(os.path.join(root, m['file']), mid, m.get('sha256'))]
    for i, p in enumerate(polls, 1):
        q = (p.get('question') or '').strip() if isinstance(p.get('question'), str) else ''
        opts = p.get('options')
        if not q: errs.append(f'question {i}: empty'); continue
        if not (isinstance(opts, list) and 2 <= len(opts) <= 6 and all(isinstance(o, str) and o.strip() for o in opts)):
            errs.append(f'question {i}: needs 2 to 6 non-empty options'); continue
        if len({flatn(o) for o in opts}) != len(opts): errs.append(f'question {i}: two options are the same'); continue
        if 'answer' in p and not (isinstance(p['answer'], int) and not isinstance(p['answer'], bool) and 0 <= p['answer'] < len(opts)):
            errs.append(f'question {i}: answer must be the index of one option'); continue
        if p.get('image') is not None and p.get('image') not in media:
            errs.append(f'question {i}: picture {p.get("image")} is not in this file')
    if errs:
        ctx.errors += [f'{rel}: {e}' for e in errs]; return

    # subject: same proposal again -> the subject it created; same name/year/semester -> that subject; else a new id
    prev = ctx.prop_map.get(rel)
    created = False
    if prev:
        sid = prev['subject_id']
        if sid not in ctx.subs: ctx.errors.append(f'{rel}: its subject {sid} is missing from data/'); return
        if (ctx.subs[sid]['year'], ctx.subs[sid]['semester'], flatn(ctx.subs[sid]['name'])) != (year, sem, flatn(name)):
            ctx.errors.append(f'{rel}: the subject changed after it was applied (owner decision)'); return
    else:
        dup = sorted(k for k, r in ctx.subs.items() if (r['year'], r['semester'], flatn(r['name'])) == (year, sem, flatn(name)))
        if dup:
            sid = dup[0]; ctx.decide.append(f'{rel}: subject already exists as {sid} ("{ctx.subs[sid]["name"]}"); its questions are added there')
        else:
            sid = max(ctx.subs) + 1 if ctx.subs else 1
            ctx.subs[sid] = {'id': sid, 'year': year, 'semester': sem, 'name': name, 'track': track}
            ctx.subs_changed = True; created = True
            save_subject(ctx.work, sid, [])

    rows = ctx.rows(sid); byk = {r['key']: r for r in rows}; byfp = {fp_parts(r['question'], r['options'])[2]: r for r in rows}
    c = collections.Counter(); bindings = []                     # (picture id, question key, row) the student asked for on purpose
    for p in polls:
        q = p['question'].strip(); opts = [o.strip() for o in p['options']]
        fp = fp_parts(q, opts)[2]; key = 'f:' + fp[:12]
        if fp in byfp or key in byk:
            c['already known'] += 1
            hit = byfp.get(fp) or byk.get(key)
            if p.get('image') is not None: bindings.append((p['image'], hit['key'], hit))
            continue
        row = {'id': ctx.next_id, 'key': key, 'subject_id': sid, 'question': q, 'options': opts, 'correct_index': None,
               'explanation': None, 'needs_review': 0, 'answer_source': 0, 'image': None, 'long_question': 0, 'excluded': 1, 'pre_text': None}
        if 'answer' in p:                                          # a student's answer: held for the owner, never shown yet
            row['correct_index'] = p['answer']; row['needs_review'] = 1
            c['student answer (held for owner)'] += 1
            ctx.decide.append(f'{rel}: question "{q[:60]}" has a student answer; hidden until the owner decides')
        if p.get('image') is not None: bindings.append((p['image'], key, row))
        ctx.next_id += 1; rows.append(row); byk[key] = row; byfp[fp] = row; c['new question'] += 1
    save_subject(ctx.work, sid, rows)
    ctx.prop_map[rel] = {'subject_id': sid}
    if media:
        for mid, m in media.items():
            e = ctx.media.setdefault(mid, {'file': m['file'], 'sha256': m['sha256'], 'original_names': [], 'caption': '', 'used_by': []})
            e['original_names'] = sorted(set(e.get('original_names', [])) | set(m.get('original_names', [])))
            if m.get('caption') and not e.get('caption'): e['caption'] = m['caption']
            c['pictures'] += 1
    for mid, qkey, row in bindings:                              # a picture is attached only to a question WITHOUT one
        if qkey in ctx.media[mid]['used_by']: c['picture already attached'] += 1; continue
        has_one = bool(row.get('image')) or any(qkey in m.get('used_by', []) for m in ctx.media.values())
        if has_one:
            ctx.decide.append(f'{rel}: question {qkey} already has a picture; picture {mid} is NOT attached (owner decision)')
            c['picture not attached (question has one)'] += 1; continue
        ctx.media[mid]['used_by'] = sorted(set(ctx.media[mid]['used_by']) | {qkey}); c['picture attached'] += 1
    ctx.lines.append(f'- `{rel}`: subject {sid} ({"created" if created else "existing"}), ' + ', '.join(f'{k} {v}' for k, v in c.items()))

def resolve_reply_subject(ctx, rel, root):
    if rel.startswith('replies/'):
        parts = rel.split('/')
        return int(parts[1]) if len(parts) >= 3 and parts[1].isdigit() else None
    # A legacy root-level quick file has no subject folder. Prefer its summary metadata,
    # then accept only a unique subject containing every question key in the file.
    if not re.fullmatch(r'quick-[0-9a-f]{8}\.jsonl', rel): return None
    path = os.path.join(root, rel)
    items, _ = parse_reply(path)
    keys = {str(it.get('id')) for it in items if it.get('id')}
    if not keys: return None
    summary = os.path.splitext(path)[0] + '.summary.md'
    if os.path.isfile(summary):
        body = open(summary, encoding='utf-8', errors='ignore').read()
        m = re.search(r'المادة\s*:\s*.*?\((\d+)\)', body)
        if m:
            sid = int(m.group(1))
            if sid in ctx.subs and keys.issubset({r['key'] for r in ctx.rows(sid)}): return sid
    matches = [sid for sid in ctx.subs if keys.issubset({r['key'] for r in ctx.rows(sid)})]
    return matches[0] if len(matches) == 1 else None

def apply_reply(ctx, rel, root):
    sid = resolve_reply_subject(ctx, rel, root); a = ctx.a
    if sid is None:
        ctx.decide.append(f'{rel}: legacy root-level reply subject could not be resolved uniquely -> skipped for owner decision')
        ctx.skipped.add(rel)
        return
    if sid not in ctx.subs: ctx.errors.append(f'{rel}: unknown subject {sid}'); return
    with tempfile.TemporaryDirectory() as td:
        d = os.path.join(td, 'replies', str(sid)); os.makedirs(d); shutil.copy(os.path.join(root, rel), d)
        cmd = [sys.executable, os.path.join(HERE, 'merge_answers.py'), '--data', ctx.work, '--replies', os.path.join(td, 'replies'), '--root', root,
               '--sources', os.path.join(root, 'sources'), '--apply']
        if a.approved_answer_overwrites: cmd += ['--approved-answer-overwrites']
        if a.lectures: cmd += ['--lectures', a.lectures]
        if a.packs and os.path.isdir(a.packs): cmd += ['--packs', a.packs]
        if a.config: cmd += ['--config', a.config]
        r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0: ctx.errors.append(f'{rel}: merge_answers failed: {(r.stdout + r.stderr)[-400:]}'); return
    out = [l for l in r.stdout.split('\n') if l.strip() and 'dry run' not in l]
    ctx.lines.append(f'- `{rel}`'); ctx.lines += ['  ' + l for l in out]
    for l in out:                                                    # items that need a human decision
        if re.search(r'CONFLICT|LECTURE_PARAPHRASE|NEEDS SOURCE DETAILS|STUDENT edit|FIGURE|picture binding|lecture packs disagree|NO REPLY|unreadable|quote not found|letter .* outside', l): ctx.decide.append(f'{rel}: {l.strip()}')
    # picture bindings the student confirmed on the review screen
    items, _ = parse_reply(os.path.join(root, rel)); rows = {r['key'] for r in ctx.rows(sid)}; nb = 0
    for it in items:
        k = it.get('id')
        if k not in rows or ('img' not in it and not it.get('img_edited')): continue
        img = it.get('img')
        if img:
            if img not in ctx.media: ctx.errors.append(f'{rel}: {k} binds unknown picture id {img}'); continue
            if k not in ctx.media[img]['used_by']: ctx.media[img]['used_by'] = sorted(ctx.media[img]['used_by'] + [k]); nb += 1
        elif it.get('img_edited'):                                   # student removed a binding that existed
            for m in ctx.media.values():
                if k in m.get('used_by', []): m['used_by'] = [x for x in m['used_by'] if x != k]; nb += 1
    if nb: ctx.lines.append(f'  picture bindings changed: {nb}')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--data', default='data'); ap.add_argument('--root', default='.', help='repo root (intake/, replies/, media/, sources/)')
    ap.add_argument('--lectures'); ap.add_argument('--packs', default=os.path.join('site', 'packs'))
    ap.add_argument('--config', default=os.path.join(HERE, '..', 'config', 'subjects.json'))
    ap.add_argument('--apply', action='store_true', help='write data/ (default: dry run, report only)')
    ap.add_argument('--approved-answer-overwrites', '--approved-lecture-overwrites', dest='approved_answer_overwrites', action='store_true',
                    help='After a reviewed PR is merged, replay every reply file chronologically; each newer valid answer may replace the stored answer. NOT-FOUND never changes stored answers.')
    ap.add_argument('--report', help='write the Markdown report here')
    ap.add_argument('--only', help='apply only this one pending file (relative path)')
    a = ap.parse_args()
    root = a.root; applied = jload(os.path.join(a.data, 'applied.json'), {})
    pend, errs = find_pending(root, applied, replay_replies=a.approved_answer_overwrites)
    if a.only: pend = [p for p in pend if p[0] == a.only]
    with tempfile.TemporaryDirectory() as td:
        work = os.path.join(td, 'data'); shutil.copytree(a.data, work)       # all changes happen on a copy
        ctx = Ctx(a, work); ctx.errors += errs; done = {}
        if a.approved_answer_overwrites:
            ctx.lines.append('Approved replay: all existing reply files are reprocessed chronologically; NOT-FOUND entries do not change stored answers.')
        for rel, h in pend:
            n_err = len(ctx.errors)
            try:
                (apply_intake if rel.startswith('intake/') else apply_proposal if rel.startswith('proposals/') else apply_reply)(ctx, rel, root)
            except Exception as e:                                          # a broken file must not stop the others
                ctx.errors.append(f'{rel}: could not be processed ({type(e).__name__}: {e})')
            if len(ctx.errors) != n_err:
                ctx.lines.append(f'  !! `{rel}` NOT applied (see errors)')
            elif rel in ctx.skipped:
                ctx.lines.append(f'  !! `{rel}` SKIPPED (see owner decision)')
            else: done[rel] = h
        # note replies without their summary file (approvers rely on it)
        for rel in done:
            is_reply_file = rel.startswith('replies/') or bool(re.fullmatch(r'quick-[0-9a-f]{8}\.jsonl', rel))
            if is_reply_file and not os.path.exists(os.path.join(root, os.path.splitext(rel)[0] + '.summary.md')):
                ctx.decide.append(f'{rel}: no .summary.md next to the reply file')
        md = ['# Pending changes report', '', f'- files pending: {len(pend)} | applied: {len(done)} | errors: {len(ctx.errors)} | needs decision: {len(ctx.decide)}', '']
        md += ['## ERRORS (block the merge)'] + (['- ' + e for e in ctx.errors] or ['none']) + ['', '## NEEDS DECISION (approvers)'] + (['- ' + d for d in ctx.decide] or ['none']) + ['', '## Applied files'] + (ctx.lines or ['nothing pending'])
        report = '\n'.join(md) + '\n'; print(report)
        if a.report: open(a.report, 'w', encoding='utf-8').write(report)
        if a.apply and done:
            jsave(os.path.join(work, 'media.json'), ctx.media)
            if ctx.aliases: jsave(os.path.join(work, 'aliases.json'), ctx.aliases)
            if ctx.subs_changed: jsave(os.path.join(work, 'subjects.json'), sorted(ctx.subs.values(), key=lambda r: r['id']))
            if ctx.prop_map: jsave(os.path.join(work, 'subjects-applied.json'), ctx.prop_map)
            applied.update(done); jsave(os.path.join(work, 'applied.json'), applied)
            for dp, _, fns in os.walk(work):                              # copy the result back
                for fn in fns:
                    dst = os.path.join(a.data, os.path.relpath(os.path.join(dp, fn), work)); os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(os.path.join(dp, fn), dst)
            print(f'data/ updated: {len(done)} file(s) recorded in data/applied.json')
        elif not a.apply: print('(dry run: nothing written. Add --apply to write data/.)')
    sys.exit(1 if ctx.errors else 0)

if __name__ == '__main__': main()
