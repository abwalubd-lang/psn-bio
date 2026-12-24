"""Draws every PlayStation symbol and writes symbols-font.css + symbols.js.

Usage: python3 tools/build.py FONTS_DIR
FONTS_DIR holds NotoSansSC.ttf, NotoSansArabic.ttf, NotoSansThai.ttf (Google Fonts, OFL).
Needs: pip install fonttools brotli skia-pathops uharfbuzz

Shapes live on a 100x100 grid, y down. An icon is a list of (colour, path);
colour None means "same colour as the text".
"""
import base64, io, json, math, os, sys
import pathops, uharfbuzz as hb
from pathops import Path, PathOp, LineCap, LineJoin
from fontTools.svgLib.path import parse_path
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FONTS = sys.argv[1]
CODES = json.load(open(HERE + '/codes.json')); SVG = json.load(open(HERE + '/icons.json'))

# ---------- drawing helpers ----------
def D(d):
    p = Path(); parse_path(d, p.getPen(glyphSet=None)); return p
def op(a, b, o): return pathops.op(a, b, o, fix_winding=True)
def U(*ps):
    r = Path()
    for p in ps: r = op(r, p, PathOp.UNION)
    return r
def X(a, *bs):
    for b in bs: a = op(a, b, PathOp.DIFFERENCE)
    return a
def I(a, b): return op(a, b, PathOp.INTERSECTION)
def M(p, s=1, x=0, y=0, rot=0, sx=None, sy=None):
    """scale/rotate around the centre 50,50 then move"""
    a = math.radians(rot); sx = s if sx is None else sx; sy = s if sy is None else sy
    A, B, Cc, E = sx*math.cos(a), sx*math.sin(a), -sy*math.sin(a), sy*math.cos(a)
    out = Path()
    p.draw(TransformPen(out.getPen(glyphSet=None), (A, B, Cc, E, 50+x-50*A-50*Cc, 50+y-50*B-50*E)))
    return out
def ML(layers, *a, **k): return [(c, M(p, *a, **k)) for c, p in layers]
def fit(p, x, y, w, h):
    l, t, r, b = p.bounds; s = min(w/(r-l), h/(b-t)); out = Path()
    p.draw(TransformPen(out.getPen(glyphSet=None), (s, 0, 0, s, x+(w-s*(r-l))/2-s*l, y+(h-s*(b-t))/2-s*t)))
    return out
def ico(n, x=8, y=8, w=84, h=84): return fit(D(SVG[n]), x, y, w, h)
def R(x, y, w, h, r=0):
    if not r: return D(f'M{x} {y}h{w}v{h}h{-w}z')
    return D(f'M{x+r} {y}h{w-2*r}a{r} {r} 0 0 1 {r} {r}v{h-2*r}a{r} {r} 0 0 1 {-r} {r}h{-(w-2*r)}a{r} {r} 0 0 1 {-r} {-r}v{-(h-2*r)}a{r} {r} 0 0 1 {r} {-r}z')
def EL(x, y, a, b): return D(f'M{x-a} {y}a{a} {b} 0 1 1 {2*a} 0a{a} {b} 0 1 1 {-2*a} 0z')
def C(x, y, r): return EL(x, y, r, r)
def P(s): return D('M' + s.replace(' ', 'L') + 'z')
def S(d, w=6, cap='r'):
    p = D(d); p.stroke(w, LineCap.ROUND_CAP if cap == 'r' else LineCap.BUTT_CAP, LineJoin.ROUND_JOIN if cap == 'r' else LineJoin.MITER_JOIN, 8)
    p.convertConicsToQuads(); return U(p)
def O(x, y, r, w): return X(C(x, y, r+w/2), C(x, y, r-w/2))
def box(x, y, w, h, t=5, r=0): return X(R(x, y, w, h, r), R(x+t, y+t, w-2*t, h-2*t, max(0, r-t)))
def fat(p, w):
    q = Path(p); q.stroke(w, LineCap.ROUND_CAP, LineJoin.ROUND_JOIN, 4); q.convertConicsToQuads(); return U(p, q)
_f = {}
def T(text, x, y, w, h, font='NotoSansSC', wght=700, raw=False):
    """text fitted in a box; raw=True keeps the glyph's own place in the em square"""
    k = (font, wght)
    if k not in _f:
        f = hb.Font(hb.Face(hb.Blob.from_file_path(f'{FONTS}/{font}.ttf'))); f.set_variations({'wght': wght}); _f[k] = f
    f = _f[k]; b = hb.Buffer(); b.add_str(text); b.guess_segment_properties(); hb.shape(f, b)
    out = Path(); pen = out.getPen(glyphSet=None); cx = 0; e = f.face.upem
    for i, q in zip(b.glyph_infos, b.glyph_positions):
        assert i.codepoint, 'no glyph for ' + text
        f.draw_glyph_with_pen(i.codepoint, TransformPen(pen, (100/e, 0, 0, -100/e, (cx+q.x_offset)*100/e, 88-q.y_offset*100/e))); cx += q.x_advance
    out = U(out)
    return out if raw else fit(out, x, y, w, h)

W, K = '#ffffff', '#15171a'
GR, DK, MID = '#b9bbbe', '#36383b', '#8e9196'
fg = lambda *p: [(None, U(*p))]

# ---------- shared parts ----------
def lockp(x, y, w): return U(R(x, y+w*.45, w, w*.78, w*.1), S(f'M{x+w*.22} {y+w*.5}V{y+w*.3}a{w*.28} {w*.28} 0 0 1 {w*.56} 0V{y+w*.5}', w*.15, 'b'))
def lock(x, y, w): return X(lockp(x, y, w), C(x+w/2, y+w*.78, w*.11), R(x+w*.46, y+w*.8, w*.08, w*.2))
def with_lock(layers, x=62, y=52, w=30):
    halo = fat(lockp(x, y, w), 6)
    return [(c, X(p, halo)) for c, p in layers] + [(None, lock(x, y, w))]
PAD = D('M28 28C34 28 36 32 40 32H60C64 32 66 28 72 28C84 28 95 56 95 70C95 83 81 83 75 72C71 64 68 62 62 62H38C32 62 29 64 25 72C19 83 5 83 5 70C5 56 16 28 28 28Z')
def pad(x, y, w): return fit(PAD, x, y, w, w)
LOGO = lambda x, y, w: ico('playstation', x, y, w, w)
def face(x, y, w):
    q = w/100
    return X(R(x, y, w, w, 20*q), EL(x+32*q, y+36*q, 6*q, 9*q), EL(x+68*q, y+36*q, 6*q, 9*q), S(f'M{x+22*q} {y+60*q}Q{x+50*q} {y+92*q} {x+78*q} {y+60*q}', 8*q))
def star(cx, cy, r, inner=.4, n=5):
    return P(' '.join(f'{cx+(r if i%2==0 else r*inner)*math.sin(math.pi*i/n):.3f},{cy-(r if i%2==0 else r*inner)*math.cos(math.pi*i/n):.3f}' for i in range(2*n)))
def spark(x, y, r): return D(f'M{x} {y-r}Q{x+r*.15} {y-r*.15} {x+r} {y}Q{x+r*.15} {y+r*.15} {x} {y+r}Q{x-r*.15} {y+r*.15} {x-r} {y}Q{x-r*.15} {y-r*.15} {x} {y-r}Z')
HEART = D('M50 90C44 82 8 58 8 34C8 18 19 10 30 10C40 10 47 16 50 24C53 16 60 10 70 10C81 10 92 18 92 34C92 58 56 82 50 90Z')
CLOUD = D('M22 78C10 78 3 70 3 60C3 50 11 43 20 43C22 28 35 18 49 18C64 18 76 28 79 43C90 43 97 51 97 61C97 71 89 78 79 78Z')
def plusbody(): return U(R(33, 8, 34, 84, 7), R(8, 33, 84, 34, 7))
def plusmarks():
    return U(X(P('50,14 61,32 39,32'), P('50,19.5 56,29 44,29')), box(16, 42, 16, 16, 3), O(76, 50, 7, 3), S('M43 69L57 83M57 69L43 83', 3.4, 'b'))
