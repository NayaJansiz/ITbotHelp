// jsdom smoke test of "send to GitHub from the page" (site/index.html) against a MOCKED GitHub API. Run by tools/test_send.py. By hand:
//   node tools/smoke_send.js <site-dir> <modules-dir with node_modules/jsdom> <picture.jpg>
// Real GitHub is NOT contacted: this proves the call sequence and error handling, not that GitHub accepts it.
const path = require('path'), fs = require('fs');
const root = path.resolve(process.argv[2]), mods = process.argv[3], pic = process.argv[4];
const { JSDOM, VirtualConsole } = require(path.resolve(mods, 'node_modules/jsdom'));
const html = fs.readFileSync(root + '/index.html', 'utf8').replace(/<link[^>]*googleapis[^>]*>/, '');
const errs = [], calls = [], otherHosts = []; let nblob = 0;
let mode = {};                                   // per scenario: forkExists, tokenBad, rate, forkPolls
const TOKEN = 'ghp_TESTTOKEN123';
function api(method, url, headers, body) {       // -> [status, json, headers]
  const p = url.replace('https://api.github.com', ''); calls.push({ method, p, body, auth: headers.Authorization });
  if (mode.tokenBad) return [401, { message: 'Bad credentials' }];
  if (mode.rate && p === '/user') return [403, { message: 'rate' }, { 'x-ratelimit-remaining': '0' }];
  if (p === '/user') return [200, { login: 'tester' }];
  if (p === '/repos/nadeembrijawy/IT-bot/git/ref/heads/main') return [200, { object: { sha: 'BASE1' } }];
  if (method === 'GET' && p === '/repos/tester/IT-bot') { if (mode.forkExists) return [200, {}]; if (mode.forkMade && --mode.forkPolls <= 0) return [200, {}]; return [404, { message: 'Not Found' }]; }
  if (p === '/repos/tester/IT-bot/merge-upstream') return [200, {}];
  if (p === '/repos/nadeembrijawy/IT-bot/forks') { mode.forkMade = true; return [202, {}]; }
  if (p === '/repos/tester/IT-bot/git/refs') return [201, {}];
  if (p === '/repos/tester/IT-bot/git/commits/BASE1') return [200, { tree: { sha: 'TREE0' } }];
  if (p === '/repos/tester/IT-bot/git/blobs') return [201, { sha: 'BLOB' + (++nblob) }];
  if (p === '/repos/tester/IT-bot/git/trees') return [201, { sha: 'TREE1' }];
  if (p === '/repos/tester/IT-bot/git/commits') return [201, { sha: 'COMMIT1' }];
  if (method === 'PATCH' && /\/git\/refs\/heads\//.test(p)) return [200, {}];
  if (p === '/repos/nadeembrijawy/IT-bot/pulls') return [201, { html_url: 'https://github.com/nadeembrijawy/IT-bot/pull/' + (calls.filter(c => c.p.endsWith('/pulls')).length + 40) }];
  return [500, { message: 'unmocked ' + method + ' ' + p }];
}
const vc = new VirtualConsole(); vc.on('jsdomError', e => errs.push(String(e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', url: 'http://localhost/', pretendToBeVisual: true, virtualConsole: vc, beforeParse(w) {
  w.fetch = (u, o) => {
    if (/^https:\/\/api\.github\.com/.test(u)) { const [st, j, h] = api((o || {}).method || 'GET', u, (o || {}).headers || {}, (o || {}).body ? JSON.parse(o.body) : null);
      return Promise.resolve({ ok: st < 300, status: st, headers: { get: k => (h || {})[k] || null }, text: () => Promise.resolve(j ? JSON.stringify(j) : '') }); }
    if (/^https?:/.test(u)) otherHosts.push(u);
    const f = path.join(root, decodeURIComponent(u)); return fs.existsSync(f) ? Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(fs.readFileSync(f, 'utf8')) }) : Promise.resolve({ ok: false, status: 404 });
  };
  w.TextEncoder = TextEncoder; Object.defineProperty(w, 'crypto', { value: require('crypto').webcrypto, configurable: true });
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {}; w.HTMLAnchorElement.prototype.click = function () {};
} });
const w = dom.window, d = w.document, $ = id => d.getElementById(id), sleep = ms => new Promise(r => setTimeout(r, ms));
let bad = 0; const ok = (n, c, x) => { console.log((c ? 'PASS  ' : 'FAIL  ') + n + (!c && x !== undefined ? '  ' + x : '')); if (!c) bad++; };
const rows = () => [].slice.call(d.querySelectorAll('#fRows > div'));
async function build(q) {                         // fill one question + picture in "existing" mode and build the ZIP (formOut)
  $('fRows').innerHTML = ''; w.eval('fRows.length = 0'); w.fAddRow(); const r = rows()[0];
  r.querySelector('.fq').value = q; ['أ', 'ب', 'ج', 'د'].forEach((o, i) => r.querySelectorAll('.fo')[i].value = o); r.querySelector('.fa').value = '1';
  Object.defineProperty(r.querySelector('.ff'), 'files', { value: [new w.File([fs.readFileSync(pic)], 'p.jpg', { type: 'image/jpeg' })], configurable: true });
  $('fZip').click(); await sleep(900);
}
async function send(m) { mode = m; calls.length = 0; $('ghToken').value = TOKEN; $('btnSend').click(); await sleep(700); }
(async () => {
  await sleep(300); w.pictureResizer = () => Promise.resolve(new Uint8Array(fs.readFileSync(pic))); w.ghSleep = () => Promise.resolve();
  w.eval("$('yearSel').value='3'; $('yearSel').onchange(); $('subjSel').value='11'; $('subjSel').onchange();"); await sleep(800);
  $('fMode').value = 'existing'; $('fMode').onchange(); $('ghUser').value = 'tester';
  const paths = () => calls.map(c => c.method + ' ' + c.p);
  // 0. nothing built yet
  $('ghToken').value = TOKEN; $('btnSend').click(); await sleep(300);
  ok('no files built -> Arabic message, no API call', /جهّز الملفات/.test($('sendReport').textContent) && calls.length === 0, $('sendReport').textContent);
  // 1. happy path, fork exists
  await build('سؤال اختبار الإرسال الأول؟'); const zipPaths = w.__lastZip.slice();
  await send({ forkExists: true });
  const url1 = ($('sendReport').querySelector('a') || {}).href, br1 = calls.find(c => c.p.endsWith('/git/refs') && c.method === 'POST');
  ok('happy path: PR link shown, token field cleared', /pull\/4\d/.test(url1 || '') && $('ghToken').value === '', $('sendReport').textContent);
  const seq = paths(); const order = ['GET /user', 'GET /repos/nadeembrijawy/IT-bot/git/ref/heads/main', 'GET /repos/tester/IT-bot', 'POST /repos/tester/IT-bot/merge-upstream', 'POST /repos/tester/IT-bot/git/refs'];
  ok('existing fork: user -> upstream sha -> fork check -> merge-upstream -> branch (no fork creation)', order.every((x, i) => seq[i] === x) && !seq.some(x => x.endsWith('/forks')), seq.join(' | '));
  ok('branch is submission/<yyyymmdd>-<hex> created from the upstream sha', /^refs\/heads\/submission\/\d{8}-[0-9a-f]{4}$/.test(br1.body.ref) && br1.body.sha === 'BASE1', JSON.stringify(br1.body));
  const blobs = calls.filter(c => c.p.endsWith('/git/blobs')), tree = calls.find(c => c.p.endsWith('/git/trees')), commit = calls.find(c => c.p.endsWith('/git/commits') && c.method === 'POST'), pr = calls.find(c => c.p.endsWith('/pulls'));
  ok('one blob per file (json = utf-8, picture = base64 of the exact bytes)', blobs.length === zipPaths.length && blobs.some(b => b.body.encoding === 'utf-8') && blobs.some(b => b.body.encoding === 'base64' && b.body.content === fs.readFileSync(pic).toString('base64')), blobs.map(b => b.body.encoding));
  ok('ONE commit with every file path of the ZIP, on top of the upstream sha', tree.body.base_tree === 'TREE0' && JSON.stringify(tree.body.tree.map(e => e.path).sort()) === JSON.stringify(zipPaths.slice().sort()) && commit.body.parents[0] === 'BASE1' && calls.filter(c => c.method === 'POST' && c.p.endsWith('/git/commits')).length === 1, JSON.stringify(tree.body.tree.map(e => e.path)));
  ok('PR goes to upstream main from tester:<branch> with a generated body listing the files', pr.body.head === 'tester:' + br1.body.ref.replace('refs/heads/', '') && pr.body.base === 'main' && zipPaths.every(p => pr.body.body.indexOf(p) >= 0), JSON.stringify(pr.body).slice(0, 300));
  ok('token only went to api.github.com, as a Bearer header', calls.every(c => c.auth === 'Bearer ' + TOKEN) && otherHosts.length === 0, otherHosts);
  // 2. second submission: new branch, new PR
  await build('سؤال اختبار الإرسال الثاني؟'); await send({ forkExists: true });
  const br2 = calls.find(c => c.p.endsWith('/git/refs') && c.method === 'POST');
  ok('second submission uses a NEW branch name', br2 && br2.body.ref !== br1.body.ref, [br1.body.ref, br2 && br2.body.ref]);
  // 3. no fork yet: created, then polled until ready
  await build('سؤال اختبار الـ Fork؟'); await send({ forkExists: false, forkPolls: 3 });
  const s3 = paths();
  ok('no fork: fork created, polled until ready, then branch + PR', s3.includes('POST /repos/nadeembrijawy/IT-bot/forks') && s3.filter(x => x === 'GET /repos/tester/IT-bot').length >= 4 && s3.includes('POST /repos/nadeembrijawy/IT-bot/pulls'), s3.join(' | '));
  // 4. bad token
  await build('سؤال اختبار التوكن؟'); await send({ tokenBad: true });
  ok('bad token: Arabic message, stops after the first call, token kept for retry, manual fallback mentioned', /التوكن غير صحيح/.test($('sendReport').textContent) && calls.length === 1 && $('ghToken').value === TOKEN && /الطريقة اليدوية/.test($('sendReport').textContent), $('sendReport').textContent);
  // 5. rate limit
  await send({ rate: true });
  ok('rate limit: Arabic message and stops', /حد طلبات/.test($('sendReport').textContent) && calls.length === 1, $('sendReport').textContent);
  // 6. token never stored
  let stored = ''; for (let i = 0; i < w.localStorage.length; i++) stored += w.localStorage.key(i) + '=' + w.localStorage.getItem(w.localStorage.key(i)) + ';';
  ok('token is not in localStorage or sessionStorage', stored.indexOf('ghp_') < 0 && w.sessionStorage.length === 0, stored);
  ok('the manual fork/upload/PR buttons still exist', !!$('btnFork') && !!$('btnUpload') && !!$('btnPr') && !!$('btnZip'));
  ok('no page error', errs.length === 0, errs.slice(0, 3));
  console.log(bad ? 'smoke_send FAILED' : 'smoke_send OK'); process.exit(bad ? 1 : 0);
})().catch(e => { console.log('CRASH', e.stack || e); process.exit(2); });
