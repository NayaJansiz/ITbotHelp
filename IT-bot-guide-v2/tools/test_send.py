#!/usr/bin/env python3
"""
test_send.py - B5: "send to GitHub from the page" against a MOCKED GitHub API (tools/smoke_send.js, jsdom).
  python tools/test_send.py --data data --lectures ../lectures-repo --node-modules ../nm
Real GitHub is not contacted. Passing here does NOT prove GitHub accepts the calls: the owner's trial PR is still needed.
"""
import argparse, glob, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
ap = argparse.ArgumentParser(); ap.add_argument('--data', default='data'); ap.add_argument('--lectures', required=True); ap.add_argument('--node-modules', required=True); a = ap.parse_args()
td = tempfile.mkdtemp(prefix='send-test-'); site = os.path.join(td, 'site'); os.makedirs(site); shutil.copy(os.path.join(ROOT, 'site', 'index.html'), site)
b = subprocess.run([sys.executable, os.path.join(HERE, 'build_site.py'), '--data', a.data, '--lectures', a.lectures, '--subject', '11', '--out', os.path.join(site, 'packs')], capture_output=True, text=True, encoding='utf-8')
if b.returncode: sys.exit('build_site failed: ' + b.stdout + b.stderr)
pic = sorted(glob.glob(os.path.join(ROOT, 'tests', 'fixtures', 'media', '*.jpg')))[0]
r = subprocess.run(['node', os.path.join(HERE, 'smoke_send.js'), site, a.node_modules, pic], capture_output=True, text=True, encoding='utf-8')
print(r.stdout.rstrip()); print(r.stderr[-400:]); print('\ntest_send ' + ('FAILED' if r.returncode else 'OK')); sys.exit(r.returncode)
