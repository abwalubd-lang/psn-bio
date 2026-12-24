{
const $ = id => document.getElementById(id);
const bio = $('bio'), chips = $('chips');
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('psnbio.' + k)) ?? d } catch { return d } },
  set(k, v) { try { localStorage.setItem('psnbio.' + k, JSON.stringify(v)); return true } catch { return false } },
};
const ch = hex => String.fromCodePoint(parseInt(hex, 16));
const make = s => s.replace(/\{(\w+)\}/g, (_, h) => ch(h));   // "{F875}" -> the symbol
const NAMES = new Map(GROUPS.flatMap(g => g.items.map(([h, n]) => [ch(h), n])));
const WIDE = new Set(GROUPS.find(g => g.id === 'lo').items.map(i => i[0]));
const isSym = c => NAMES.has(c) || /\p{Co}/u.test(c);

const READY = [
  '{F882} {F883} {F881} {F880}\n{F875} PlayStation {F875}\n{F8E3} Platinum Hunter {F8E3}',
  '{EFDD}\n{F8B6} PS Plus\n{F874} Online\n{EFF9} Mic on',
  '{F87E} السعودية\n{F8E3} 12  {F8E2} 80  {F8E1} 240\n{F8BF} الخاص مقفل',
  '{EFE3} discord\n{F870} twitch\n{F86E} youtube',
  '{F888}{F889} {F884}{F885}{F886}{F887} {F88B}{F88C}\n{F878} {F878} {F878} {EFAC} {EFAB}',
  '{F8DD} ارسل قبل الإضافة\n{F87B} متصل  {F876} بالليل\n{EFD4} بدون سب',
].map(make);

// ---------- history ----------
let past = [], future = [], shown = '', typingAt = 0;
let sel = [0, 0], picked = -1, sorting = false, timer;
function say(t) { $('msg').textContent = t; clearTimeout(timer); timer = setTimeout(() => $('msg').textContent = '', 2600) }
function refresh() {
  const n = [...bio.value].length;
  $('count').textContent = `${n} حرف`;
  $('undo').disabled = $('undo2').disabled = !past.length;
  $('redo').disabled = !future.length;
  store.set('draft', bio.value);
  if (sorting) drawChips();
}
function commit(text, caret = text.length, merge = false) {
  if (text === shown) return;
  if (!merge) { past.push(shown); if (past.length > 200) past.shift() }
  future = []; shown = text;
  if (bio.value !== text) bio.value = text;
  sel = [caret, caret]; bio.setSelectionRange(caret, caret);
  refresh();
}
function travel(from, to) {
  if (!from.length) return;
  to.push(shown); shown = bio.value = from.pop(); sel = [shown.length, shown.length]; picked = -1; refresh();
}
function insert(s) {
  if (sorting && picked >= 0) {           // add after the selected piece
    const t = pieces(); t.splice(picked + 1, 0, s); picked++; commit(t.join('')); return;
  }
  const [a, b] = sel; commit(bio.value.slice(0, a) + s + bio.value.slice(b), a + s.length);
  bio.scrollTop = a >= bio.value.length - s.length ? bio.scrollHeight : bio.scrollTop;
}
bio.addEventListener('input', () => {
  const now = Date.now(), merge = now - typingAt < 800; typingAt = now;
  commit(bio.value, bio.selectionStart, merge);
});
document.addEventListener('selectionchange', () => { if (document.activeElement === bio) sel = [bio.selectionStart, bio.selectionEnd] });
for (const e of ['keyup', 'pointerup', 'blur', 'select']) bio.addEventListener(e, () => sel = [bio.selectionStart, bio.selectionEnd]);
bio.addEventListener('keydown', e => {
  if (!(e.ctrlKey || e.metaKey)) return;
  if (e.code === 'KeyZ') { e.preventDefault(); e.shiftKey ? travel(future, past) : travel(past, future) }
  if (e.code === 'KeyY') { e.preventDefault(); travel(future, past) }
});