def goldplus(s=1, x=0, y=0):
    b = M(plusbody(), .95, rot=12); m = M(plusmarks(), .95, rot=12)
    return ML([('#b97a08', U(b, M(b, x=-3, y=4), M(b, x=-1.5, y=2))), ('#f8c22d', b), ('#8a5a00', m)], s, x, y)
NOW = D('M24 14Q16 14 15 25Q11 50 15 75Q16 86 27 85Q62 80 84 58Q91 50 84 42Q60 18 24 14Z')
def now(s=1, x=0, y=0): return ML([('#0d8fd8', NOW), ('#39c0f0', I(NOW, P('0,0 100,0 100,30 0,72'))), (W, LOGO(24, 27, 46))], s, x, y)
def stick(ch=None, arrow=None):
    s, y = (1, 0) if arrow is None else (.76, 8)
    l = [(MID, U(D('M31 55V74Q31 90 50 90Q69 90 69 74V55Z'), EL(50, 48, 42, 30))), (GR, U(EL(50, 41, 42, 30), D('M34 74V72Q50 78 66 72V76Q66 88 50 88Q34 88 34 76Z')))]
    if ch: l.append((DK, T(ch, 32, 24, 36, 34)))
    l = ML(l, s, 0, y)
    if arrow is not None:
        a = math.radians(arrow); d = 40 if arrow % 90 == 0 else 42
        ar = M(P('50,34 66,52 56,52 56,66 44,66 44,52 34,52'), .85, x=d*math.sin(a), y=y-1-d*math.cos(a)*(.98), rot=arrow)
        h = fat(ar, 6); l = [(c, X(p, h)) for c, p in l] + [(GR, ar)]
    return l
def key(p): return [(GR, R(7, 18, 86, 64, 12)), (DK, p)]
def btn(p): return [(GR, C(50, 50, 42)), (DK, p)]
def chip(t, bg, col, w=62, x=None): # small label
    x = (180-w)/2; return [(bg, R(x, 27, w, 46, 9)), (col, T(t, x+7, 34, w-14, 32))]
def lpill(p, bg, col): return [(bg, R(5, 22, 170, 56, 10)), (col, p)]
def wide(n, x=8, w=164): return fit(D(SVG[n]), x, 24, w, 52)
def ps_only(x, w): # "PS" cut out of the PS4 wordmark
    p = wide('playstation4', 0, 160); l, t, r, b = p.bounds
    return fit(I(p, R(l, t, (r-l)*PSCUT, b-t)), x, 24, w, 52)
PSCUT = .615
def burst(t=None, font='NotoSansSC'):
    b = star(50, 50, 48, .84, 20)
    return fg(b if t is None else X(b, T(t, 20, 31, 60, 38, font, 800)))
def seal(col, p, ring=None): return ([(ring, C(50, 50, 42)), (W, C(50, 50, 35))] if ring else [(col, C(50, 50, 42))]) + [(K if ring else W, p)]
def dashes(*lines, w=2.4):
    out = []
    for x1, y1, x2, y2 in lines:
        L = math.hypot(x2-x1, y2-y1); n = max(3, round(L/8)) ; n += 1-n % 2; dx, dy = (x2-x1)/n, (y2-y1)/n
        for i in range(0, n, 2): out.append(S(f'M{x1+dx*i} {y1+dy*i}L{x1+dx*(i+1)} {y1+dy*(i+1)}', w, 'b'))
    return U(*out)
def dbox(x, y, w, h): return dashes((x, y, x+w, y), (x+w, y, x+w, y+h), (x+w, y+h, x, y+h), (x, y+h, x, y))
FR = dbox(10, 10, 80, 80)
def ringctl(small, dots): # dotted dial with a small circle on one side
    seg = O(50, 50, 24, 13)
    for i in range(8): seg = X(seg, M(R(48.4, 5, 3.2, 28), rot=i*45+22.5))
    dx, dy = {'l': (-1, 0), 'r': (1, 0), 'u': (0, -1), 'd': (0, 1)}[small]
    seg = M(seg, x=-dx*8, y=-dy*8); k = (50+dx*32, 50+dy*32)
    pos = [(84, 12)] if dots == 1 else ([(84, 12), (84, 26)] if small in 'ud' else [(70, 10), (84, 10)])
    return fg(X(seg, C(*k, 15)), O(*k, 9, 5), *[C(a, b, 4.8) for a, b in pos])
def hexcube():
    return fg(P('48,48 48,95 9,74 9,29'), P('52,48 52,95 91,74 91,29'), P('50,5 89,25.5 50,45 11,25.5'))
def arc(cx, cy, r, a1, a2, w=6, cap='r'):
    f = lambda a: (cx+r*math.cos(math.radians(a)), cy+r*math.sin(math.radians(a))); A, B = f(a1), f(a2)
    return S(f'M{A[0]} {A[1]}A{r} {r} 0 {int(abs(a2-a1)>180)} {int(a2>a1)} {B[0]} {B[1]}', w, cap)
def squares(kind):
    a = [R(6, 6, 42, 42), R(52, 6, 42, 42), R(6, 52, 42, 42), R(52, 52, 42, 42)]
    if kind: a[0] = box(6, 6, 42, 42, 6); a[3] = box(52, 52, 42, 42, 6)
    return U(*a)
def disc(col):
    if not col: return fg(X(C(50, 50, 40), C(50, 50, 7)))
    d = C(50, 50, 40); return [('#a9adb2', d), ('#eef0f2', I(d, U(P('50,50 20,0 62,0'), P('50,50 80,100 38,100')))), ('#6d7278', C(50, 50, 14)), ('#e8eaed', C(50, 50, 9)), ('#30343a', C(50, 50, 5))]
def cyl(): return U(X(D('M18 22V78C18 95 82 95 82 78V22Z'), D('M18 26C18 42 82 42 82 26V31C82 47 18 47 18 31Z')), EL(50, 21, 32, 12))
def gauge(flip):
    p = U(arc(50, 50, 38, -90, 25, 5.5), M(P('50,38 63,58 37,58'), x=35, y=22, rot=205), S('M28 64L58 46', 7), *[M(R(47.5, 8, 5, 9), rot=a) for a in range(135, 341, 23)], C(50, 12, 6.5))
    return fg((p if not flip else U(arc(50, 50, 38, -90, -205, 5.5), C(50, 12, 6.5), S('M28 64L58 46', 7), *[M(R(47.5, 8, 5, 9), rot=a) for a in range(20, 160, 23)])))
def person(x, y, w): return fit(U(C(50, 28, 22), D('M8 92C8 66 26 56 50 56C74 56 92 66 92 92Z')), x, y, w, w)
def pyramid(hi):
    out = []
    for i, (a, b) in enumerate([(8, 30), (34, 52), (56, 72), (76, 92)]):
        h = lambda y: (y-8)*.56
        out.append((None if i == hi else MID, P(f'{50-h(a)},{a} {50+h(a)+.01},{a} {50+h(b)},{b} {50-h(b)},{b}')))
    return out
def film(inner):
    b = R(5, 20, 90, 60, 3); holes = [R(x, y, 7, 8, 2) for x in (10, 83) for y in (27, 46, 65)]
    return fg(X(b, *holes, R(23, 27, 54, 46)))
def filmopen():
    b = U(R(5, 18, 20, 64, 2), R(75, 18, 20, 64, 2), R(20, 24, 60, 6), R(20, 70, 60, 6)); return fg(X(b, *[R(x, y, 7, 9, 2) for x in (4, 14.5, 78.5, 89) for y in (25, 45, 65)]))
