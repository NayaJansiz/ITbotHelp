// jsdom smoke test of the manual proposal form (site/index.html, card "اقترح أسئلة يدوياً"). Run by tools/test_forms.py. By hand:
//   node tools/smoke_forms.js <site-dir> <modules-dir with node_modules/jsdom> <picture.jpg> <out-dir>
// The browser canvas does not exist in jsdom: pictureResizer is replaced by one that returns the fixture bytes (resize itself is untested here).
const path = require('path'), fs = require('fs');
const root = path.resolve(process.argv[2]), mods = process.argv[3], pic = process.argv[4], out = process.argv[5];
const { JSDOM, VirtualConsole } = require(path.resolve(mods, 'node_modules/jsdom'));
const html = fs.readFileSync(root + '/index.html', 'utf8').replace(/<link[^>]*googleapis[^>]*>/, '');
const errs = [], saved = [], blobs = new Map(); let nblob = 0;
class FakeBlob { constructor(p, o) { this.buf = Buffer.concat(p.map(x => Buffer.from(x))); this.type = (o || {}).type; } }
const vc = new VirtualConsole(); vc.on('jsdomError', e => errs.push(String(e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', url: 'http://localhost/', pretendToBeVisual: true, virtualConsole: vc, beforeParse(w) {
  w.fetch = (u) => { const f = path.join(root, decodeURIComponent(u)); return fs.existsSync(f) ? Promise.resolve({ ok: true, status: 200, text: () => Promise.resolve(fs.readFileSync(f, 'utf8')) }) : Promise.resolve({ ok: false, status: 404 }); };
  w.TextEncoder = TextEncoder; Object.defineProperty(w, 'crypto', { value: require('crypto').webcrypto, configurable: true }); w.Blob = FakeBlob;
  w.URL.createObjectURL = (b) => { const u = 'blob:http://localhost/' + (++nblob); blobs.set(u, b); return u; }; w.URL.revokeObjectURL = () => {};
  w.HTMLAnchorElement.prototype.click = function () { const b = blobs.get(this.href) || {}; saved.push({ name: this.download, buf: b.buf }); };
} });
const w = dom.window, d = w.document, $ = id => d.getElementById(id), sleep = ms => new Promise(r => setTimeout(r, ms));
let bad = 0; const ok = (n, c, x) => { console.log((c ? 'PASS  ' : 'FAIL  ') + n + (!c && x !== undefined ? '  ' + x : '')); if (!c) bad++; };
const setFiles = (el, files) => Object.defineProperty(el, 'files', { value: files, configurable: true });
const rows = () => [].slice.call(d.querySelectorAll('#fRows > div'));
const fill = (row, q, opts, ans, withPic) => {
  row.querySelector('.fq').value = q; const os = row.querySelectorAll('.fo'); opts.forEach((o, i) => os[i].value = o);
  row.querySelector('.fa').value = ans === null ? '' : String(ans);
  if (withPic) setFiles(row.querySelector('.ff'), [new w.File([fs.readFileSync(pic)], 'phone.jpg', { type: 'image/jpeg' })]);
};
const reset = () => { $('fRows').innerHTML = ''; w.eval('fRows.length = 0'); w.fAddRow(); w.fAddRow(); };
(async () => {
  await sleep(300);
  w.pictureResizer = () => Promise.resolve(new Uint8Array(fs.readFileSync(pic)));
  ok('the form card is visible from the start', $('formCard').classList.contains('is-visible') && rows().length === 1);
  // errors
  fill(rows()[0], 'سؤال بخيار واحد', ['فقط'], null); $('fZip').click(); await sleep(300);
  ok('one option -> Arabic error, no zip', !$('fReport').hidden && $('fReport').className === 'note--bad' && saved.length === 0, $('fReport').textContent);
  fill(rows()[0], 'سؤال خياراته متطابقة', ['نعم', 'نعم'], null); $('fZip').click(); await sleep(300);
  ok('same options -> error', /متطابقان/.test($('fReport').textContent) && saved.length === 0, $('fReport').textContent);
  // new subject
  $('fMode').value = 'new'; $('fMode').onchange();
  ok('subject fields shown in new mode', !$('fSubj').hidden);
  $('fName').value = 'مادة تجريبية للاختبار'; $('fYear').value = '2'; $('fSem').value = '1'; $('fTrack').value = 'networks';
  reset(); fill(rows()[0], '1- ما هو بروتوكول HTTP؟', ['طبقة النقل', 'طبقة التطبيقات', 'طبقة الشبكة'], 1, true); fill(rows()[1], 'ما هو IP؟', ['عنوان', 'برنامج'], null, false);
  saved.length = 0; $('fZip').click(); await sleep(900);
  ok('new subject: one zip', saved.length === 1 && /^pr-form-[0-9a-f]{8}\.zip$/.test(saved[0].name), saved.map(s => s.name));
  if (saved.length) fs.writeFileSync(out + '/new.zip', saved[0].buf);
  ok('new subject zip: proposals/ json + media/ jpg', w.__lastZip.length === 2 && /^proposals\/\d{4}-\d\d-\d\d-[0-9a-f]{8}\.json$/.test(w.__lastZip[0]) && /^media\/[0-9a-f]{12}\.jpg$/.test(w.__lastZip[1]), w.__lastZip);
  // existing subject
  w.eval("$('yearSel').value='3'; $('yearSel').onchange(); $('subjSel').value='11'; $('subjSel').onchange();"); await sleep(800);
  $('fMode').value = 'existing'; $('fMode').onchange(); ok('subject fields hidden in existing mode', $('fSubj').hidden);
  const first = w.eval('realSite.t[Object.keys(realSite.t)[0]]');
  reset(); fill(rows()[0], 'سؤال جديد كلياً عن الجداول؟', ['أ', 'ب', 'ج', 'د'], 2, true); fill(rows()[1], first[0], first[1], null, false);
  saved.length = 0; $('fZip').click(); await sleep(900);
  ok('existing: zip with intake/11 json + media', saved.length === 1 && w.__lastZip.length === 2 && /^intake\/11\/\d{4}-\d\d-\d\d-[0-9a-f]{8}\.json$/.test(w.__lastZip[0]), w.__lastZip);
  ok('existing: the duplicate question is skipped and reported', /تخطيه/.test($('fReport').textContent), $('fReport').textContent);
  if (saved.length) fs.writeFileSync(out + '/existing.zip', saved[0].buf);
  ok('send card shown with a fork link after a build', $('sendCard').classList.contains('is-visible'));
  ok('no page error', errs.length === 0, errs.slice(0, 3));
  console.log(bad ? 'smoke_forms FAILED' : 'smoke_forms OK'); process.exit(bad ? 1 : 0);
})().catch(e => { console.log('CRASH', e.stack || e); process.exit(2); });
