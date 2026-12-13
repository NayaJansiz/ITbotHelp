#!/usr/bin/env python3
"""
check_pr_paths.py - the ONE guard for STUDENT pull requests. A student PR may only ADD these files:
  intake/<subject>/<name>.json             poll exports (tools/ingest_polls.py)
  replies/<subject>/<name>.jsonl|.summary.md  Claude's answers after review
  sources/<subject>/<name>.md              lecture text (figs/ images allowed)
  inbox/<subject>/<name>.pdf               uploaded PDFs
  proposals/<yyyy-mm-dd>-<sha8>.json       a new subject with its questions (site page)
  media/<sha12>.<ext>                      pictures, named by content hash
  python tools/check_pr_paths.py --base origin/main [--head HEAD]
Allowed exception: sources/manifest.json may be modified. Deleting or modifying any other existing file is a violation.
Run it with the current folder inside the git repository (it uses `git rev-parse --show-toplevel`).
"""
import argparse, os, re, subprocess, sys

# Same shapes as the live repo's student-submissions guard (B6), so the two agree.
ALLOWED_ADD_RE = (
    re.compile(r'intake/\d+/[^/]+\.json', re.I),
    re.compile(r'replies/\d+/[^/]+\.(jsonl|summary\.md)', re.I),
    re.compile(r'sources/\d+/[^/]+\.md', re.I),
    re.compile(r'sources/\d+/figs/[^/]+\.(jpg|jpeg|png)', re.I),
    re.compile(r'inbox/\d+/[^/]+\.pdf', re.I),
    re.compile(r'proposals/\d{4}-\d{2}-\d{2}-[0-9a-f]{8}\.json'),
    re.compile(r'media/[0-9a-f]{12}\.[a-z0-9]+'),          # the picture TYPE is checked in apply_pending (B3)
)
ALLOWED_MODIFY = ('sources/manifest.json',)

def allowed(status, rel):
    """True if this change is one a student PR may make."""
    if status == 'A':
        return any(p.fullmatch(rel) for p in ALLOWED_ADD_RE)
    if status == 'M':
        return rel in ALLOWED_MODIFY
    return False

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True)
    ap.add_argument('--head', default='HEAD')
    a = ap.parse_args()

    top = subprocess.run(['git', 'rev-parse', '--show-toplevel'], capture_output=True, text=True)
    if top.returncode:
        sys.exit('git rev-parse failed: ' + top.stderr[-300:])
    repo_root = top.stdout.strip()

    # In ITbotHelp the app is a subfolder; in standalone tests the app is the repo root.
    app_prefix = 'IT-bot-guide-v2/' if os.path.isdir(os.path.join(repo_root, 'IT-bot-guide-v2')) else ''
    r = subprocess.run(
        ['git', 'diff', '--name-status', '--no-renames', f'{a.base}...{a.head}'],
        cwd=repo_root, capture_output=True, text=True
    )
    if r.returncode:
        sys.exit('git diff failed: ' + r.stderr[-300:])

    bad = []
    for ln in r.stdout.splitlines():
        if not ln.strip():
            continue
        fields = ln.split('\t', 1)
        if len(fields) != 2:
            bad.append('unparseable git diff line: ' + ln)
            continue
        st, path = fields
        if app_prefix:
            if not path.startswith(app_prefix):
                bad.append(f'{st}  {path} (outside {app_prefix})')
                continue
            rel = path[len(app_prefix):]
        else:
            rel = path
        if not allowed(st, rel):
            bad.append(f'{st}  {path}')

    if bad:
        print('This pull request touches files a student PR may not touch (only NEW files of the allowed shapes; plus sources/manifest.json):')
        print('\n'.join('  ' + item for item in bad))
        sys.exit(1)
    print('OK: only new files of the allowed shapes (and sources/manifest.json)')

if __name__ == '__main__':
    main()
