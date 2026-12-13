// jsdom smoke test of "import a Telegram export" in the new-subject form (site/index.html). Run by tools/test_import.py. By hand:
//   node tools/smoke_import.js <site-dir> <modules-dir with node_modules/jsdom> <export-folder> <picture.jpg> <out-dir>
// The export folder holds messages.html and photos/. The browser canvas is absent in jsdom: pictureResizer returns the picture bytes.
const path = require('path'), fs = require('fs');
const root = path.resolve(process.argv[2]), mods = process.argv[3], exp = path.resolve(process.argv[4]), pic = process.argv[5], out = process.argv[6];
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
(async () => {
  await sleep(300);
  w.pictureResizer = () => Promise.resolve(new Uint8Array(fs.readFileSync(pic)));
  $('fMode').value = 'new'; $('fMode').onchange();
  ok('import block shown in new-subject mode', !$('fImport').hidden);
  // the export: messages.html read from disk, given to the file input
  const f = new w.File([fs.readFileSync(path.join(exp, 'messages.html'))], 'messages.html', { type: 'text/html' });
  setFiles($('fImpFile'), [f]); $('fImpFile').onchange();
  await sleep(700);
  const boxes = [].slice.call(d.querySelectorAll('#fImpList input.imp'));
  ok('the export lists 4 polls (2 valid, 1 duplicate, 1 with 7 options)', boxes.length === 4, boxes.length);
  ok('valid polls are ticked, the duplicate is not, the 7-option poll is disabled', boxes[0].checked && !boxes[1].checked && boxes[1].disabled === false && boxes[2].checked && boxes[3].disabled && !boxes[3].checked, boxes.map(b => [b.checked, b.disabled]));
  ok('the duplicate is marked', /مكرر/.test($('fImpList').textContent) && /6 خيارات/.test($('fImpList').textContent));
  // add the selection: the empty starting row is replaced by the two ticked polls
  $('fImpAdd').click(); await sleep(100);
  const filled = rows().filter(r => r.querySelector('.fq').value.trim());
  ok('two rows added (the import replaced the empty row)', filled.length === 2 && rows().length === 2, rows().length);
  ok('row 1 holds the question without its number, options as typed', filled[0].querySelector('.fq').value === 'ما هو بروتوكول HTTP؟' && [].map.call(filled[0].querySelectorAll('.fo'), i => i.value).slice(0, 3).join('|') === 'طبقة النقل|طبقة التطبيقات|طبقة الشبكة', [filled[0].querySelector('.fq').value]);
  ok('import list is cleared after adding', $('fImpList').innerHTML === '' && $('fImpAdd').hidden);
  // subject fields and a picture for the first question only
  $('fName').value = 'مادة تجريبية للاستيراد'; $('fYear').value = '2'; $('fSem').value = '1'; $('fTrack').value = 'networks';
  setFiles(filled[0].querySelector('.ff'), [new w.File([fs.readFileSync(pic)], 'phone.jpg', { type: 'image/jpeg' })]);
  saved.length = 0; $('fZip').click(); await sleep(900);
  ok('one zip is built', saved.length === 1 && /^pr-form-[0-9a-f]{8}\.zip$/.test(saved[0].name), saved.map(s => s.name));
  if (saved.length) fs.writeFileSync(out + '/import.zip', saved[0].buf);
  ok('zip holds one proposal and one picture', w.__lastZip && w.__lastZip.length === 2 && /^proposals\//.test(w.__lastZip[0]) && /^media\/[0-9a-f]{12}\.jpg$/.test(w.__lastZip[1]), w.__lastZip);
  // existing-subject mode hides the import
  $('fMode').value = 'existing'; $('fMode').onchange();
  ok('import hidden in existing-subject mode', $('fImport').hidden === true);
  ok('no page error', errs.length === 0, errs.slice(0, 3));
  console.log(bad ? 'smoke_import FAILED' : 'smoke_import OK'); process.exit(bad ? 1 : 0);
})().catch(e => { console.log('CRASH', e.stack || e); process.exit(2); });