def pic(): return U(S('M66 84H12V16H88V60', 7, 'b'), S('M14 60L36 36L54 52L68 40L86 54', 7, 'b'), P('72,70 92,70 72,90'))
TV = lambda: U(R(6, 28, 88, 56, 7), S('M34 12L50 30L66 12', 6), P('18,82 34,82 22,96'), P('82,82 66,82 78,96'))
def bubble(x, y, w, tail=1):
    p = D('M20 8H80Q94 8 94 22V52Q94 66 80 66H58L36 92V66H20Q6 66 6 52V22Q6 8 20 8Z')
    return fit(M(p, sx=tail, sy=1), x, y, w, w)
KEYS = lambda x, y, w: X(R(x, y, w, w*.6, w*.05), *[R(x+w*(.1+.17*i), y+w*(.1+.15*j), w*.1, w*.09) for i in range(5) for j in range(2)], R(x+w*.25, y+w*.41, w*.5, w*.09))
MOUSE = lambda x, y, w: X(R(x, y, w, w*1.5, w*.48), R(x+w*.44, y, w*.12, w*.6), R(x, y+w*.56, w, w*.1))
def mask(x, y, w): # ninja head
    q = X(D('M50 6C78 6 92 32 92 60C92 80 88 92 80 94H20C12 92 8 80 8 60C8 32 22 6 50 6Z'), R(18, 40, 64, 27, 13)); q = U(q, EL(36, 53, 5.5, 8), EL(64, 53, 5.5, 8)); return fit(q, x, y, w, w)
def vr(): return X(D('M6 58C2 40 20 26 44 28C66 30 78 44 76 58C74 74 62 80 48 78C44 70 34 70 30 77C16 76 8 68 6 58Z'), C(20, 52, 3.5), C(56, 60, 3.5), C(27, 66, 3.5), C(62, 44, 3)), S('M36 21Q74 16 92 56', 8)
def vr2(): return U(X(D('M8 44L56 40Q66 40 64 52L58 72Q54 82 42 82H26Q16 82 14 72Z'), D('M17 52L55 48L50 68Q48 74 40 74H28Q23 74 22 70Z')), S('M26 38L40 18L92 46M62 48L90 48', 6.5), R(28, 58, 12, 6, 2))
def trophy(c1, c2, c3):
    cup = D('M24 8H76C76 40 70 56 56 62V74H44V62C30 56 24 40 24 8Z'); h = U(S('M25 16H9C9 36 18 46 32 48', 5.5), S('M75 16H91C91 36 82 46 68 48', 5.5)); base = U(P('42,72 58,72 64,84 36,84'), R(27, 84, 46, 10, 2))
    body = U(cup, base); m = U(X(P('43,17 50,28 36,28'), P('43,20.5 46.4,26 39.6,26')), box(53, 18, 10, 10, 2), S('M38 35L47 44M47 35L38 44', 2.2, 'b'), O(58, 39.5, 4.6, 2))
    return [(c2, U(h, body)), (c1, I(body, R(0, 0, 52, 100))), (c3, U(I(cup, R(29, 8, 5, 60)), I(base, R(32, 84, 8, 10)))), (c3 if c1 == '#2b2e33' else c2, I(m, R(0, 0, 52, 100))), (c3, I(m, R(52, 0, 48, 100)))]
def spk(n):
    return fg(P('8,32 24,32 44,10 44,90 24,68 8,68'), *[arc(38, 50, 22+14*i, -42, 42, 6.5) for i in range(n)])
def pills(n): return [(None, U(*[box(30, y, 40, 24, 5, 12) for y in (8, 38, 68)]))] + ([(MID, U(*[R(35, y+5, 30, 14, 7) for y in (68, 38, 8)[:n]]))] if n else [])
def batt(n): return fg(box(14, 24, 82, 52, 6), R(4, 40, 10, 20), *[R(73-19*i, 36, 14, 28) for i in range(n)])
def hand(x, y, w): return fit(D('M38 6Q46 6 46 14V48L78 56Q90 60 88 72L82 98H40L12 70Q8 62 16 60L30 64V14Q30 6 38 6Z'), x, y, w, w*1.05)
def touch(tap=False):
    h = hand(36, 40, 46); b = R(6, 14, 74 if tap else 88, 46, 7); r = X(b, fat(h, 7))
    if tap: r = X(b, fat(M(h, x=12, y=2), 7)); return U(r, M(h, x=12, y=2), S('M50 24L52 30M63 20V27M76 24L73 30', 5))
    return U(r, h)
def eye(): return X(D('M2 50Q26 14 50 14Q74 14 98 50Q74 86 50 86Q26 86 2 50Z'), O(50, 50, 24, 9), S('M10 8L96 88', 12)), S('M10 12L92 88', 6)
BELL = D('M50 8Q56 8 56 14Q76 18 76 42V62L88 76V80H12V76L24 62V42Q24 18 44 14Q44 8 50 8ZM38 84H62Q60 95 50 95Q40 95 38 84Z')
def leaf(fill):
    o = D('M14 92L18 76C2 36 40 12 90 8C92 60 66 92 28 82L24 94Z'); b = P('60,26 34,54 50,54 42,76 70,46 54,46')
    return X(o, b) if fill else U(X(o, D('M27 73C16 40 46 22 81 17C81 56 60 80 27 73Z')), M(b, .8))
SHIELD = D('M50 5L90 18V48C90 72 72 88 50 96C28 88 10 72 10 48V18Z')
def shopface(x, y, w):
    q = w/100; return X(R(x, y, w, w, 16*q), S(f'M{x+10*q} {y+38*q}q13 16 26 0q13 16 26 0q13 16 26 0'.replace('13 16 26', f'{13*q} {16*q} {26*q}'), 7*q), EL(x+34*q, y+70*q, 9*q, 9*q), EL(x+66*q, y+70*q, 9*q, 9*q))
def swirl(ring, logo, spk_):
    seg = [arc(56, 52, 38, a, b, 6, 'b') for a, b in ((-150, -60), (-61, 30), (29, 125))]; tail = arc(56, 52, 38, 124, 178, 4, 'b'); s = spark(17, 28, 16); h = fat(s, 5)
    return [(c, X(p, h)) for c, p in zip(ring, seg)] + [(ring[0], X(tail, h)), (spk_, s), (logo, LOGO(33, 28, 46))]

L = {}  # id -> (Arabic name, extra search words, layers, advance)
def add(i, name, kw, layers, adv=100): L[i] = (name, kw, layers, adv)

# ---------- social ----------
tile = lambda c: (c, R(3, 3, 94, 94, 16))
add('so1', 'ديسكورد ملون', 'discord', [tile('#5865f2'), (W, ico('discord', 15, 15, 70, 70))])
add('so2', 'يوتيوب ملون', 'youtube', [('#ff0000', R(5, 19, 90, 62, 16)), (W, P('41,35 66,50 41,65'))])
add('so3', 'تويتر ملون', 'twitter x', [tile('#1da1f2'), (W, ico('twitter', 17, 17, 66, 66))])
add('so4', 'تويتش ملون', 'twitch', [tile('#9146ff'), (W, ico('twitch', 17, 15, 66, 70))])
add('so5', 'سبوتيفاي ملون', 'spotify music موسيقى', [('#1ed760', ico('spotify'))])
NOTE = D('M34 24L74 14V66A12 10 0 1 1 66 57V32L42 38V74A12 10 0 1 1 34 65Z')
add('so6', 'ابل ميوزك ملون', 'apple music موسيقى', [tile('#fa3350'), (W, NOTE)])
EA = X(C(50, 50, 42), ico('ea', 17, 17, 66, 66)); add('so7', 'EA ملون', 'ea play', [('#ff4747', EA)])
add('so8', 'EA مقفل', 'ea play lock قفل', with_lock([('#ff4747', M(EA, .82, -7, -8))]))
UB = P('8,24 92,24 76,76 8,76'); UT = T('U+', 16, 34, 52, 32, wght=900)
add('so9', 'يوبيسوفت+ ملون', 'ubisoft plus', [('#0a70f0', UB), (W, UT)])
add('so10', 'يوبيسوفت+ مقفل', 'ubisoft plus lock قفل', with_lock([('#0a70f0', M(UB, .88, 0, -10)), (W, M(UT, .88, 0, -10))], 66))
add('so11', 'ديسكورد', 'discord', fg(ico('discord', 4, 4, 92, 92))); add('so12', 'يوتيوب', 'youtube', fg(ico('youtube', 4, 4, 92, 92)))
add('so13', 'تويتر', 'twitter x', fg(ico('twitter'))); add('so14', 'تويتش', 'twitch', fg(ico('twitch')))
add('so15', 'سبوتيفاي', 'spotify music موسيقى', fg(ico('spotify'))); add('so16', 'ابل ميوزك', 'apple music موسيقى', fg(X(R(3, 3, 94, 94, 22), NOTE)))
add('so17', 'EA', 'ea play', fg(EA)); add('so18', 'ديلي موشن', 'dailymotion d', [(W, R(3, 3, 94, 94)), (K, T('d', 24, 14, 52, 70, wght=900))])
add('so19', 'يوبيسوفت+', 'ubisoft plus', fg(X(UB, UT)))
add('so20', 'يوستريم', 'ustream u', fg(X(R(14, 8, 72, 84, 9), S('M36 8V56Q36 76 52 76Q66 76 66 56V8', 13, 'b'))))
def gta(col):
    t = T('gta', 6, 34, 72, 54, wght=900); p = U(R(76, 8, 10, 32), R(65, 19, 32, 10))
    return [(K, U(fat(t, 9), fat(p, 7))), (W, t), (col, p)]