// ---------- arranging: symbols, words, spaces and line breaks as movable pieces ----------
function pieces() {
  const out = []; let word = '';
  for (const c of bio.value) {
    if (isSym(c) || /\s/.test(c)) { if (word) out.push(word); word = ''; out.push(c) } else word += c;
  }
  if (word) out.push(word);
  return out;
}
function drawChips() {
  const t = pieces(); if (picked >= t.length) picked = t.length - 1;
  chips.dir = /^[^\p{L}]*[\u0590-\u08ff]/u.test(bio.value.replace(/\p{Co}/gu, 'a')) ? 'rtl' : 'ltr';
  chips.replaceChildren(...t.flatMap((s, i) => {
    const b = document.createElement('button'); b.dataset.i = i; b.setAttribute('aria-pressed', i === picked);
    b.textContent = s === '\n' ? '↵' : /\s/.test(s) ? '␣' : s;
    b.setAttribute('aria-label', NAMES.get(s) || (s === '\n' ? 'سطر جديد' : s === ' ' ? 'مسافة' : s));
    if (/\s/.test(s)) b.className = 'ws';
    return s === '\n' ? [b, document.createElement('i')] : [b];
  }));
  if (!t.length) chips.textContent = 'أضف رموز أول ثم رتبها هنا';
  for (const id of ['prev', 'next', 'dup', 'del']) $(id).disabled = picked < 0;
  $('prev').disabled ||= picked === 0; $('next').disabled ||= picked === t.length - 1;
}
function move(from, to) {
  const t = pieces(); if (from < 0 || to < 0 || to >= t.length || from === to) return;
  t.splice(to, 0, ...t.splice(from, 1)); picked = to; const s = t.join('');
  if (s === shown) drawChips(); else commit(s);
}
let drag = null;
chips.addEventListener('pointerdown', e => {
  const b = e.target.closest('button'); if (!b || e.button) return;
  drag = { from: +b.dataset.i, to: +b.dataset.i, b, x: e.clientX, y: e.clientY, on: false };
  chips.setPointerCapture(e.pointerId);
});
chips.addEventListener('pointermove', e => {
  if (!drag) return;
  if (!drag.on && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 6) return;
  drag.on = true; drag.b.classList.add('drag');
  const box = chips.getBoundingClientRect();
  if (e.clientY > box.bottom - 18) chips.scrollTop += 8; else if (e.clientY < box.top + 18) chips.scrollTop -= 8;
  const o = document.elementFromPoint(e.clientX, e.clientY)?.closest('#chips button');
  if (!o) return;
  chips.querySelector('.over')?.classList.remove('over'); o.classList.add('over'); drag.to = +o.dataset.i;
});
chips.addEventListener('pointerup', () => {
  if (!drag) return; const d = drag; drag = null;
  if (d.on && d.from !== d.to) move(d.from, d.to);
  else { picked = d.on || picked !== d.from ? d.from : -1; drawChips() }
});
chips.addEventListener('pointercancel', () => { drag = null; drawChips() });
chips.addEventListener('click', e => {      // keyboard activation only; pointers are handled above
  const b = e.target.closest('button'); if (b && e.detail === 0) { picked = +b.dataset.i; drawChips(); chips.querySelector(`[data-i="${picked}"]`)?.focus() }
});
function mode(s) {
  sorting = s; picked = -1; $('editor').classList.toggle('sorting', s); bio.hidden = s; chips.hidden = !s; $('writeTools').hidden = s; $('sortTools').hidden = !s;
  $('modeWrite').setAttribute('aria-pressed', !s); $('modeSort').setAttribute('aria-pressed', s); refresh();
}
const edit = f => () => { const t = pieces(); if (picked < 0) return; f(t); commit(t.join('')); };
$('modeWrite').onclick = () => mode(false); $('modeSort').onclick = () => { mode(true); $('editor').scrollIntoView({ block: 'nearest' }) };
$('prev').onclick = () => move(picked, picked - 1); $('next').onclick = () => move(picked, picked + 1);
$('dup').onclick = edit(t => t.splice(picked + 1, 0, t[picked++]));
$('del').onclick = edit(t => { t.splice(picked, 1); picked = Math.min(picked, t.length - 1) });
$('undo').onclick = $('undo2').onclick = () => travel(past, future); $('redo').onclick = () => travel(future, past);
$('space').onclick = () => insert(' '); $('line').onclick = () => insert('\n');
$('back').onclick = () => {
  let [a, b] = sel; if (a === b) a -= ([...bio.value.slice(0, a)].pop() || '').length;
  commit(bio.value.slice(0, a) + bio.value.slice(b), a);
};
$('clear').onclick = () => { commit(''); say('انمسح. تقدر ترجعه بزر تراجع') };

