{
const $ = id => document.getElementById(id);
const bio = $('bio'), chips = $('chips');
const store = {
  get(k, d) { try { return JSON.parse(localStorage.getItem('psnbio.' + k)) ?? d } catch { return d } },
  set(k, v) { try { localStorage.setItem('psnbio.' + k, JSON.stringify(v)); return true } catch { return false } },
};
const ch = hex => String.fromCodePoint(parseInt(hex, 16));
const make = s => s.replace(/\{(\w+)\}/g, (_, h) => ch(h));   // "{F875}" -> the symbol
const flat = s => s.replace(/\r?\n/g, ' ');   // the console drops line breaks and glues the words together
const NAMES = new Map(GROUPS.flatMap(g => g.items.map(([h, n]) => [ch(h), n])));
const WIDE = new Set(GROUPS.find(g => g.id === 'lo').items.map(i => i[0]));
const isSym = c => NAMES.has(c) || /\p{Co}/u.test(c);


// ---------- history ----------
let past = [], future = [], shown = '', typingAt = 0;
let sel = [0, 0], picked = -1, sorting = false, timer;
function say(t) { $('msg').textContent = t; clearTimeout(timer); timer = setTimeout(() => $('msg').textContent = '', 2600) }
function refresh() {
  $('undo').disabled = !past.length;
  bio.dir = bio.value ? 'auto' : 'rtl'; $('copy').disabled = $('save').disabled = $('back').disabled = $('sort').disabled = !bio.value;
  try { sessionStorage.setItem('psnbio.now', bio.value) } catch {}
  if (sorting) drawChips();
}
function commit(text, caret = text.length, merge = false) {
  if (text === shown) return;
  if (!merge) { past.push(shown); if (past.length > 200) past.shift() }
  future = []; shown = text;
  if (bio.value !== text) bio.value = text;
  sel = [caret, caret];
  if (document.activeElement === bio) bio.setSelectionRange(caret, caret);   // otherwise phones jump to the box and open the keyboard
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
const noLines = () => say('السوني ما يدعم ترك سطر، استخدم زر فاصل');
bio.addEventListener('beforeinput', e => {
  if (e.inputType !== 'insertLineBreak' && e.inputType !== 'insertParagraph') return;
  e.preventDefault(); if (matchMedia('(pointer:coarse)').matches) bio.blur(); noLines();
});
bio.addEventListener('input', () => {
  if (bio.value.includes('\n')) { const at = bio.selectionStart; bio.value = flat(bio.value); bio.setSelectionRange(at, at); noLines() }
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

// ---------- arranging: symbols, words and spaces as movable pieces ----------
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
  chips.replaceChildren(...t.map((s, i) => {
    const b = document.createElement('button'); b.dataset.i = i; b.setAttribute('aria-pressed', i === picked);
    b.textContent = /\s/.test(s) ? '␣' : s;
    b.setAttribute('aria-label', NAMES.get(s) || (s === ' ' ? 'مسافة' : s));
    if (/\s/.test(s)) b.className = 'ws';
    return b;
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
$('space').onclick = () => insert(' '); $('bar').onclick = () => insert(' | ');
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
  document.querySelectorAll('.copy.done').forEach(b => { b.classList.remove('done'); b.textContent = 'نســـخ' });
  button.classList.add('done'); button.textContent = 'تم النســـخ'; navigator.vibrate?.(10); say('الصقه في السوني، وعادي يطلع مربعات في الجوال');
  const box = button.closest('.panel,article'); box.classList.remove('sent'); void box.offsetWidth; box.classList.add('sent');
  clearTimeout(button.timer); button.timer = setTimeout(() => { button.classList.remove('done'); button.textContent = 'نســـخ' }, 3000);
}
$('copy').onclick = () => copy(bio.value, $('copy'));
let saved = store.get('saved', []).map(flat);
function card({ name, text }, remove) {
  const box = document.createElement('article'), row = document.createElement('div');
  const add = (to, tag, t, c = '') => { const e = document.createElement(tag); e.textContent = t; e.className = c; to.append(e); return e };
  add(box, 'h3', name); add(box, 'pre', text); box.append(row);
  const c = add(row, 'button', 'نســـخ', 'copy'); c.setAttribute('aria-label', 'نسخ ' + name); c.onclick = () => copy(text, c);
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
const SHORT = { co: 'أزرار', so: 'تواصل', lo: 'أجهزة', ke: 'أرقام' };
let tab = 'mi';
const plain = s => s.toLowerCase().replace(/[أإآ]/g, 'ا').replace(/ة/g, 'ه').replace(/ى/g, 'ي').replace(/[ً-ْ]/g, '');
const el = (tag, text) => { const e = document.createElement(tag); e.textContent = text; return e };
// a tapped symbol travels up into the bio
function fly(b) {
  if (calm.matches || sorting) return;
  const a = b.getBoundingClientRect(), z = bio.getBoundingClientRect(); if (z.bottom < 0) return;
  const c = b.cloneNode(true); c.removeAttribute('title'); c.setAttribute('aria-hidden', 'true'); c.tabIndex = -1; c.className = 'fly';
  c.style.cssText = `left:${a.left}px;top:${a.top}px;width:${a.width}px;height:${a.height}px;font-size:${getComputedStyle(b).fontSize}`;
  document.body.append(c);
  const x = z.left + z.width / 2 - a.left - a.width / 2, y = z.top + z.height / 2 - a.top - a.height / 2;
  c.animate([{ transform: 'none', opacity: 1 }, { transform: `translate(${x * .55}px,${y * .75}px) scale(1.15)`, opacity: .9, offset: .5 }, { transform: `translate(${x}px,${y}px) scale(.5)`, opacity: 0 }],
    { duration: 420, easing: 'cubic-bezier(.3,.7,.3,1)' }).onfinish = () => c.remove();
}
function symbol([h, name]) {
  const b = el('button', ch(h)); b.title = name; b.setAttribute('aria-label', name);
  b.className = (WIDE.has(h) ? 'w' : '') + (DARK.has(h) ? ' dark' : '');
  b.onclick = () => { fly(b); insert(ch(h)); if (document.activeElement === $('q')) $('q').blur() };
  return b;
}
function drawGrid() {
  const words = plain($('q').value).split(/\s+/).filter(Boolean), group = GROUPS.find(g => g.id === tab);
  const items = words.length ? ALL.filter(i => { const t = plain(i[1] + ' ' + i[2]); return words.every(w => t.includes(w)) }) : group.items;
  $('name').textContent = words.length ? 'نتائج البحث' : '';
  $('grid').replaceChildren(...items.map(symbol));
  if (!items.length) $('grid').append(el('p', 'ما لقينا رمز بهذا الاسم، جرّب كأس أو قلب'));
  for (const b of $('tabs').children) b.setAttribute('aria-pressed', !words.length && b.dataset.id === tab);
}
$('tabs').append(...GROUPS.map(g => {
  const b = el('button', ''); b.append(el('i', ch(FACE[g.id] || g.items[0][0])), el('span', SHORT[g.id] || g.name)); b.dataset.id = g.id; b.setAttribute('aria-label', g.name);
  b.onclick = () => {
    const same = tab === g.id && !$('q').value; tab = g.id; $('q').value = ''; if (!same) drawGrid();
    if (!calm.matches && !same) $('grid').animate([{ opacity: 0, transform: 'translateY(8px)' }, { opacity: 1, transform: 'none' }], { duration: 280, easing: 'cubic-bezier(.2,.8,.2,1)' });
    const top = $('picker').offsetTop - $('editor').offsetHeight; if (scrollY > top) scrollTo({ top, behavior: calm.matches ? 'auto' : 'smooth' });
  };
  return b;
}));
$('q').addEventListener('input', drawGrid);
// on phones the keyboard leaves little room, so the search moves to the top while typing
$('q').addEventListener('focus', () => { if (matchMedia('(max-width:640px)').matches) setTimeout(() => $('q').scrollIntoView({ block: 'start', behavior: calm.matches ? 'auto' : 'smooth' }), 250) });

// touching or scrolling anything outside a text box puts the phone keyboard away
const typing = () => [bio, $('q')].find(e => e === document.activeElement);
for (const type of ['pointerup', 'pointercancel']) document.addEventListener(type, e => {
  if (!typing() || e.target.closest?.('.field,.find')) return;
  setTimeout(() => typing()?.blur(), 60);   // after the tap itself has done its work
});
document.addEventListener('keydown', e => { if (e.key === 'Escape') typing()?.blur() });

// ---------- start ----------
try { localStorage.removeItem('psnbio.draft'); shown = bio.value = flat(sessionStorage.getItem('psnbio.now') || '') } catch {}
sel = [shown.length, shown.length];
let mood = 0;
const rise = (e, i) => calm.matches || e.animate([{ opacity: 0, transform: 'translateY(14px)' }, { opacity: 1, transform: 'none' }], { duration: 420, delay: i * 30, fill: 'backwards', easing: 'cubic-bezier(.2,.8,.2,1)' });
function drawReady() {
  $('ready').replaceChildren(...DESIGNS[mood][1].map(([name, text]) => card({ name, text: make(text) })));
  const full = DESIGNS[mood][0] === 'مليانة'; $('ready').classList.toggle('full', full);
  $('sub').textContent = full ? 'أكثر من 120 رمز ورا بعض تعبّي النبذة كاملة' : 'كل نبذة مرتبة على سطر واحد مثل ما يعرضها السوني';
  [...$('moods').children].forEach((b, i) => b.setAttribute('aria-pressed', i === mood));
}
$('moods').append(...DESIGNS.map(([name], i) => {
  const b = el('button', name); b.onclick = () => { if (i === mood) return; mood = i; drawReady(); [...$('ready').children].forEach(rise) }; return b;
}));
drawReady();
drawSaved(); drawGrid(); refresh();
$('year').textContent = Math.max(2026, new Date().getFullYear());
if (!calm.matches) {
  const io = new IntersectionObserver(es => es.filter(e => e.isIntersecting).forEach((e, i) => {
    io.unobserve(e.target); e.target.animate([{ opacity: 0, transform: 'translateY(18px)' }, { opacity: 1, transform: 'none' }], { duration: 520, delay: i * 60, fill: 'backwards', easing: 'cubic-bezier(.2,.8,.2,1)' });
  }));
  document.querySelectorAll('#designs>h2,#ready article,footer>*').forEach(e => io.observe(e));
}
}