add('so21', 'GTA+ رمادي', 'gta rockstar قراند', gta('#9a9da1')); add('so22', 'GTA+', 'gta rockstar قراند', gta('#fcb017'))
add('so23', 'GTA+ مقفل', 'gta rockstar lock قراند قفل', with_lock(ML(gta('#fcb017'), .86, -5, -8), 66, 56, 28))
# ---------- logos ----------
A = 180
add('lo1', 'شارة PC', 'pc بي سي', chip('PC', K, W, 86), A); add('lo2', 'PS2', 'playstation بلايستيشن', fg(fat(wide('playstation2'), 1.5)), A)
for i, n, t in (('lo3', 'playstationvita', 'PS Vita'), ('lo4', 'playstation3', 'PS3'), ('lo5', 'playstation4', 'PS4')): add(i, t+' بخلفية سوداء', 'playstation بلايستيشن', lpill(wide(n, 20, 140), K, W), A)
add('lo6', 'زر Fn', 'fn key', chip('Fn', GR, DK, 56), A); PSNN = U(ps_only(8, 108), S('M126 65V38L167 62V35', 6.5, 'b'))
add('lo7', 'PSN', 'playstation network', fg(PSNN), A); add('lo8', 'PSP', 'playstation portable', fg(fat(wide('playstationportable'), 1.5)), A)
add('lo9', 'PS Vita', 'playstation فيتا', fg(wide('playstationvita')), A); add('lo10', 'PS3', 'playstation بلايستيشن', fg(wide('playstation3')), A); add('lo11', 'PS4', 'playstation بلايستيشن', fg(wide('playstation4')), A)
add('lo12', 'كلمة PROFILE', 'profile بروفايل', chip('PROFILE', GR, DK, 156), A)
add('lo13', 'PS one', 'playstation ps1', fg(T('PS one', 10, 26, 160, 48)), A)
add('lo14', 'سوني إنترأكتيف', 'sony interactive entertainment sie', [('#8f959c', P('36,12 70,50 36,88 2,50')), ('#e3e6e9', U(P('36,12 53,31 19,69 2,50'), P('53,69 70,50 53,50 36,69')))] + fg(T('Sony', 76, 20, 36, 17), T('Interactive', 76, 41, 70, 15), T('Entertainment', 76, 60, 98, 17)), A)
HALF = P('0,0 98,0 82,100 0,100'); PILL = R(5, 22, 170, 56, 10)
add('lo15', 'PS5 و PS4', 'playstation بلايستيشن', [(K, PILL), (W, I(PILL, HALF)), (K, wide('playstation5', 13, 66)), (W, wide('playstation4', 100, 66))], A)
add('lo16', 'PS5 بخلفية بيضاء', 'playstation بلايستيشن', lpill(wide('playstation5', 20, 140), W, K), A); add('lo17', 'PS5', 'playstation بلايستيشن', fg(wide('playstation5')), A)
# ---------- ps icons ----------
add('ps1', 'بلايستيشن ستارز ملون', 'stars نجوم', swirl(['#5ec8e8', '#8f7df0', '#e58bd0'], None, '#8fd6e8')); add('ps2', 'بلايستيشن ستارز أزرق', 'stars نجوم', swirl(['#5ec8e8', '#8f7df0', '#e58bd0'], '#1f4fe0', '#8fd6e8'))
add('ps3', 'بلس ذهبي', 'ps plus بلايستيشن', goldplus()); UPC = C(77, 76, 21)
add('ps4', 'بلس ذهبي ترقية', 'ps plus upgrade', [(c, X(p, C(77, 76, 23))) for c, p in goldplus(.82, -8, -9)] + fg(O(77, 76, 16, 4), S('M77 86V67M71 72L77 66L83 72', 4)))
add('ps5', 'بلس مقفل', 'ps plus lock قفل', with_lock(goldplus(.85, -8, -8))); add('ps6', 'بلايستيشن ناو ملون', 'ps now', now()); add('ps7', 'بلايستيشن ناو مقفل', 'ps now lock قفل', with_lock(now(.84, -8, -8)))
BAG = P('20,30 78,26 86,86 14,92')
add('ps8', 'متجر سوني ملون', 'ps store shop ستور متجر', [('#f0703c', S('M37 34V22Q37 9 48 9Q60 9 61 22V33', 4.5)), ('#0d8fd8', BAG), ('#35b8ee', P('20,30 49,28 49,89 14,92')), (W, LOGO(29, 40, 42))])
add('ps9', 'شعار بلايستيشن أزرق', 'logo شعار', [('#4a93dc', C(50, 50, 44)), ('#76b4ea', I(C(50, 50, 44), P('0,0 100,0 0,100'))), (W, LOGO(23, 23, 54))])
add('ps10', 'بلايستيشن ستارز', 'stars نجوم', swirl([None]*3, None, None)); add('ps11', 'شعار بلايستيشن', 'playstation logo', fg(LOGO(4, 4, 92)))
add('ps12', 'بلس أبيض', 'ps plus', fg(X(M(plusbody(), .95, rot=12), M(plusmarks(), .95, rot=12)))); gp = goldplus(.5, 26, 24); cl = X(M(CLOUD, .9, -5, -10), M(PAD, .42, -5, -2))
add('ps13', 'سحابة بلس', 'cloud plus بث', [(None, X(cl, fat(gp[0][1], 6)))] + gp)
bulb = U(D('M46 26C61 26 70 36 70 48C70 58 62 62 60 70H32C30 62 22 58 22 48C22 36 31 26 46 26Z'), R(34, 74, 24, 10, 4)); pp = pad(62, 66, 34)
add('ps14', 'فكرة لعبة', 'idea lamp tips لمبة نصيحة', fg(X(bulb, fat(pp, 7)), pp, S('M46 8V16M18 18L23 24M74 18L69 24M6 46H12M80 46H86', 5)))
add('ps15', 'بلايستيشن ناو', 'ps now', fg(X(NOW, LOGO(24, 27, 46)))); add('ps16', 'متجر سوني', 'ps store shop ستور', fg(X(BAG, LOGO(29, 40, 42)), S('M37 30V22Q37 9 48 9Q60 9 61 22V29', 4.5))); add('ps17', 'دائرة بلايستيشن', 'logo شعار', fg(X(C(50, 50, 45), LOGO(21, 21, 58))))
# ---------- new ----------
add('ne1', 'مثلث يمين', 'play right سهم تشغيل', fg(P('28,14 78,50 28,86'))); add('ne2', 'مثلث يسار', 'left سهم', fg(P('72,14 22,50 72,86')))
add('ne3', 'معلومات', 'info', fg(X(C(50, 50, 42), C(50, 27, 7), D('M37 42H57V68H64V76H36V68H43V50H37Z')))); add('ne4', 'لمس اللوحة', 'touchpad tap', [(GR, touch())])
add('ne5', 'توفير الطاقة ملون', 'leaf eco ورقة', [('#4fce80', leaf(1))]); add('ne6', 'توفير الطاقة', 'leaf eco ورقة', fg(leaf(0))); add('ne9', 'سحابة ألعاب', 'cloud streaming بث', fg(X(CLOUD, M(PAD, .5, 0, 10))))
add('ne10', 'خطوط سريعة', 'speed lines سرعة', fg(P('88,16 92,24 40,50 74,46 78,54 14,88 10,80 60,54 24,58 20,50')))
# ---------- controller ----------
for i, t in enumerate('L1 L2 L3'.split()): add(f'co{i+2}', 'زر '+t, 'button يد', key(T(t, 20, 28, 60, 44)))
for i, t in enumerate('R1 R2 R3'.split()): add(f'co{i+6}', 'زر '+t, 'button يد', key(T(t, 20, 28, 60, 44)))
add('co1', 'عصا L', 'left stick انالوق', stick('L')); add('co5', 'عصا R', 'right stick انالوق', stick('R'))
add('co9', 'زر Create', 'share مشاركة', key(S('M50 34V58M24 40L36 62M76 40L64 62', 7, 'b'))); add('co10', 'زر Options', 'options خيارات قائمة', key(U(R(26, 32, 48, 6), R(26, 47, 48, 6), R(26, 62, 48, 6))))
add('co11', 'مربع', 'square button زر', btn(box(28, 28, 44, 44, 6))); add('co12', 'مثلث', 'triangle button زر', btn(S('M50 24L76 67H24Z', 6, 'b'))); add('co13', 'إكس', 'cross x button زر', btn(S('M30 30L70 70M70 30L30 70', 7, 'b'))); add('co14', 'دائرة', 'circle button زر', btn(O(50, 50, 23, 6)))
AR = P('50,32 74,58 26,58')
for i, n, r in ((15, 'فوق', 0), (16, 'يمين', 90), (17, 'تحت', 180), (18, 'يسار', 270)): add(f'co{i}', 'سهم '+n, 'dpad arrow direction', key(M(AR, x={90: 5, 270: -5}.get(r, 0), y={0: 3, 180: -3}.get(r, 0), rot=r)))
dp = D('M38 10Q38 5 43 5H57Q62 5 62 10V28L50 41L38 28Z'); add('co19', 'أسهم اليد', 'dpad directional اتجاهات', [(GR, U(*[M(dp, rot=a) for a in (0, 90, 180, 270)]))])
add('co20', 'زر PS', 'home button', btn(LOGO(22, 22, 56))); add('co21', 'لوحة اللمس', 'touchpad', [(GR, touch())]); add('co22', 'ضغط لوحة اللمس', 'touchpad press', [(GR, touch(True))])
dirs = [('فوق', 0), ('فوق يمين', 45), ('يمين', 90), ('تحت يمين', 135), ('تحت', 180), ('تحت يسار', 225), ('يسار', 270), ('فوق يسار', 315)]
for b, ch in ((23, 'R'), (31, 'L')):
    for i, (n, a) in enumerate(dirs): add(f'co{b+i}', f'عصا {ch} {n}', 'stick انالوق', stick(ch, a))
