#!/usr/bin/env python3
"""
sync_from_live.py - refresh data/ (and bot.db) of THIS repo from the LIVE bot's bot.db. Python 3.8+, no packages.

Why: students' merged submissions are applied inside the live repo (nadeembrijawy/IT-bot), so the live bot.db is the
truth. data/ here is what the student page and the packs are built from; if it is stale the page cannot show new
subjects or the current answers. This tool only READS the live file; it never writes to the live repo.

  python tools/sync_from_live.py --live ../IT-bot/bot.db                      # a local file
  python tools/sync_from_live.py --live https://raw.githubusercontent.com/nadeembrijawy/IT-bot/main/bot.db
  python tools/sync_from_live.py --live <...> --dry-run                       # report only, write nothing
  options: --data data  --bot-db bot.db (copy of the live file kept next to data/; --no-copy to skip)  --force

Safety: it stops (exit 1) when the live db has FEWER subjects or questions than data/ (a lost row is never "synced
away") unless --force. It touches only data/schema.sql, data/subjects.json, data/questions/subject-<id>.json and the
bot.db copy; data/media.json, aliases.json and provenance/ are left alone. At the end it runs the same lossless check
as `bot_db_tool.py verify` and fails if the result does not match the live file.
"""
import argparse, glob, json, os, shutil, sqlite3, sys, tempfile, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bot_db_tool as B

def fetch(src, td):
    if src.startswith(('http://', 'https://')):
        dst = os.path.join(td, 'live.db')
        with urllib.request.urlopen(src, timeout=60) as r, open(dst, 'wb') as f: shutil.copyfileobj(r, f)
        return dst
    if not os.path.isfile(src): sys.exit(f'not found: {src}')
    return src

def sanity(path):
    try:
        c = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
        ok = c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        names = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        ns = c.execute('SELECT COUNT(*) FROM subjects').fetchone()[0]; nq = c.execute('SELECT COUNT(*) FROM questions').fetchone()[0]; c.close()
    except Exception as e: sys.exit(f'{path} is not a usable bot.db: {e}')
    if not ok or not {'subjects', 'questions'} <= names or not ns or not nq: sys.exit(f'{path} is not a usable bot.db (integrity/tables/rows)')
    return ns, nq

def current(data):
    if not os.path.isfile(os.path.join(data, 'subjects.json')): return {}, {}
    _, subs, qs = B.load(data)
    return {s['id']: s for s in subs}, {q['key']: q for q in qs}

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--live', required=True); ap.add_argument('--data', default='data'); ap.add_argument('--bot-db', default='bot.db')
    ap.add_argument('--no-copy', action='store_true'); ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        live = fetch(a.live, td); ns, nq = sanity(live)
        new = os.path.join(td, 'new'); B.export(live, new)
        _, old_q = current(a.data); old_s, _ = current(a.data)
        _, nsubs, nqs = B.load(new); new_s = {s['id']: s for s in nsubs}; new_q = {q['key']: q for q in nqs}
        lost_s = sorted(set(old_s) - set(new_s)); lost_q = sorted(set(old_q) - set(new_q))
        added_s = sorted(set(new_s) - set(old_s)); added_q = sorted(set(new_q) - set(old_q))
        changed = {}
        for k in set(old_q) & set(new_q):
            for c in new_q[k]:
                if c != 'id' and new_q[k].get(c) != old_q[k].get(c): changed.setdefault(c, []).append(k)
        print(f'live: {ns} subjects, {nq} questions | data/ now: {len(old_s)} subjects, {len(old_q)} questions')
        print(f'subjects added {len(added_s)}, lost {len(lost_s)} | questions added {len(added_q)}, lost {len(lost_q)}')
        for c, ks in sorted(changed.items()): print(f'  changed {c}: {len(ks)} questions (e.g. {", ".join(sorted(ks)[:4])})')
        if (lost_s or lost_q) and not a.force:
            print(f'STOP: the live db lacks {len(lost_s)} subject(s) / {len(lost_q)} question(s) that data/ has (e.g. {(lost_q or lost_s)[:5]}). Check the source; use --force only if that is intended.'); sys.exit(1)
        if a.dry_run: print('dry run: nothing written'); return
        os.makedirs(a.data, exist_ok=True); os.makedirs(os.path.join(a.data, 'questions'), exist_ok=True)
        for f in glob.glob(os.path.join(a.data, 'questions', 'subject-*.json')): os.remove(f)    # a subject removed live must not linger
        for f in ('schema.sql', 'subjects.json'): shutil.copy2(os.path.join(new, f), os.path.join(a.data, f))
        for f in glob.glob(os.path.join(new, 'questions', 'subject-*.json')): shutil.copy2(f, os.path.join(a.data, 'questions', os.path.basename(f)))
        if not a.no_copy: shutil.copy2(live, a.bot_db)
        B.verify(live, a.data)
        print('synced' + ('' if a.no_copy else f' (copy of the live db: {a.bot_db})'))

if __name__ == '__main__': main()