// ---------- copy and save ----------
async function copy(text) {
  if (!text) return say('البايو فاضي');
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true } catch {
    const t = document.createElement('textarea'); t.value = text; t.style.cssText = 'position:fixed;top:0;opacity:0';
    document.body.append(t); t.select(); try { ok = document.execCommand('copy') } catch {} t.remove();
  }
  say(ok ? 'تم النسخ، الصقه في السوني' : 'ما قدرنا ننسخ. حدد النص وانسخه يدوياً');
}
$('copy').onclick = () => copy(bio.value);
let saved = store.get('saved', []);
function card(text, extra) {
  const a = document.createElement('article'), p = document.createElement('pre'), d = document.createElement('div');
  p.textContent = text;
  const btn = (t, f) => { const b = document.createElement('button'); b.textContent = t; b.onclick = f; d.append(b) };
  btn('استخدمه', () => { picked = -1; commit(text); say('انحط في المحرر'); $('editor').scrollIntoView({ block: 'start' }) });
  btn('نسخ', () => copy(text));
  if (extra) btn('حذف', extra);
  a.append(p, d); return a;
}
function drawSaved() {
  $('mine').hidden = !saved.length;
  $('saved').replaceChildren(...saved.map((t, i) => card(t, () => { saved.splice(i, 1); store.set('saved', saved); drawSaved() })));
}
$('save').onclick = () => {
  const t = bio.value; if (!t.trim()) return say('البايو فاضي');
  if (saved.includes(t)) return say('محفوظ من قبل');
  saved.unshift(t); const ok = store.set('saved', saved); drawSaved(); say(ok ? 'انحفظ تحت في تصاميمك' : 'المتصفح ما يسمح بالحفظ');
};

// ---------- symbol picker ----------
let recent = store.get('recent', []), tab = 'mi';
const ALL = GROUPS.flatMap(g => g.items);
const plain = s => s.toLowerCase().replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي').replace(/[ً-ْ]/g, '');
function drawTabs() {
  const list = [...(recent.length ? [{ id: 'recent', name: 'آخر المستخدم' }] : []), ...GROUPS];
  $('tabs').replaceChildren(...list.map(g => {
    const b = document.createElement('button'); b.textContent = g.name; b.dataset.id = g.id;
    b.setAttribute('aria-pressed', !$('q').value.trim() && g.id === tab);
    b.onclick = () => { tab = g.id; $('q').value = ''; drawTabs(); drawGrid(); $('tabs').querySelector(`[data-id=${tab}]`).scrollIntoView({ block: 'nearest', inline: 'center' }) };
    return b;
  }));
}
function drawGrid() {
  const words = plain($('q').value).split(/\s+/).filter(Boolean);
  const items = words.length ? ALL.filter(i => { const t = plain(i[1] + ' ' + i[2]); return words.every(w => t.includes(w)) })
    : tab === 'recent' ? recent.map(h => ALL.find(i => i[0] === h)).filter(Boolean) : GROUPS.find(g => g.id === tab).items;
  $('none').hidden = items.length > 0;
  $('grid').replaceChildren(...items.map(([h, name]) => {
    const b = document.createElement('button'); b.textContent = ch(h); b.title = name; b.setAttribute('aria-label', name);
    if (WIDE.has(h)) b.className = 'w';
    b.onclick = () => {
      insert(ch(h)); const had = recent.length;
      recent = [h, ...recent.filter(x => x !== h)].slice(0, 32); store.set('recent', recent); if (!had) drawTabs();
    };
    return b;
  }));
}
$('q').addEventListener('input', () => { drawTabs(); drawGrid() });

// ---------- start ----------
shown = bio.value = store.get('draft', null) ?? READY[0]; sel = [shown.length, shown.length];
$('ready').replaceChildren(...READY.map(t => card(t)));
drawSaved(); drawTabs(); drawGrid(); refresh();
}
