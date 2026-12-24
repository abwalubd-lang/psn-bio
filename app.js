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
  $('undo').disabled = !past.length;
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
  if (!t.length) chips.textContent = 'أضف رموز أول، ثم رتبها هنا';
  for (const id of ['prev', 'next', 'dup', 'del']) $(id).disabled = picked < 0;
  $('prev').disabled ||= picked === 0; $('next').disabled ||= picked === t.length - 1;
}
function move(from, to) {
  const t = pieces(); if (from < 0 || to < 0 || to >= t.length || from === to) return;
  const order = t.map((_, i) => i), was = [...chips.querySelectorAll('button')].map(b => b.getBoundingClientRect());
  order.splice(to, 0, ...order.splice(from, 1));
  t.splice(to, 0, ...t.splice(from, 1)); picked = to; const s = t.join('');
  if (s === shown) drawChips(); else commit(s);
  if (calm.matches) return;
  const now = [...chips.querySelectorAll('button')]; if (now.length !== was.length) return;
  now.forEach((b, i) => {
    const a = was[order[i]], z = b.getBoundingClientRect(), x = a.left - z.left, y = a.top - z.top;
    if (x || y) b.animate([{ transform: `translate(${x}px,${y}px)` }, { transform: 'none' }], { duration: 260, easing: 'cubic-bezier(.2,.8,.2,1)' });
  });
}
const calm = matchMedia('(prefers-reduced-motion:reduce)');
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
  drag.b.style.transform = `translate(${e.clientX - drag.x}px,${e.clientY - drag.y}px) scale(1.12)`;
  const box = chips.getBoundingClientRect();
  if (e.clientY > box.bottom - 18) chips.scrollTop += 8; else if (e.clientY < box.top + 18) chips.scrollTop -= 8;
  const o = document.elementFromPoint(e.clientX, e.clientY)?.closest('#chips button');
  chips.querySelector('.over')?.classList.remove('over'); drag.to = o ? +o.dataset.i : drag.from;
  o?.classList.add('over');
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
  sorting = s; picked = -1; $('editor').classList.toggle('sorting', s); bio.hidden = s; chips.hidden = !s; $('sortTools').hidden = !s;
  $('sort').setAttribute('aria-pressed', s); $('sort').textContent = s ? 'تم' : 'ترتيب'; refresh();
}
const edit = f => () => { const t = pieces(); if (picked < 0) return; f(t); commit(t.join('')); };
$('sort').onclick = () => { mode(!sorting); if (sorting && bio.value) say('اسحب أي رمز لمكانه') };
$('prev').onclick = () => move(picked, picked - 1); $('next').onclick = () => move(picked, picked + 1);
$('dup').onclick = edit(t => t.splice(picked + 1, 0, t[picked++]));
$('del').onclick = edit(t => { t.splice(picked, 1); picked = Math.min(picked, t.length - 1) });
$('undo').onclick = () => travel(past, future);
$('space').onclick = () => insert(' '); $('line').onclick = () => insert('\n');
$('back').onclick = () => {
  let [a, b] = sel; if (a === b) a -= ([...bio.value.slice(0, a)].pop() || '').length;
  commit(bio.value.slice(0, a) + bio.value.slice(b), a);
};
$('clear').onclick = () => { commit(''); say('انمسح، وتقدر تتراجع') };