add('co39', 'عصا فاضية', 'stick انالوق', stick())
# ---------- keyboard ----------
for i in range(10): add(f'ke{i+1}', f'رقم {i}', 'number', fg(M(T(str(i), 25, 18, 50, 64), sx=.82, sy=1)))
add('ke11', 'حرف ḿ', 'letter m', fg(T('ḿ', 18, 14, 64, 68))); add('ke12', 'حرف ǹ', 'letter n', fg(T('ǹ', 22, 14, 56, 68)))
add('ke13', 'علامة تعجب', '!', fg(T('!', 30, 14, 40, 70))); add('ke14', 'علامة استفهام', '?', fg(T('?', 25, 14, 50, 70)))
add('ke15', 'نقطتين', ':', fg(R(45, 28, 10, 11), R(45, 56, 10, 11))); add('ke16', 'خطين عمودي', '|', fg(R(45, 16, 10, 24), R(45, 60, 10, 24))); add('ke17', 'ثلاث نقاط عمودية', 'dots', fg(R(45, 14, 10, 11), R(45, 44, 10, 11), R(45, 74, 10, 11)))
CM = P('45,56 56,56 56,68 49,82 43,82 46,68'); add('ke18', 'فاصلة منقوطة', ';', fg(R(45, 28, 11, 11), CM)); add('ke19', 'فاصلة', ',', fg(M(CM, 1.2, 0, 2))); add('ke20', 'فاصلة طويلة', ',', fg(P('44,44 60,44 58,62 50,86 40,86 44,64')))
add('ke21', 'نقطة', '.', fg(R(44, 50, 12, 13))); add('ke22', 'فاصلة علوية', "'", fg(M(CM, 1.1, 0, -45))); add('ke23', 'شرطة مائلة صغيرة', 'mark', fg(S('M42 14L60 28', 6))); add('ke24', 'حلقة صغيرة', 'ring degree', fg(O(50, 24, 9, 6))); add('ke25', 'قوس ابتسامة', 'smile curve', fg(S('M28 14Q50 42 72 14', 7)))
# ---------- system ----------
add('sy1', 'مكعب', 'cube box صندوق', hexcube()); add('sy2', 'إعدادات', 'settings gear ترس', fg(ico('cog', 4, 4, 92, 92)))
q = lambda x, y, w: T('?', x, y, w, w, wght=800)
add('sy3', 'مساعدة اللعب', 'game help سؤال', fg(X(arc(68, 34, 22, -185, 100, 13, 'b'), M(R(62, 0, 4, 80), rot=30)), q(56, 20, 26), X(R(8, 38, 44, 54, 9), fat(q(56, 20, 26), 1), R(26, 46, 8, 24), R(18, 54, 24, 8), C(21, 80, 5), C(39, 80, 5))))
pr = person(60, 56, 36); add('sy4', 'حماية الحساب', 'security shield درع امان', fg(X(M(SHIELD, .86, -8, -5), fat(pr, 7), S('M26 44L38 56L60 32', 7, 'b')), pr)); add('sy5', 'كرة أرضية', 'web globe internet انترنت', fg(ico('web')))
add('sy6', 'بث', 'broadcast live لايف', fg(arc(50, 46, 40, 118, 422, 6), arc(50, 46, 26, 130, 410, 6), R(43, 42, 14, 40, 3), R(47, 80, 6, 14)))
add('sy7', 'بث الشاشة', 'share screen broadcast', fg(C(30, 52, 6), P('30,62 42,88 18,88'), *[arc(30, 52, r, a, b, 6) for r in (13, 24) for a, b in ((-45, 45), (135, 225))], S('M50 30V14H70M80 14H94V30M94 42V60H78M68 60H62', 7, 'b')))
add('sy8', 'كاميرا', 'camera record تصوير فيديو', fg(O(50, 50, 41, 5), R(38, 40, 34, 24, 3), P('20,42 34,48 34,56 20,62'), R(44, 34, 16, 6)))
add('sy9', 'مربعات مختلفة', 'grid apps', fg(squares(1))); add('sy10', 'أربع مربعات', 'grid apps windows', fg(squares(0)))
for i, a, n in ((11, 'l', 1), (12, 'l', 2), (24, 'r', 1), (25, 'u', 1), (26, 'd', 1), (27, 'r', 2), (28, 'u', 2), (29, 'd', 2)): add(f'sy{i}', f'قرص تحكم {dict(l="يسار",r="يمين",u="فوق",d="تحت")[a]} {n}', 'access controller dial', ringctl(a, n))
add('sy13', 'تخزين', 'storage هارد', fg(cyl())); ub = fit(M(D(SVG['usb']), rot=90), 40, 62, 56, 34); add('sy14', 'تخزين USB', 'storage usb هارد', fg(X(M(cyl(), .85, -8, -8), fat(ub, 6)), ub))
add('sy15', 'قرص لعبة ملون', 'disc cd سيدي', disc(1)); add('sy16', 'قرص ملون مقفل', 'disc lock قفل سيدي', with_lock(ML(disc(1), .85, -7, -7), 66, 58, 27)); add('sy17', 'قرص لعبة', 'disc cd سيدي', disc(0)); add('sy18', 'قرص مقفل', 'disc lock قفل سيدي', with_lock(ML(disc(0), .85, -7, -7), 66, 58, 27))
gp2 = pad(2, 62, 46); add('sy19', 'مكتبة الألعاب', 'games grid', fg(X(M(squares(1), .82, 9, -8), fat(gp2, 7)), gp2)); add('sy20', 'رف', 'library shelf bookshelf مكتبة كتب', fg(box(8, 8, 84, 80, 7, 4), R(8, 45, 84, 6), R(14, 86, 10, 8), R(76, 86, 10, 8), *[R(x, y, 6, 22) for x in (22, 34, 46, 60, 72) for y in (20, 56)]))
add('sy21', 'سهم نازل', 'down arrow تحميل', fg(C(50, 14, 6), C(50, 36, 6), S('M28 56H72L50 86Z', 8, 'b'))); add('sy22', 'عداد سريع', 'speed gauge سرعة', gauge(0)); add('sy23', 'عداد بطيء', 'speed gauge سرعة', gauge(1))
add('sy30', 'سهولة الوصول', 'accessibility', fg(O(50, 50, 41, 8), C(50, 27, 7), S('M28 40L50 44L72 40M50 44V56M50 54L38 76M50 54L62 76', 8)))
add('sy31', 'يد تحكم وسؤال', 'controller help ps يد سوني', fg(pad(2, 8, 64), q(64, 52, 36))); add('sy32', 'يد تحكم', 'controller gamepad يد سوني', fg(PAD)); add('sy33', 'يد تحكم 2', 'controller gamepad يد سوني', fg(M(PAD, .94)))
add('sy34', 'كيبورد وماوس', 'keyboard mouse pc', fg(KEYS(4, 38, 66), MOUSE(76, 18, 20))); pb = pad(32, 44, 66); add('sy35', 'كيبورد وماوس ويد', 'keyboard mouse controller', fg(X(U(KEYS(4, 14, 66), MOUSE(76, 8, 18)), fat(pb, 7)), pb))
add('sy36', 'إضافة يد', 'add controller', fg(X(C(38, 50, 34), pad(16, 30, 44)), X(C(81, 50, 16), S('M72 50H90M81 41V59', 5, 'b'))))
add('sy37', 'نينجا', 'ninja mask قناع', fg(mask(4, 4, 92))); fl = D('M3 22Q27 6 50 20T97 22V80Q74 94 50 80T3 80Z'); add('sy38', 'علم نينجا', 'ninja flag راية', fg(X(fl, fat(mask(33, 33, 34), 0.5)), X(R(36, 44, 28, 14, 7), EL(44, 51, 2.5, 4), EL(56, 51, 2.5, 4))))
VER = [(W, C(50, 50, 45)), ('#1b86e8', C(50, 50, 41)), (W, C(50, 50, 34)), ('#1b86e8', S('M32 51L45 64L69 36', 9, 'b'))]
add('sy39', 'توثيق صغير', 'verified check صح موثق', ML(VER, .42, 18, -24)); add('sy40', 'توثيق', 'verified check صح موثق', VER)
add('sy41', 'وجه مبتسم', 'smile face سمايل', fg(face(5, 5, 90))); f2 = face(6, 36, 56); FF = U(X(face(40, 8, 52), fat(R(6, 36, 56, 56, 11), 7)), f2); add('sy42', 'وجهين مبتسمين', 'friends faces اصدقاء', fg(FF)); add('sy43', 'وجهين بإطار', 'friends faces frame اصدقاء', fg(box(4, 4, 92, 92, 5, 14), M(FF, .78)))
add('sy44', 'أفاتار ومتجر', 'avatar store faces', fg(X(face(6, 18, 44), fat(R(40, 42, 46, 46, 7), 6)), shopface(40, 42, 46), spark(84, 14, 10), spark(12, 82, 10)))
add('sy45', 'إضافة تفاعل', 'emoji add reaction سمايل', fg(O(44, 54, 34, 7), EL(32, 46, 4.5, 7), EL(56, 46, 4.5, 7), D('M26 60H62Q58 78 44 78Q30 78 26 60Z'), S('M88 8V32M76 20H100', 4, 'b'))); pr2 = pad(38, 26, 60); arw = P('2,42 30,42 30,30 52,50 30,70 30,58 2,58'); add('sy46', 'انضمام للعبة', 'join game دخول', fg(X(pr2, fat(arw, 7)), arw))
grp = ico('account-group', 3, 10, 94, 80); add('sy47', 'مجموعة', 'group party friends اصدقاء قروب', fg(grp)); add('sy48', 'مجموعة خاصة', 'private group lock قفل قروب', with_lock(fg(M(grp, .95, -2, -6)), 62, 54, 30))
add('sy49', 'رسالة', 'chat message دردشة', fg(bubble(14, 14, 72))); b1 = bubble(36, 8, 58); add('sy50', 'محادثة', 'chat messages دردشة', fg(b1, X(bubble(6, 44, 44, -1), fat(b1, 7))))
for i in range(4): add(f'sy{51+i}', f'هرم مستوى {4-i}', 'pyramid level', pyramid(i))
add('sy55', 'تلفزيون قديم', 'tv شاشة', fg(TV())); add('sy56', 'شاشة', 'tv monitor تلفزيون', fg(box(3, 14, 94, 60, 6), R(28, 80, 44, 6))); add('sy57', 'شريط فيديو', 'film video فلم', filmopen()); add('sy58', 'شريط فيديو 2', 'film video فلم', film(1)); add('sy59', 'صورة صغيرة', 'picture photo', fg(M(pic(), .68))); add('sy60', 'صورة', 'picture photo', fg(pic()))
add('sy61', 'ختم فاضي', 'badge burst نجمة', burst())
for i, (t, n) in enumerate([('NEO', ''), ('NOU', ''), ('NEU', ''), ('NY', ''), ('MOI', ''), ('ÚJ', '')]): add(f'sy{62+i}', f'ختم {t}', 'new badge جديد', burst(t))
add('sy68', 'ختم تايلندي', 'new badge جديد', burst('ใหม่', 'NotoSansThai')); add('sy69', 'ختم جديد', 'new badge عربي', burst('جديد', 'NotoSansArabic'))
geo = {71: [(50, 10, 50, 90)], 72: [(10, 50, 90, 50)], 73: [(36, 10, 36, 90), (64, 10, 64, 90)], 74: [(10, 36, 90, 36), (10, 64, 90, 64)], 75: None, 76: [(33, 90, 33, 40), (33, 40, 67, 40), (67, 40, 67, 90)], 77: [(33, 10, 33, 60), (33, 60, 67, 60), (67, 60, 67, 10)], 78: [(90, 33, 40, 33), (40, 33, 40, 67), (40, 67, 90, 67)], 79: [(34, 90, 34, 30), (34, 30, 90, 30)], 80: [(10, 30, 66, 30), (66, 30, 66, 90)], 81: [(34, 10, 34, 70), (34, 70, 90, 70)]}
gn = {71: 'مقسوم بالطول', 72: 'مقسوم بالعرض', 73: 'ثلاث أعمدة', 74: 'ثلاث صفوف', 75: 'داخل مربع', 76: 'مفتوح من تحت', 77: 'مفتوح من فوق', 78: 'مفتوح يمين', 79: 'زاوية فوق يسار', 80: 'زاوية فوق يمين', 81: 'زاوية تحت يسار'}
for i, l in geo.items(): add(f'sy{i}', 'مربع منقط '+gn[i], 'dashed square', fg(FR, dbox(28, 28, 44, 44) if l is None else dashes(*l)))
add('sy70', 'مربع منقط لا يساوي', 'not equal dashed', fg(FR, S('M28 48H72M28 62H72M60 36L40 76M30 26Q40 16 50 24T70 22', 3))); add('sy82', 'مربعين متداخلين', 'overlap dashed', fg(dbox(10, 10, 50, 50), dbox(40, 40, 50, 50))); add('sy83', 'شريط مقوس', 'curve bracket', fg(S('M14 88V64H86V88Q50 70 14 88Z', 3, 'b')))
# ---------- misc ----------
for i, n, c in ((1, 'أسود', ('#2b2e33', '#0c0d0f', '#767c85')), (2, 'برونزي', ('#d98a6c', '#a45a41', '#f3bda6')), (3, 'فضي', ('#a9b0b7', '#737a82', '#e4e8ec')), (4, 'ذهبي', ('#e3aa3c', '#a87616', '#ffe08a'))): add(f'mi{i}', 'كأس '+n, 'trophy تروفي كاس', trophy(*c))
add('mi5', 'كأس بلاتيني', 'trophy platinum تروفي كاس بلاتينيوم', [('#8f9aa6', U(D('M18 22C16 56 40 58 40 80L30 94H70L60 80C60 58 84 56 82 22C76 48 64 58 50 58C36 58 24 48 18 22Z'), R(26, 88, 48, 8, 2))), ('#d9e2ea', D('M18 22C16 56 40 58 40 80L30 94H44L48 58C34 58 24 48 18 22Z')), ('#1f86e0', C(50, 32, 27)), ('#6fd0ff', EL(50, 24, 20, 16)), (W, M(U(X(P('43,17 50,28 36,28'), P('43,20.5 46.4,26 39.6,26')), box(53, 18, 10, 10, 2), S('M38 35L47 44M47 35L38 44', 2.2, 'b'), O(58, 39.5, 4.6, 2)), 1.05, 0, 1.5))])
for i, n, w in ((6, 0, 'بدون صوت'), (7, 1, 'صوت منخفض'), (8, 2, 'صوت متوسط'), (9, 2, 'صوت متوسط 2'), (10, 3, 'صوت عالي')): add(f'mi{i}', w, 'sound volume speaker سماعة', spk(n))
ST = star(50, 54, 46); so = X(ST, star(50, 54, 35)); add('mi11', 'نجمة فاضية', 'star', fg(so)); add('mi12', 'نص نجمة', 'half star نجمه', fg(so, I(ST, R(0, 0, 50, 100)))); add('mi13', 'نجمة', 'star', fg(ST)); add('mi14', 'نجمة 2', 'star', fg(M(ST, .95))); add('mi15', 'نجمة رمادية', 'star', [(None, so), (MID, star(50, 54, 36))])
HO = X(HEART, M(HEART, .76, 0, -1)); add('mi16', 'قلب فاضي', 'heart love حب', fg(HO)); add('mi17', 'قلب ناقص', 'heart minus حب ازالة', fg(M(HEART, .85, -5, 6), R(80, 8, 18, 6))); add('mi18', 'قلب', 'heart love حب', fg(M(HEART, .85))); add('mi19', 'قلب كبير', 'heart love حب', fg(HEART)); n5 = now(.42, 25, 23); add('mi20', 'قلب بلايستيشن', 'heart ps now حب', [(None, X(M(HEART, .88, -5, -4), fat(n5[0][1], 5)))] + n5)
for i in range(4): add(f'mi{21+i}', f'مؤشر {i}', 'level lights', pills(i))
SL = P('18,34 66,34 58,54 4,54'); pc = pad(54, 48, 42); add('mi25', 'جهاز PS4', 'console سوني ps4', fg(X(SL, fat(pc, 6)), pc)); pc5 = pad(48, 60, 44); add('mi26', 'جهاز PS5', 'console سوني ps5', fg(X(D('M14 8L26 12V88L16 90Q18 50 14 8ZM56 6L46 12V88L58 90Q54 50 56 6Z'), fat(pc5, 6)), X(R(29, 15, 14, 72), fat(pc5, 6)), pc5))
for i in range(4): add(f'mi{27+i}', f'بطارية {i}', 'battery شحن', batt(i))
VR = U(*vr()); add('mi31', 'نظارة VR أزرق', 'vr2 virtual reality نظاره', [('#0f4fc4', R(3, 3, 94, 94, 10)), (W, M(VR, .82))]); add('mi32', 'نظارة VR', 'vr2 virtual reality نظاره', fg(VR)); add('mi33', 'نظارة VR قديمة', 'virtual reality نظاره', fg(vr2())); add('mi34', 'نظارتين VR', 'virtual reality نظاره', fg(M(VR, .52, -22, 18), M(vr2(), .52, 22, -20)))
add('mi35', 'قفل', 'lock private خاص', fg(lock(16, 4, 68))); add('mi36', 'هدف', 'target aim تصويب', [(GR, X(C(50, 50, 42), X(O(50, 50, 25, 7), S('M20 20L80 80M80 20L20 80', 10, 'b')))), (DK, C(50, 50, 7))]); add('mi37', 'خط متعرج', 'move draw n رسم', fg(S('M10 86L56 20Q60 34 54 50Q46 72 58 70Q72 66 92 46', 11)))
add('mi38', 'مخفي', 'hidden eye عين', fg(*eye())); add('mi39', 'ساعة', 'clock time وقت', fg(X(C(50, 50, 42), S('M50 22V52H30', 8, 'b')))); add('mi40', 'تحذير', 'warning alert تنبيه', [('#ffc933', S('M50 14L92 84H8Z', 8)), ('#ffc933', P('50,14 92,84 8,84')), (K, U(P('44,32 56,32 54,60 46,60'), C(50, 71, 5.5)))])
add('mi41', 'ممنوع', 'ban block حظر', fg(O(50, 50, 37, 11), S('M25 25L75 75', 11, 'b'))); add('mi42', 'جوال', 'phone mobile هاتف', fg(X(R(24, 3, 52, 94, 9), R(31, 14, 38, 68)))); add('mi43', 'جوال بالعرض', 'phone tablet', fg(box(6, 22, 88, 56, 9, 9))); add('mi44', 'جرس', 'bell notification تنبيه', fg(BELL)); add('mi45', 'جرس مغلق', 'bell mute تنبيه صامت', fg(X(BELL, S('M8 12L90 94', 15, 'b')), S('M8 12L88 92', 8, 'b')))
fc = lambda s, x, y, r: M(face(5, 5, 90), s, x, y, r); mid_ = fc(.44, 0, 6, 0); add('mi46', 'وجوه مجتمعة', 'party faces friends اصدقاء', fg(X(U(fc(.46, -26, -16, -18), fc(.46, 26, -16, 18)), fat(M(R(5, 5, 90, 90, 18), .44, 0, 6), 6)), mid_, X(EL(50, 76, 45, 17), EL(50, 73, 38, 11), fat(M(R(5, 5, 90, 90, 18), .44, 0, 6), 6))))
add('mi47', 'حرف fl', 'letters', fg(T('fl', 20, 16, 60, 68, wght=400))); add('mi48', 'حرف fi', 'letters', fg(T('fi', 20, 16, 60, 68, wght=400))); add('mi49', 'ثلاث نقاط', 'dots more', fg(C(18, 50, 9), C(50, 50, 9), C(82, 50, 9)))
SH = M(SHIELD, .88); add('mi50', 'درع المتجر', 'shield درع', fg(X(SH, R(26, 28, 48, 44, 9)), shopface(29, 29, 42), spark(90, 14, 9), spark(10, 86, 9)))
add('mi51', 'قلم وسطور', 'edit write كتابة', fg(R(4, 22, 62, 7), R(4, 38, 50, 7), R(4, 54, 38, 7), S('M56 40L88 76', 17), )); add('mi52', 'سماعة رأس', 'headset mic مايك', fg(S('M22 52V42Q22 10 50 10Q78 10 78 42V60Q76 84 56 88', 7), R(12, 42, 18, 28, 7), R(70, 42, 18, 28, 7), EL(52, 88, 9, 6))); add('mi53', 'شخص', 'person user حساب', fg(person(12, 10, 76))); add('mi54', 'صراخ', 'shout voice صوت', fg(X(C(34, 50, 28), P('36,50 70,30 70,70')), *[arc(34, 50, 30+12*i, -38, 38, 5.5) for i in range(1, 4)]))
add('mi55', 'لايك', 'like thumb اعجاب', fg(ico('thumb-up', 4, 4, 92, 92))); add('mi56', 'سهم وإكس', 'leave exit خروج', fg(P('4,42 24,42 24,28 46,50 24,72 24,58 4,58'), S('M52 28L94 72M94 28L52 72', 6, 'b'))); add('mi57', 'مجلد', 'folder ملف', fg(D('M6 20Q6 12 14 12H40L50 24H86Q94 24 94 32V80Q94 88 86 88H14Q6 88 6 80Z')))
add('mi58', 'منصة تتويج', 'podium winner crown تاج فوز المركز الاول', fg(X(D('M34 46H66V60H96V94H4V70H34Z'), T('1', 44, 52, 12, 20)), ico('crown', 30, 4, 40, 38))); add('mi59', 'تكرار', 'repeat loop اعادة', fg(P('4,46 20,24 36,46 26,46 26,64 58,64 66,74 14,74 14,46'), P('96,54 80,76 64,54 74,54 74,36 42,36 34,26 86,26 86,54'))); add('mi60', 'دبوس', 'pin تثبيت', fg(M(U(R(28, 4, 44, 14, 6), P('36,18 64,18 66,42 34,42'), D('M22 58Q24 42 50 42Q76 42 78 58Z'), P('45,58 55,58 50,100')), .95, rot=-40)))
add('mi61', 'دائرة زرقاء', 'blue circle ازرق', seal('#2f86ee', Path())); add('mi62', 'زائد أزرق', 'plus blue add', seal(0, S('M50 32V68M32 50H68', 7, 'b'), '#2f86ee')); add('mi63', 'ناقص برتقالي', 'minus orange', seal('#f2a030', R(30, 46, 40, 8))); add('mi64', 'ناقص بإطار برتقالي', 'minus orange', seal(0, R(33, 46, 34, 8), '#f2a030')); add('mi65', 'تعجب أحمر', 'error red خطا', seal('#d81f26', U(P('42,18 58,18 55,60 45,60'), C(50, 72, 7)))); add('mi66', 'فوق 19', 'age 19 rating عمر', seal(0, T('19', 25, 30, 50, 40, wght=800), '#d81f26')); add('mi67', 'دائرة خضراء', 'green online متصل اخضر', seal('#23ef87', Path()))
add('mi68', 'مستطيل أبيض', 'rectangle white', fg(R(3, 18, 94, 64))); add('mi69', 'شرطة', 'dash line خط', fg(R(12, 44, 76, 12))); add('mi70', 'صح', 'check done', fg(S('M10 56L36 82L92 18', 10, 'b'))); add('mi71', 'صح بدائرة', 'check done', fg(X(C(50, 50, 40), S('M31 50L45 64L70 35', 7, 'b'))))
# ---------- chinese: GB18030 private-use slots and the real characters they stand for ----------
CN = '2E81 20087 20089 200CC 2E84 3473 3447 2E88 2E8B 9FB4 359E 361A 360E 2E8C 2E97 396E 3918 9FB5 39CF 39DF 3A73 39D0 9FB6 9FB7 3B4E 3C6E 3CE0 2EA7 215D7 9FB8 2EAA 4056 415F 2EAE 4337 2EB3 2EB6 2EB7 2298F 43B1 43AC 2EBB 43DD 44D6 4661 464C 9FB9 4723 4729 477C 478D 2ECA 4947 497A 497D 4982 4983 4985 4986 499F 499B 49B7 49B6 9FBA 241FE 4CA3 4C9F 4CA0 4CA1 4C77 4CA2 4D13 4D14 4D15 4D16 4D17 4D18 4D19 4DAE 9FBB'.split()
missing = []
for i, h in enumerate(CN):
    try: add(f'cn{i+1}', f'رمز صيني {i+1}', 'chinese cn '+chr(int(h, 16)), fg(T(chr(int(h, 16)), 0, 0, 0, 0, wght=400, raw=True)))
    except AssertionError: missing.append((i+1, h))
