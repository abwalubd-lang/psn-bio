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
  ['صياد البلاتينيوم', "{F8E3} PLATINUM {F8E3}\n{F8E2} {F8E1} {F8E0} {EFE8}\n{EFAA} {EFAA} {EFAA} {EFAA} {EFAA}"],
  ['من أيام PS one', "{EFDE}\n{F8BC} {F8ED}\n{F8EE} {EFDD}\n{F883} {F880} {F881} {F882}"],
  ['طاقتي اليوم', "{F8D3} GAMING\n{F8D1} WORK\n{F8D0} SLEEP"],
  ['شفرة سرية', "{F888} {F88B} {F889} {F88C}\n{F884} {F885} {F886} {F887}\n{F883} {F880} {F881} {F882}"],
  ['حالتي', "{F87B} Online now\n{F876} Night player\n{EFF9} Mic on"],
  ['قوانين اللعب', "{F87D} Respect\n{F87D} Good vibes\n{EFD4} No toxicity"],
  ['تقييمي', "Story {EFAA}{EFAA}{EFAA}{EFAA}{EFAA}\nOnline {EFAA}{EFAA}{EFAA}{EFAC}{EFAB}\nPatience {EFAA}{EFAB}{EFAB}{EFAB}{EFAB}"],
  ['حساباتي', "{EFE3} discord\n{F870} twitch\n{F86E} youtube"],
  ['نينجا', "{EFFA}\nSILENT MODE\n{F8E9} {EFAE} {EFA6}"],
  ['قلب اللعبة', "{EFA9} {EFBD} {F875} {EFBD} {EFA9}\nLOVE THE GAME\n{EFCE}"],
  ['المركز الأول', "{F866}\nTOP PLAYER\n{F8E2} {F8E2} {F8E2}"],
  ['ارفع الصوت', "{F8E9} {F8D5} {EFB8} {F8D7}\nVOLUME UP\n{F8D7} {EFB8} {F8D5} {F8E9}"],
].map(([name, text]) => ({ name, text: make(text) }));

// ---------- history ----------
let past = [], future = [], shown = '', typingAt = 0;
let sel = [0, 0], picked = -1, sorting = false, timer;
function say(t) { $('msg').textContent = t; clearTimeout(timer); timer = setTimeout(() => $('msg').textContent = '', 2600) }
function refresh() {
  $('undo').disabled = !past.length;
  bio.dir = bio.value ? 'auto' : 'rtl'; $('copy').disabled = $('save').disabled = $('sort').disabled = !bio.value;
  try { sessionStorage.setItem('psnbio.now', bio.value) } catch {}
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
  $('writeTools').hidden = $('picker').hidden = $('designs').hidden = s; if (s) scrollTo({ top: 0, behavior: 'instant' }); refresh();
}
const edit = f => () => { const t = pieces(); if (picked < 0) return; f(t); commit(t.join('')); };
$('sort').onclick = () => { mode(true); if (bio.value) say('اسحب أي رمز لمكانه') };
$('end').onclick = () => mode(false);
$('prev').onclick = () => move(picked, picked - 1); $('next').onclick = () => move(picked, picked + 1);
$('dup').onclick = edit(t => t.splice(picked + 1, 0, t[picked++]));
$('del').onclick = edit(t => { t.splice(picked, 1); picked = Math.min(picked, t.length - 1) });
$('undo').onclick = () => travel(past, future);
$('space').onclick = () => insert(' '); $('line').onclick = () => insert('\n');
$('back').onclick = () => {
  let [a, b] = sel; if (a === b) a -= ([...bio.value.slice(0, a)].pop() || '').length;
  commit(bio.value.slice(0, a) + bio.value.slice(b), a);
};