// ---------- copy and save ----------
let copied;
async function copy(text) {
  if (!text) return say('البايو فاضي');
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true } catch {
    const t = document.createElement('textarea'); t.value = text; t.style.cssText = 'position:fixed;top:0;opacity:0';
    document.body.append(t); t.select(); try { ok = document.execCommand('copy') } catch {} t.remove();
  }
  if (!ok) return say('ما انتسخ، انسخه يدوياً');
  const done = on => { $('copy').classList.toggle('done', on); $('copy').lastElementChild.textContent = on ? 'تم النسخ' : 'نسخ' };
  say('الصقه في السوني'); done(true); navigator.vibrate?.(10); clearTimeout(copied); copied = setTimeout(done, 3000, false);
}
$('copy').onclick = () => copy(bio.value);
let saved = store.get('saved', []);
function card(text, remove) {
  const a = document.createElement('article'), p = document.createElement('button');
  p.textContent = text; p.className = 'use'; p.title = 'استخدم هذا التصميم';
  p.onclick = () => { picked = -1; commit(text); say('انحط، وتقدر تتراجع'); scrollTo({ top: 0, behavior: calm.matches ? 'auto' : 'smooth' }) };
  a.append(p);
  if (remove) { const b = document.createElement('button'); b.textContent = 'حذف'; b.onclick = () => remove(a, b); a.append(b) }
  return a;
}
function drawSaved() {
  $('mine').hidden = !saved.length;
  $('saved').replaceChildren(...saved.map(t => card(t, (box, b) => {
    const at = saved.indexOf(t);
    if (at < 0) { saved.splice(box.at, 0, t); store.set('saved', saved); return drawSaved() }
    box.at = at; saved.splice(at, 1); store.set('saved', saved); box.classList.add('gone'); b.textContent = 'استرجاع';
    setTimeout(() => { if (box.isConnected && !saved.includes(t)) { box.remove(); $('mine').hidden = !$('saved').children.length } }, 6000);
  })));
}
$('save').onclick = () => {
  const t = bio.value; if (!t.trim()) return say('البايو فاضي');
  if (saved.includes(t)) return say('محفوظ من قبل');
  saved.unshift(t); const ok = store.set('saved', saved); drawSaved(); say(ok ? 'انحفظ في تصاميمك' : 'المتصفح ما يسمح بالحفظ');
};

// ---------- symbol picker ----------
let recent = store.get('recent', []);
const ALL = GROUPS.flatMap(g => g.items), BY = new Map(ALL.map(i => [i[0], i]));
const DARK = new Set(['EFE8', 'EF91', 'F8E6', 'F8E4', 'F8E5', 'EFA5']);
const plain = s => s.toLowerCase().replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي').replace(/[ً-ْ]/g, '');
const el = (tag, text) => { const e = document.createElement(tag); e.textContent = text; return e };
function symbol([h, name]) {
  const b = el('button', ch(h)); b.title = name; b.setAttribute('aria-label', name);
  b.className = (WIDE.has(h) ? 'w' : '') + (DARK.has(h) ? ' dark' : '');
  b.onclick = () => { insert(ch(h)); recent = [h, ...recent.filter(x => x !== h)].slice(0, 24); store.set('recent', recent) };
  return b;
}
function drawGrid() {
  const words = plain($('q').value).split(/\s+/).filter(Boolean), cat = $('cat').value;
  const last = { id: 'recent', name: 'آخر المستخدم', items: recent.map(h => BY.get(h)).filter(Boolean) };
  const groups = (cat === 'all' || words.length ? [...(words.length || !last.items.length ? [] : [last]), ...GROUPS] : GROUPS.filter(g => g.id === cat))
    .map(g => ({ ...g, items: g.items.filter(i => { const t = plain(i[1] + ' ' + i[2]); return words.every(w => t.includes(w)) }) })).filter(g => g.items.length);
  $('grid').replaceChildren(...groups.flatMap(g => [...(cat === 'all' || words.length ? [el('h2', g.name)] : []), ...g.items.map(symbol)]));
  if (!groups.length) {
    const p = el('p', 'ما لقينا رمز بهذا الاسم. جرّب ');
    ['كأس', 'قلب', 'نجمة', 'PS5'].forEach(w => { const b = el('button', w); b.onclick = () => { $('q').value = w; drawGrid() }; p.append(b) });
    $('grid').append(p);
  }
  $('grid').scrollTop = 0;
}
$('cat').append(...[{ id: 'all', name: 'كل الرموز' }, ...GROUPS].map(g => { const o = el('option', g.name); o.value = g.id; return o }));
$('q').addEventListener('input', drawGrid);
$('cat').addEventListener('change', () => { $('q').value = ''; drawGrid() });

// ---------- start ----------
shown = bio.value = store.get('draft', null) ?? READY[0]; sel = [shown.length, shown.length];
$('ready').replaceChildren(...READY.map(t => card(t)));
drawSaved(); drawGrid(); refresh();
}