if missing: print('no source glyph:', missing)
if __name__ == '__main__':
    print('undrawn:', sorted(set(CODES)-set(L)), 'extra:', sorted(set(L)-set(CODES)))
    names, glyphs, colr, pal, cmap, adv = ['.notdef', 'space'], {}, {}, [], {32: 'space'}, {}
    def glyph(p):
        tp = TTGlyphPen(None); p.draw(TransformPen(Cu2QuPen(tp, 1, reverse_direction=True), (10, 0, 0, -10, 0, 880))); return tp.glyph()
    for n in names: glyphs[n] = TTGlyphPen(None).glyph(); adv[n] = 300
    for i, (nm, kw, layers, a) in L.items():
        if i not in CODES: continue
        cp = int(CODES[i], 16); g = 'u%04X' % cp; names.append(g); cmap[cp] = g; adv[g] = a*10
        layers = [(c, p) for c, p in layers if len(list(p.segments))]
        glyphs[g] = glyph(U(*[p for _, p in layers]))
        if any(c for c, _ in layers):
            colr[g] = []
            for n, (c, p) in enumerate(layers):
                k = f'{g}.{n}'; names.append(k); glyphs[k] = glyph(p); adv[k] = a*10
                if c and c not in pal: pal.append(c)
                colr[g].append((k, pal.index(c) if c else 0xFFFF))
    fb = FontBuilder(1000, isTTF=True); fb.setupGlyphOrder(names); fb.setupCharacterMap(cmap); fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (adv[n], fb.font['glyf'][n].xMin if fb.font['glyf'][n].numberOfContours else 0) for n in names})
    fb.setupHorizontalHeader(ascent=900, descent=-140); fb.setupNameTable({'familyName': 'PSN Symbols', 'styleName': 'Regular'}); fb.setupOS2(sTypoAscender=900, sTypoDescender=-140, usWinAscent=900, usWinDescent=140); fb.setupPost()
    fb.setupCOLR(colr); fb.setupCPAL([[tuple(int(c[j:j+2], 16)/255 for j in (1, 3, 5))+(1,) for c in pal]])
    fb.font.flavor = 'woff2'; b = io.BytesIO(); fb.save(b)
    open(ROOT+'/symbols-font.css', 'w').write('/* made by tools/build.py */\n@font-face{font-family:"PSN Symbols";font-display:block;src:url(data:font/woff2;base64,'+base64.b64encode(b.getvalue()).decode()+') format("woff2")}\n')
    cats = [('mi', 'منوعة'), ('ps', 'بلايستيشن'), ('co', 'أزرار اليد'), ('so', 'تواصل وتطبيقات'), ('lo', 'شعارات الأجهزة'), ('sy', 'النظام'), ('ne', 'جديدة'), ('ke', 'أرقام وعلامات'), ('cn', 'صينية')]
    data = [{'id': c, 'name': n, 'items': [[CODES[i], L[i][0], L[i][1]] for i in sorted((i for i in CODES if i[:2] == c and i in L), key=lambda s: int(s[2:]))]} for c, n in cats]
    open(ROOT+'/symbols.js', 'w').write('// made by tools/build.py: [code, name, search words]\nconst GROUPS = [\n' + ',\n'.join('{id:"%s",name:"%s",items:[\n%s]}' % (g['id'], g['name'], ',\n'.join(json.dumps(x, ensure_ascii=False) for x in g['items'])) for g in data) + '\n];\n')
    print(sum(len(g['items']) for g in data), 'symbols,', len(b.getvalue()), 'bytes')