// ---------- copy and save ----------
async function copy(text, button) {
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true } catch {
    const t = document.createElement('textarea'); t.value = text; t.style.cssText = 'position:fixed;top:0;opacity:0';
    document.body.append(t); t.select(); try { ok = document.execCommand('copy') } catch {} t.remove();
  }
  if (!ok) return say('ما انتسخ، حدد النص وانسخه يدوياً');
  document.querySelectorAll('.copy.done').forEach(b => { b.classList.remove('done'); b.textContent = 'نسخ' });
  button.classList.add('done'); button.textContent = 'تم النسخ'; navigator.vibrate?.(10); say('الصقه في نبذة ملفك بالسوني');
  clearTimeout(button.timer); button.timer = setTimeout(() => { button.classList.remove('done'); button.textContent = 'نسخ' }, 3000);
}
$('copy').onclick = () => copy(bio.value, $('copy'));
let saved = store.get('saved', []);
function card({ name, text }, remove) {
  const box = document.createElement('article'), row = document.createElement('div');
  const add = (to, tag, t, c = '') => { const e = document.createElement(tag); e.textContent = t; e.className = c; to.append(e); return e };
  add(box, 'h3', name); add(box, 'pre', text); box.append(row);
  const c = add(row, 'button', 'نسخ', 'copy'); c.setAttribute('aria-label', 'نسخ ' + name); c.onclick = () => copy(text, c);
  add(row, 'button', 'عدّل').onclick = () => { if (sorting) mode(false); commit(text); scrollTo({ top: 0, behavior: calm.matches ? 'auto' : 'smooth' }); say('عدّل عليه براحتك') };
  if (remove) { const b = add(row, 'button', 'حذف', 'del'); b.onclick = () => remove(box, b) }
  return box;
}
function drawSaved() {
  $('saved').replaceChildren(...saved.map(t => card({ name: 'محفوظ عندك', text: t }, (box, b) => {
    const at = saved.indexOf(t);
    if (at < 0) { saved.splice(box.at, 0, t); store.set('saved', saved); return drawSaved() }
    box.at = at; saved.splice(at, 1); store.set('saved', saved); box.classList.add('gone'); b.textContent = 'استرجاع';
    setTimeout(() => { if (box.isConnected && !saved.includes(t)) box.remove() }, 6000);
  })));
}
$('save').onclick = () => {
  const t = bio.value; if (!t.trim()) return;
  if (saved.includes(t)) return say('محفوظ من قبل');
  saved.unshift(t); const ok = store.set('saved', saved); drawSaved(); say(ok ? 'انحفظ مع التصاميم الجاهزة' : 'المتصفح ما يسمح بالحفظ');
};

// ---------- symbol picker ----------
const ALL = GROUPS.flatMap(g => g.items);
const DARK = new Set(['EFE8', 'EF91', 'F8E6', 'F8E4', 'F8E5', 'EFA5']);
const FACE = { mi: 'F8E2', ps: 'F8B6', co: 'F880', so: 'F86E', lo: 'EFDD', sy: 'F874', ne: 'EF5C', ke: '', cn: '' };   // the symbol that stands for each type
let tab = 'mi';
const plain = s => s.toLowerCase().replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي').replace(/[ً-ْ]/g, '');
const el = (tag, text) => { const e = document.createElement(tag); e.textContent = text; return e };
function symbol([h, name]) {
  const b = el('button', ch(h)); b.title = name; b.setAttribute('aria-label', name);
  b.className = (WIDE.has(h) ? 'w' : '') + (DARK.has(h) ? ' dark' : '');
  b.onclick = () => {
    insert(ch(h)); const big = $('big'); big.textContent = ch(h); big.className = DARK.has(h) ? 'dark' : '';
    if (!calm.matches) big.animate([{ transform: 'scale(.8)', opacity: .3 }, { transform: 'none', opacity: 1 }], { duration: 320, easing: 'cubic-bezier(.2,.8,.2,1)' });
  };
  return b;
}
function drawGrid() {
  const words = plain($('q').value).split(/\s+/).filter(Boolean), group = GROUPS.find(g => g.id === tab);
  const items = words.length ? ALL.filter(i => { const t = plain(i[1] + ' ' + i[2]); return words.every(w => t.includes(w)) }) : group.items;
  $('name').textContent = words.length ? 'نتائج البحث' : group.name;
  $('grid').replaceChildren(...items.map(symbol));
  if (!items.length) $('grid').append(el('p', 'ما لقينا رمز بهذا الاسم. جرّب كأس أو قلب.'));
  for (const b of $('tabs').children) b.setAttribute('aria-pressed', !words.length && b.dataset.id === tab);
}
$('tabs').append(...GROUPS.map(g => {
  const b = el('button', ch(FACE[g.id] || g.items[0][0])); b.dataset.id = g.id; b.title = g.name; b.setAttribute('aria-label', g.name);
  b.onclick = () => {
    tab = g.id; $('q').value = ''; drawGrid();
    scrollTo({ top: Math.min(scrollY, $('picker').offsetTop - $('editor').offsetHeight) });
  };
  return b;
}));
$('q').addEventListener('input', drawGrid);

// ---------- start ----------
try { localStorage.removeItem('psnbio.draft'); shown = bio.value = sessionStorage.getItem('psnbio.now') || '' } catch {}
sel = [shown.length, shown.length];
$('ready').replaceChildren(...READY.map(d => card(d)));
drawSaved(); drawGrid(); refresh();
}
