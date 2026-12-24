"""Draws every PlayStation symbol and writes symbols-font.css + symbols.js.

Usage: python3 tools/build.py FONTS_DIR
FONTS_DIR holds NotoSansSC.ttf, NotoSansArabic.ttf, NotoSansThai.ttf, ThaiLooped.ttf (= Noto Sans Thai Looped) (Google Fonts, OFL).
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
def stretch(p, x, y, w, h):
    l, t, r, b = p.bounds; out = Path(); sx, sy = w/(r-l), h/(b-t)
    p.draw(TransformPen(out.getPen(glyphSet=None), (sx, 0, 0, sy, x-sx*l, y-sy*t))); return out
def bounds(layers): return U(*[p for _, p in layers]).bounds
def place(layers, x0, y0, x1, y1):
    l, t, r, b = bounds(layers); sx, sy = (x1-x0)/(r-l), (y1-y0)/(b-t); res = []
    for c, p in layers:
        out = Path(); p.draw(TransformPen(out.getPen(glyphSet=None), (sx, 0, 0, sy, x0-sx*l, y0-sy*t))); res.append((c, out))
    return res
def mix(stops, t):
    for (a, c), (b, d) in zip(stops, stops[1:]):
        if t <= b:
            k = max(0, (t-a)/((b-a) or 1)); f = lambda s: [int(s[i:i+2], 16) for i in (1, 3, 5)]
            return '#%02x%02x%02x' % tuple(round(u+(v-u)*k) for u, v in zip(f(c), f(d)))
    return stops[-1][1]
def grad(p, stops, x0, y0, x1, y1, n=16):
    """linear gradient as flat bands: COLRv0 colour fonts work in every browser"""
    stops = [(i/(len(stops)-1), c) if isinstance(c, str) else c for i, c in enumerate(stops)]
    dx, dy = x1-x0, y1-y0; L2 = dx*dx+dy*dy; nx, ny = -dy*200/math.sqrt(L2), dx*200/math.sqrt(L2); out = []
    for i in range(n):
        a = -50 if i == 0 else i/n; b = 50 if i == n-1 else (i+1)/n+.8/n
        q = [(x0+dx*t+k*nx, y0+dy*t+k*ny) for t, k in ((a, 1), (b, 1), (b, -1), (a, -1))]
        band = I(p, P(' '.join(f'{u:.2f},{v:.2f}' for u, v in q)))
        if len(list(band.segments)): out.append((mix(stops, (i+.5)/n), band))
    return out
def conic(p, cx, cy, stops, a0=0, a1=360, n=36):
    stops = [(i/(len(stops)-1), c) for i, c in enumerate(stops)]; out = []
    for i in range(n):
        a, b = (math.radians(a0+(a1-a0)*k/n) for k in (i, i+1.3)); f = lambda t: f'{cx+150*math.cos(t):.2f},{cy+150*math.sin(t):.2f}'
        band = I(p, P(f'{cx},{cy} {f(a)} {f(b)}'))
        if len(list(band.segments)): out.append((mix(stops, (i+.5)/n), band))
    return out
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

W, K = '#ffffff', '#000000'
GR, DK, MID = '#b9bcbd', '#454641', '#adb0ae'
fg = lambda *p: [(None, U(*p))]

# ---------- shared parts ----------
def lockp(x, y, w, solid=False): return stretch(U(R(38, 30, 24, 15, 8) if solid else Path(), R(29, 43.5, 42, 36, 3), S('M36.8 45V38Q37 22.8 50 22.8Q63 22.8 63.2 38V45', 5.6, 'b')), x, y, w, w*1.22)
def lock(x, y, w): return X(lockp(x, y, w), C(x+w/2, y+w*.79, w*.11), R(x+w*.44, y+w*.8, w*.12, w*.22, w*.05))
def with_lock(layers, x=66, y=50, w=23):
    halo = fat(lockp(x, y, w, True), 3)
    return [(c, X(p, halo)) for c, p in layers] + [(None, lock(x, y, w))]
PAD = D('M22 0C30 0 32 5 38 5H62C68 5 70 0 78 0C87 0 90 8 92 18L99 50C101 60 95 64 88 64C82 64 79 60 76 54C72 46 70 43 62 43H38C30 43 28 46 24 54C21 60 18 64 12 64C5 64 -1 60 1 50L8 18C10 8 13 0 22 0Z')
def pad(x, y, w): return fit(PAD, x, y, w, w)
LOGO = lambda x, y, w: ico('playstation', x, y, w, w)
def face(x, y, w):
    q = w/78; m = lambda v: x+(v-11)*q; n = lambda v: y+(v-11)*q
    return X(R(x, y, w, w, 13*q), C(m(33), n(42), 6*q), C(m(67), n(42), 6*q), S(f'M{m(35)} {n(65)}Q{m(50)} {n(75)} {m(65)} {n(65)}', 9*q))
def star(cx, cy, r, inner=.4, n=5):
    return P(' '.join(f'{cx+(r if i%2==0 else r*inner)*math.sin(math.pi*i/n):.3f},{cy-(r if i%2==0 else r*inner)*math.cos(math.pi*i/n):.3f}' for i in range(2*n)))
def spark(x, y, r): return D(f'M{x} {y-r}Q{x+r*.15} {y-r*.15} {x+r} {y}Q{x+r*.15} {y+r*.15} {x} {y+r}Q{x-r*.15} {y+r*.15} {x-r} {y}Q{x-r*.15} {y-r*.15} {x} {y-r}Z')
HEART = D('M50 88L18 49C6 33 16 14 33 14C41 14 47 18 50 24C53 18 59 14 67 14C84 14 94 33 82 49Z')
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
def key(p): return [(GR, R(7, 18, 86, 64, 13)), (DK, p)]
def btn(p): return [(GR, C(50, 50, 42)), ('#323232', p)]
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
def dashes(*lines, w=1.2):
    out = []
    for x1, y1, x2, y2 in lines:
        L = math.hypot(x2-x1, y2-y1); n = max(3, round(L/5)) ; n += 1-n % 2; dx, dy = (x2-x1)/n, (y2-y1)/n
        for i in range(0, n, 2): out.append(S(f'M{x1+dx*i} {y1+dy*i}L{x1+dx*(i+1)} {y1+dy*(i+1)}', w, 'b'))
    return U(*out)
def dbox(x, y, w, h): return dashes((x, y, x+w, y), (x+w, y, x+w, y+h), (x+w, y+h, x, y+h), (x, y+h, x, y))
FR = dbox(10, 10, 80, 80)
def ringctl(small, dots): # dotted dial with a small circle on one side
    seg = O(50, 50, 24, 13)
    for i in range(8): seg = X(seg, M(R(46.8, 5, 6.4, 34), rot=i*45+22.5))
    dx, dy = {'l': (-1, 0), 'r': (1, 0), 'u': (0, -1), 'd': (0, 1)}[small]
    seg = M(seg, x=-dx*8, y=-dy*8); k = (50+dx*32, 50+dy*32)
    pos = [(84, 12)] if dots == 1 else ([(84, 12), (84, 26)] if small in 'ud' else [(70, 10), (84, 10)])
    return fg(X(seg, C(*k, 9)), O(*k, 10.5, 4), *[C(a, b, 4.8) for a, b in pos])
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
def person(x, y, w, h=None): return stretch(U(EL(49.5, 45, 15.3, 16.2), R(43, 56, 12.8, 12), D('M25 84C25 72 32 67 41 65H58C67 67 74 72 74 84Z')), x, y, w, h or w*1.12)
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
NOTE = D('M32 23Q32 18.5 36.5 17.5L71 10.8Q76 10 76 15V64C76 72 71 76 64 76C57 76 53.5 72 53.5 67C53.5 60 59 57 64 56L68 55Q70 54.5 70 51V33Q70 29.5 66 30.3L41 35.5Q38.5 36 38.5 39V75C38.5 84 33 88 26.5 88C20 88 16 84 16 78.5C16 72 21 69 27 68L30 67.3Q32 67 32 63Z')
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
for i, t in enumerate('L1 L2 L3'.split()): add(f'co{i+2}', 'زر '+t, 'button يد', key(stretch(T(t, 20, 28, 60, 44), 25, 30, 50, 39)))
for i, t in enumerate('R1 R2 R3'.split()): add(f'co{i+6}', 'زر '+t, 'button يد', key(stretch(T(t, 20, 28, 60, 44), 25, 30, 50, 39)))
add('co1', 'عصا L', 'left stick انالوق', stick('L')); add('co5', 'عصا R', 'right stick انالوق', stick('R'))
add('co9', 'زر Create', 'share مشاركة', key(S('M50 34V58M24 40L36 62M76 40L64 62', 7, 'b'))); add('co10', 'زر Options', 'options خيارات قائمة', key(U(R(26, 32, 48, 6), R(26, 47, 48, 6), R(26, 62, 48, 6))))
add('co11', 'مربع', 'square button زر', btn(box(24, 24, 52, 52, 6.5))); add('co12', 'مثلث', 'triangle button زر', btn(S('M50 26L73 66H27Z', 6.5, 'b'))); add('co13', 'إكس', 'cross x button زر', btn(S('M27 27L73 73M73 27L27 73', 8.5, 'b'))); add('co14', 'دائرة', 'circle button زر', btn(O(50, 50, 25.5, 6)))
for i, n, a in ((15, 'فوق', '50,28 74,49 26,49'), (16, 'يمين', '43,29 66,50 43,71'), (17, 'تحت', '26,51 74,51 50,72'), (18, 'يسار', '57,29 34,50 57,71')): add(f'co{i}', 'سهم '+n, 'dpad arrow direction', [key(0)[0], ('#323232', P(a))])
dp = D('M38.5 20Q38.5 16 42 16H58Q61.5 16 61.5 20V37L50 48.5L38.5 37Z'); add('co19', 'أسهم اليد', 'dpad directional اتجاهات', [(GR, U(*[M(dp, rot=a) for a in (0, 90, 180, 270)]))])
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
# ---------- detailed art, drawn on the measured grid of each symbol ----------
def redo(i, layers, adv=None): L[i] = (*L[i][:2], layers, adv or L[i][3])
GLYPHS = lambda w=1.6: U(box(39, 15.6, 8.8, 9.6, w), S('M56 16.2L61.4 24.6H50.6Z', w, 'b'), S('M39.6 28.8L48.6 38.4M48.6 28.8L39.6 38.4', w, 'b'), O(57, 33.6, 5, w))
def curve(keys, v):
    if v <= keys[0][0]: return keys[0][1]
    for (a, x), (b, y) in zip(keys, keys[1:]):
        if v <= b: k = (v-a)/(b-a); return x+(y-x)*k
    return keys[-1][1]
def lathe(profile, light, ramp, rows, n=34, cx=50):
    """a turned metal body: narrow facets that follow the profile, each lit by its own tone"""
    st = [(i/(len(ramp)-1), c) for i, c in enumerate(ramp)]; out = {}
    fine = []
    for y0, y1 in zip(rows, rows[1:]):
        k = max(1, round((y1-y0)/1.6)); fine += [y0+(y1-y0)*i/k for i in range(k)]
    rows = fine+[rows[-1]]
    us = [math.sin(math.pi*(i/n-.5)) for i in range(n+1)]
    for y0, y1 in zip(rows, rows[1:]):
        ym = (y0+y1)/2; a = max((q for q in light if q[0] <= ym), key=lambda q: q[0], default=light[0]); b = min((q for q in light if q[0] >= ym), key=lambda q: q[0], default=light[-1])
        f = 0 if a[0] == b[0] else (ym-a[0])/(b[0]-a[0]); e = min(y1+.25, rows[-1]); r0, r1 = curve(profile, y0), curve(profile, e)
        for u, v in zip(us, us[1:]):
            m = (u+v)/2; t = curve(a[1], m)*(1-f)+curve(b[1], m)*f; w = min(1, v+.03)
            out.setdefault(mix(st, round(t*60)/60), []).append(P(f'{cx+u*r0:.2f},{y0} {cx+w*r0:.2f},{y0} {cx+w*r1:.2f},{e} {cx+u*r1:.2f},{e}'))
    return [(c, U(*q)) for c, q in out.items()]
def turned(i, ramp, ridges, smooth=False):
    st = [(k/(len(ramp)-1), c) for k, c in enumerate(ramp)]; tone = lambda t: mix(st, t)
    prof = [(6, 18.6), (8, 19.2), (22, 20), (31, 19.5), (37, 18), (40, 17), (43, 15.8), (46, 14), (49, 11.8), (52, 9), (55, 6.2), (57.3, 4.4), (57.6, 4.8), (59.6, 4.6), (60, 3.2), (67, 3.2), (72, 4), (76, 5), (79, 6), (82, 7.3)]
    prof += [(86, 10), (90, 14.4), (93, 17.6), (95.5, 18.6), (97, 16)] if smooth else [(84.3, 8.6), (84.8, 10.2), (87, 11), (88, 10.8), (90, 13), (93, 15.8), (95.5, 16.6), (97, 14)]
    top = [(-1, .08), (-.86, .2), (-.68, .42), (-.52, 1), (-.4, .96), (-.2, .66), (.05, .42), (.45, .42), (.72, .5), (.88, .34), (1, .1)]; low = [(-1, .1), (-.75, .28), (-.4, .42), (0, .5), (.35, .5), (.7, .32), (1, .08)]
    stem = [(-1, .06), (-.7, .3), (-.35, 1), (-.05, .72), (.3, .3), (.6, .78), (.8, .5), (1, .06)]; dk = [(-1, .05), (0, .28), (1, .05)]; lit = [(-1, .1), (-.6, .4), (-.3, 1), (0, .75), (.35, .55), (.6, .7), (1, .1)]; foot = [(-1, .08), (-.75, .6), (-.45, 1), (0, .95), (.25, .5), (.5, .28), (.75, .6), (1, .05)]
    light = [(6, lit), (8, top), (24, top), (42, low), (54, low), (57.4, dk), (58.6, lit), (60, dk), (62, stem), (80, stem)] + ([(88, foot), (94, foot), (97, dk)] if smooth else [(83, stem), (84.4, dk), (86, lit), (88, dk), (89.5, foot), (94, foot), (97, dk)])
    rows = [6, 7.2, 10, 20, 26, 30, 34, 38, 42, 46, 50, 54, 57.3, 59.7, 61, 67, 73, 78, 82] + ([85, 88, 91, 94, 95.6, 97] if smooth else [84, 85, 87, 88.2, 90, 92, 94, 95.6, 97])
    hs = ['M34 12.2H20.5Q16.6 12.2 16.7 17.5C16.8 30 22 43 32 49.5Q38 53 46 55.5', 'M66 12.2H79.5Q83.4 12.2 83.3 17.5C83.2 30 78 43 68 49.5Q62 53 54 55.5']; w = 7 if ridges else 4.7
    if not ridges: hs = [h.replace('12.2H', '10.6H').replace('12.2 16.7 17.5', '10.6 16.7 16').replace('12.2 83.3 17.5', '10.6 83.3 16') for h in hs]
    out = [(tone(.14), U(*[S(h, w, 'b') for h in hs])), (tone(.36), U(*[S(h, w-1.5, 'b') for h in hs]))]
    if ridges: out += [(tone(.16), U(*[S(h, 3, 'b') for h in hs])), (tone(.62), U(*[M(S(h, 1.6, 'b'), x=-.2, y=-.3) for h in hs]))]
    else: out += [(tone(.74), U(*[M(S(h, 1.2, 'b'), x=-.7, y=-.8) for h in hs])), (tone(.12), U(*[M(S(h, .9, 'b'), x=.6, y=.7) for h in hs]))]
    redo(i, out+lathe(prof, light, ramp, rows)+[(tone(.6), M(GLYPHS(1.1), x=.6, y=.6)), (tone(.22), GLYPHS(1.25))])
turned('mi1', ['#000000', '#07090a', '#14181b', '#2b3237', '#6d7880', '#e9f0f5'], 0); turned('mi2', ['#2a0f0a', '#6b3026', '#a85a4b', '#c47a69', '#e8a998', '#fff0ea'], 0, True)
turned('mi3', ['#14171a', '#42474b', '#73787c', '#969b9f', '#c6cacd', '#ffffff'], 0); turned('mi4', ['#321c04', '#70480f', '#b07f34', '#cb9b45', '#ebc977', '#fffbd8'], 1)
mir = lambda p: M(p, sx=-1, sy=1)
arm = D('M25.6 17.5C19.5 25 19.3 38 25 47.5C31 50 40 57 43.3 66C45.3 73 45 82 43 88H48.6V67C47.5 58 42.5 51.5 37 48.5C28 42.5 24.4 31 25.6 17.5Z'); low = D('M22.2 50.8C30 53 38 60 40.7 68C42.2 75 41.4 82 40 85L36.3 82C38 75 36 67 31.5 60Q27 54 22.2 50.8Z'); crease = S('M29 53.6C37 57 43 65 43 74Q43 81 41 86', 1.7)
base = D('M36 80.5L45.5 88Q50 90 54.5 88L64 80.5L66.6 89L70 95.6Q70 98 66 98H34Q30 98 30.6 95.6L33.6 89Z'); orbR = 21.6
orb = [('#5fe0f8', C(50, 25, 23)), ('#2fa8ee', C(50, 25, orbR))] + grad(C(50, 25, 20.6), ['#2b86ea', '#1f49d6', '#2330b4', '#3240c4', '#6f86e8', '#b7ccfa', '#e4f6ff'], 45, 4, 55, 46, 22)
redo('mi5', grad(D('M37 46Q50 53 63 46Q55 55 53 66Q51.6 74 53 82Q51.5 90 50 91Q48.5 90 47 82Q48.4 74 47 66Q45 55 37 46Z'), ['#7fe6f8', '#dcfdff', '#9aeaf4', '#e8ffff'], 0, 47, 0, 90, 12)
     + grad(arm, ['#e6fbfd', '#7fc3d3', '#c9f0f4', '#f1ffff', '#b4bcbe', '#eceded', '#c9cbcc', '#8f9192'], 0, 17, 0, 88, 26) + grad(mir(arm), ['#d0f2f6', '#5fa9bd', '#9fd8e2', '#dff8fa', '#7d8486', '#b9bcbd', '#8c8f90', '#5d5f60'], 0, 17, 0, 88, 26)
     + [('#a9e6ef', D('M27.6 21C25.8 32 29 42 37.5 47.5L39.5 44.8C32 40 28.4 31 27.6 21Z')), ('#7fcadb', mir(D('M27.6 21C25.8 32 29 42 37.5 47.5L39.5 44.8C32 40 28.4 31 27.6 21Z')))] + grad(low, ['#f4f4f4', '#a6a8a9', '#e8e9e9', '#8b8d8e'], 23, 50, 41, 84, 14) + grad(mir(low), ['#e2e3e3', '#7c7f80', '#c2c4c5', '#606263'], 77, 50, 59, 84, 14) + [('#0c0d0e', U(crease, mir(crease)))]
     + grad(base, ['#6e7071', '#dfe0e0', '#a3a5a6', '#f7f7f7', '#8a8c8d', '#6a6c6d', '#c6c8c9', '#77797a', '#4c4e4f'], 31, 0, 70, 0, 26) + [('#2a2c2d', S('M36.5 82L45.5 89M63.5 82L54.5 89', 1.1)), ('#4e5051', S('M32.5 91.5Q50 95 67.5 91.5', .8))]
     + orb + [('#9fe0ff', EL(40.5, 13.5, 5.4, 4)), ('#e6fbff', EL(39.8, 12.8, 3, 2.2)), ('#8fb8ff', U(*[C(x, y, .55) for x, y in ((57, 9), (63, 17), (35, 27), (49, 11), (64, 31), (45, 41), (53, 27))])), (W, M(GLYPHS(1.8), 1, 0, -.5))])
VR = U(X(D('M18 45Q30 42 42 44C54 46 62 52 62 58C62 66 52 73 34 74Q26 74 22 72C18 68 14 60 14.5 52L16 50L15.5 47Z'), C(41.5, 50, 3), EL(36, 70, 2.9, 2.5), S('M19 67.5L22 71.5', 2)), D('M31 37Q36 27 45 26C60 26 76 38 82 49L84 49C86 53 84 57 82 59L80 54C72 42 56 38 44 39L31 38Z'))
OLD = U(X(D('M33 21L87 47L84 51C70 45 56 40 50 41Q45 41 43 43C50 47 58 44 63 50C67 57 65 66 60 70C54 76 47 80 43 79C32 75 18 68 14 62C12 55 13 42 14 38L26 35L30 37Q33 35 31.5 32L30 28Z'), D('M17 42V58Q18 64 24 67L41 75Q46 76 56 69Q62 64 61 56Q59 50 54 51C46 54 42 54 34 51Z')), S('M28 56.5L33.5 60', 5.2))
redo('mi31', [('#0f4fc4', R(0, 0, 100, 100)), (W, VR)]); redo('mi32', fg(VR)); redo('mi33', fg(OLD)); redo('mi34', fg(stretch(VR, 15, 46, 46, 31), stretch(OLD, 46, 8, 48, 37)))
def gta2(col):
    t = U(X(R(5, 39, 21.5, 40, 2.5), R(13.7, 47, 2.6, 15, .6), R(4, 70, 13, 1.6)), X(U(R(30.5, 37.5, 9, 8, 1), R(28, 41, 23, 6.5, .6), R(30.5, 41, 20.7, 29, 2)), R(40, 47, 12, 1.8), R(40, 47, 2.6, 15)), X(R(53, 39, 21.3, 31, 3), R(52, 48, 12, 1.8), R(62.4, 58.5, 2.6, 4)))
    pl = U(R(77.6, 19, 7.8, 26), R(68.8, 28.1, 26, 7.8)); return [(K, U(fat(t, 8), R(20, 43, 58, 31), fat(pl, 8.5))), (W, t), (col, pl)]
redo('so21', gta2('#97999c')); redo('so22', gta2('#fcb017')); redo('so23', place(gta2('#fcb017'), 0, 15, 84, 73) + [(None, lock(68, 52, 23))])
full = lambda c: (c, R(0, 0, 100, 100))
redo('so1', [full('#5865f2'), (W, stretch(D(SVG['discord']), 14, 23, 72, 54))]); redo('so2', [full(W), ('#ff0000', stretch(X(U(D(SVG['youtube']), P('8,8 17,8 17,16 8,16')), R(0, 0, 0.01, .01)), 8, 20, 84, 59)), (W, P('41.5,38 64,49.5 41.5,61'))])
redo('so3', [full('#1da1f2'), (W, stretch(D(SVG['twitter']), 17, 23, 66, 54))]); redo('so4', [full('#8a46ea'), ('#1f1f23', P('26,10 84,10 84,47 60,71 48,71 33,90 33,74 16,74 16,22')), (W, X(P('33,16 77,16 77,46 66,58 56,58 46,68 46,58 33,58'), R(48.5, 26, 5.5, 17), R(63, 26, 5.5, 17)))])
redo('so5', [full('#000000'), ('#1ed760', ico('spotify', 15, 15, 70, 70))]); redo('so6', grad(R(0, 0, 100, 100), ['#fb6076', '#fa233b'], 0, 0, 0, 100, 24) + [(W, NOTE)]); redo('so16', fg(X(R(0, 0, 100, 100, 22), stretch(NOTE, 19.5, 15, 55, 68))))
EAC = X(C(50, 50, 37), stretch(D(SVG['ea']), 25, 36, 52, 25)); redo('so7', [('#ff4747', EAC)]); redo('so17', fg(EAC)); redo('so8', [('#ff4747', stretch(EAC, 10, 11, 58, 58)), (None, lock(66, 50, 23))])
UBX = P('15,26 85,26 67.5,73 15,73'); UPL = U(S('M29 34V55Q29 62 37.5 62Q46.2 62 46.2 55V34', 7.6, 'b'), R(61, 41, 7, 17), R(55.5, 46, 17.5, 7))
redo('so9', [('#0a70f0', UBX), (W, UPL)]); redo('so19', [(W, UBX), (K, UPL)]); lk = lock(66, 50, 23); hl = fat(lockp(66, 50, 23), 3); redo('so10', [('#0a70f0', X(M(UBX, 1, -6, -6), hl)), (W, X(M(UPL, 1, -6, -6), hl)), (None, lk)])
redo('so18', [full(W), ('#1c1c1c', X(U(C(46.5, 57, 23.5), P('58,20 71,17.5 71,80 58,80')), C(47, 57, 11.5)))]); redo('so20', fg(X(R(18, 18, 64, 64, 4), D('M31 17V54C31 72 40 79 55 79C70 79 80 72 80 52V17H66.5V52C66.5 64 62 68 56 68C49 68 44.5 64 44.5 52V17Z'))))
# logos, on a 175 wide canvas
def lg(i, layers): redo(i, layers, 175)
for i in range(1, 18): L[f'lo{i}'] = (*L[f'lo{i}'][:3], 175)
w2 = lambda n, *b: stretch(D(SVG[n]), *b); tx = lambda t, x, y, w, h, wg=700: stretch(T(t, 0, 0, 50, 50, wght=wg), x, y, w, h)
lg('lo1', [(K, R(40, 24.5, 94, 50, 6)), (W, tx('PC', 68, 40, 38, 24))]); lg('lo3', [(K, R(6, 23, 162, 52, 5)), (W, w2('playstationvita', 24.5, 39.5, 126, 18))]); lg('lo4', [(K, R(6, 23, 162, 52, 5)), (W, w2('playstation3', 32.5, 38.5, 107, 21))]); lg('lo5', [(K, R(6, 23, 162, 52, 5)), (W, w2('playstation4', 33, 38.5, 106, 21))])
lg('lo6', [(GR, R(65, 29, 45, 33, 5)), (DK, tx('Fn', 72, 34.5, 32, 22))]); lg('lo12', [(GR, R(17, 33, 141, 31, 5)), (DK, tx('PROFILE', 28, 37.5, 120, 23))]); lg('lo7', fg(stretch(ps_only(8, 108), 14, 33, 90, 29.5), S('M114.5 62.5V35.5L158 60V33', 5, 'b')))
lg('lo13', fg(S('M9 52V28', 6), O(23, 28.5, 14, 6), S('M63 19.5Q60 14.5 53 14.5C46 14.5 42.5 19 42.5 23.5C42.5 33 64.5 31 64.5 42C64.5 48 60 52.5 53 52.5C46 52.5 42 49 41 45', 6), O(88, 42.5, 10.2, 5.6), S('M104 52V43Q104 32.5 114.5 32.5Q125 32.5 125 43V52', 5.6), S('M132 43H151.5Q151 32.5 142 32.5Q131.5 32.5 131.5 43Q131.5 52.8 142 52.8Q147 52.8 150 50', 5.4)))
dia = P('33,16 63.5,47 33,78 2.5,47'); lg('lo14', [('#f2f2f2', P('33,14.5 65,47 33,79.5 1,47'))] + grad(dia, ['#8c8c8c', '#bdbdbd', '#f0f0f0', '#b5b5b5', '#dcdcdc', '#8f8f8f'], 3, 0, 63, 0, 20) + grad(P('33,26 22.5,36.5 33,47 43.5,57.5 33,68 33,47'), ['#6f6f6f', '#c9c9c9', '#777777'], 22, 0, 44, 0, 12) + fg(tx('Sony', 76, 27, 33, 15, 500), tx('Interactive', 76, 42, 71, 12, 500), tx('Entertainment', 76, 57.5, 97, 12, 500)))
pl2 = R(7, 23, 162, 51, 5); lg('lo15', [(K, pl2), (W, I(pl2, P('0,0 97,0 93,23 82,74 0,74'))), (K, w2('playstation5', 24, 40, 51, 14)), (W, w2('playstation4', 100, 40, 54, 14))]); lg('lo16', [(W, R(19.5, 27, 133.5, 41.5, 5)), (K, w2('playstation5', 36, 36, 98, 24))])
# playstation
cx_ = U(M(U(R(38.3, 17, 23.4, 66, 2), R(17, 38.3, 66, 23.4, 2)), rot=-8, x=3, y=-3)); ext = U(*[M(cx_, x=-.7*k, y=.8*k) for k in range(1, 8)])
pm = U(S('M50.3 20.5L57 31H43.5Z', 2.6, 'b'), M(box(24.5, 43.5, 13, 13, 2.6), rot=-8), O(74.5, 43.5, 6.6, 2.6), S('M50 63.5L62 73.5M61.5 62L51 75', 2.8, 'b'))
gold2 = [('#b27a17', ext)] + grad(cx_, ['#ffe640', '#ffd42a', '#ffbf00'], 30, 20, 78, 75, 14) + [('#c48c17', pm)]
redo('ps3', gold2); redo('ps4', place(gold2, 13, 12, 69, 69) + fg(X(O(77, 64, 14, 2.6), R(74, 74, 6, 8)), S('M77 79V58', 3, 'b'), P('77,54.5 81.3,62.5 72.7,62.5'))); redo('ps5', place(gold2, 13, 12, 69, 69) + [(None, lock(66, 50, 23))]); redo('ps12', fg(X(U(cx_, ext), pm)))
NW = D('M30 22Q31 20 34 20C50 20 70 33 81 49Q82 50.5 81 52C70 67 52 78 34 78Q31 78 30 76Q25 64 25 49Q25 34 30 22Z'); now2 = grad(NW, ['#16b8f4', '#0a98de', '#0074c4'], 30, 25, 62, 75, 14) + [(W, LOGO(33, 34, 34))]
redo('ps6', now2); redo('ps7', place(now2, 30.5, 20, 73, 64) + [(None, lock(66, 50, 23))]); redo('ps15', fg(X(NW, LOGO(33, 34, 34)))); BG = P('27,33 72,33 74,73.5 64,80.5 24,74'); HN = U(S('M40 33.5Q41 19.5 47 19.5Q53 20 54 33.5', 1.8, 'b'), S('M45 33.5Q46 20 52 19.5Q58 20 59 33.5', 1.8, 'b')); LB = LOGO(29, 39, 32)
redo('ps8', [('#ef8359', HN)] + grad(BG, ['#00b9f2', '#0a9be0', '#0a78cc'], 30, 33, 66, 80, 14) + [(W, LB)]); redo('ps16', fg(HN, X(BG, LB))); redo('ps9', grad(C(50, 50, 36), ['#78bdf0', '#5a9fe0', '#3f74c4'], 28, 20, 72, 80, 18) + [(W, LOGO(28, 27.5, 45))]); redo('ps17', [(W, C(50, 50, 36)), (K, LOGO(23, 23, 54))])
ring = X(C(54, 48, 36), C(52.2, 50.6, 31.4), P('54,48 0,2 0,65')); sp = D('M21.5 21Q23 34 37 36Q23 38 21.5 51Q20 38 6.5 36Q20 34 21.5 21Z'); quad = [('#b48ae8', R(0, 0, 21.5, 36)), ('#86dccf', R(21.5, 0, 30, 36)), ('#e2708e', R(21.5, 36, 30, 30)), ('#6c7af4', R(0, 36, 21.5, 30))]
lgp = stretch(D(SVG['playstation']), 33.5, 33, 42, 32); sw2 = conic(ring, 54, 48, ['#6fc0ae', '#79bfe2', '#4f80f2', '#8a62f5', '#c765ea', '#e78fb0', '#f3c6d2', '#ffffff', '#ffffff'], 215, 525, 44) + [(c, I(sp, q)) for c, q in quad]
redo('ps1', sw2 + [(None, lgp)]); redo('ps2', sw2 + [('#0a49d8', lgp)]); redo('ps10', fg(ring, sp, lgp))
CD = D('M5 57Q5 55 8 54L15 51Q12 44 14 39Q17 33 25 32C27 20 36 12 47 12C57 12 65 18 68 27C78 27 88 35 88 46C88 56 80 61 70 61H7Q5 61 5 59Z'); gs = place(gold2, 55, 45, 96, 86); redo('ps13', [(None, X(CD, stretch(PAD, 32, 30, 33, 21.5), fat(U(*[p for _, p in gs]), 5)))] + gs)
pd = stretch(PAD, 63, 63, 26, 17); redo('ps14', fg(D('M50 25C59 25 67 32 67 41C67 50 61 52 59 62H42C40 52 33 50 33 41C33 32 41 25 50 25Z'), R(42.5, 64.5, 16, 2.6, 1), R(44, 69, 13, 2.6, 1), pd, S('M51 10V18.5M28 17L33.5 23.5M76 17L70 23.5M19 42.5H28', 2.8)))
# new
redo('ne4', [(GR, U(X(R(15, 12, 77, 44, 6), D('M43 58V42Q43 28 53 28Q64 28 64 42V52L78 58Z')), D('M50 41Q50 36 53.5 36Q57 36 57 41V56L70 60Q75 62 75 68V80Q73 89 66 89H56L41 74Q38 69 43 67L50 69Z')))])
LF = D('M56 15H88V48Q87 71 62 72H31L24 67V48Q25 17 56 15Z'); SM = S('M29 70L22.5 80', 7); redo('ne5', [('#62c67a', X(U(LF, SM), P('59,22 43,49 52.5,49 52.5,66 70,37 60.5,37')))])
redo('ne6', fg(X(U(LF, SM), D('M56 20.5H82.5V47Q82 66 61 66.5H34L29.5 63V48Q30 22 56 20.5Z')), P('58,29 47,47 54,47 54,57 65.5,40 58,40'))); redo('ne9', fg(X(D('M1 75L11 68Q9 58 14 51Q19 45 26 43C29 29 38 20 50 20C62 20 71 27 75 37C88 38 96 47 96 57C96 69 88 77 78 77H2Q0 77 1 75Z'), stretch(PAD, 32, 42, 42, 27)))); redo('ne10', fg(S('M77 20.5L32 41.5H77', 6), P('32,41 60,28 52,41'), S('M20 57H65L20 77', 6), P('65,57 37,57 37,70')))
# controller
def stick2(ch=None, arrow=None):
    l = [(GR, D('M32 66H69.5V71C69 82 60 88 51 88C41 88 33 82 32 71Z')), ('#9a9d9c', EL(49.5, 50.5, 36.5, 23.5)), (GR, EL(49.5, 43, 35.5, 23.5))]
    if ch: l.append((DK, stretch(T(ch, 0, 0, 50, 50), 44 if ch == 'L' else 42.5, 27, 18 if ch == 'L' else 23, 30)))
    if arrow is None: return l
    l = place(l, 21.5, 30.5, 78, 85.5); x, y = {0: (50, 18.5), 45: (73, 36), 90: (79, 49), 135: (72, 70), 180: (50, 82.5), 225: (28, 70), 270: (20.5, 49), 315: (27, 36)}[arrow]
    ar = M(P('50,40.5 58,49 53.4,49 53.4,59.5 46.6,59.5 46.6,49 42,49'), .95, rot=arrow, x=x-50, y=y-50); h = fat(ar, 4.4); return [(c, X(p, h)) for c, p in l] + [(GR, ar)]
redo('co1', stick2('L')); redo('co5', stick2('R')); redo('co39', stick2())
for b, ch in ((23, 'R'), (31, 'L')):
    for i, (n, a) in enumerate(dirs): redo(f'co{b+i}', stick2(ch, a))
redo('co21', [(GR, U(X(R(20, 22, 63, 36, 5), D('M43 60V44Q43 36 51.5 36Q60 36 60 44V53L76 59V60Z')), D('M49 45Q49 42 52 42Q54.5 42 54.5 45V58L66 61Q70 63 70 67V76Q69 82 64 82H53L40.5 68Q39 64 43 63L49 65Z')))])
redo('co22', [(GR, U(X(R(17, 22, 64, 36, 5), D('M57 60L55 48Q55 38 63 38Q70 38 72 46L74 53H83V62Z'), S('M47.5 38L52.5 40.5M58.5 29.5L60 34M71.5 31L69.5 35.5', 5)), D('M60 46Q60 43 63 43Q65.5 43 66 46L69.5 57L82 58Q86 59 87 66L88.5 74Q87 80 82 80L74.5 82L57.5 71Q56 66 61 66L66 67Z')))])
# misc
redo('mi55', fg(D('M49 26Q49 20.5 54.5 20.5Q60 20.5 60 27Q60 34 58 40H75Q82 40.5 82 46.5Q82 50 80 52Q80.5 56 78 59.5Q79 64 76 68Q77.5 77 70 78H42Q35 77 29.5 74.5Q28 76 25 76H18Q13 76 13 70V52Q13 46.5 19 46.5H30Q45 45 49 26Z')))
redo('mi60', fg(D('M11 38C11 24 22 11 34 11C41 12 42 18 40 23.5L49.5 32C56 28 63 27 67 29C74 33 73 43 69 50C62 64 47 73 37 72.5C27 72 26 64 28 57Q29.5 53 32 50L22.5 41Q12 42 11 38Z'), D('M69 57L90 90L56.5 70Q65 65 69 57Z')))
ear = D('M31 39Q23 42 23 50Q23 58 32 58.5Q35 58 35 55V39Z'); redo('mi52', fg(S('M31.5 48V41Q32 24 49.5 23.7Q67.3 24 67.3 41V54', 6.6, 'b'), ear, M(ear, sx=-1, sy=1, x=-1), S('M68 55L52 73.5', 6, 'b'), C(49, 72.5, 5.5)))
redo('mi58', [(None, U(P('13,50 38,50 38,40 63,40 63,60 87,60 87,80 13,80'), D('M34 18Q39 23 43.5 24Q49 21 50 17Q52 22 57 24Q62 22 66 18L64 36Q50 32 36 36Z'), C(34, 16.5, 3), C(50, 16, 3), C(66, 16.5, 3))), (K, tx('1', 47.5, 43, 5, 14, 400))])
SHD = D('M50 10Q65 22 82 23Q86 23 86 27C86 58 74 78 50 88C26 78 14 58 14 27Q14 23 18 23Q35 22 50 10Z'); redo('mi50', fg(X(SHD, R(29, 29, 42, 42, 8)), S('M36 42Q37 48 42 48Q47 48 49.5 42Q52 48 57 48Q61 48 63.5 42Q66 48 71 48.5', 2.2), R(38, 56, 8.5, 8.5, 2), R(54, 56, 8.5, 8.5, 2), spark(88.5, 10.5, 7.5), spark(13.5, 79, 7.5)))
fr = R(31, 31, 38, 38, 7); redo('mi46', fg(X(D('M4.5 28Q3 20 10 17.5L29 10Q36.5 8.5 40 14L47 30.5H53L60 14Q63.5 8.5 71 10L90 17.5Q97 20 94.5 28L87 49Q84 55 78 54L69 51.5V60Q69 69 61 69H39Q31 69 31 60V51.5L22 54Q15 55 13 49Z'), *[C(x, y, 3.3) for x, y in ((17, 31), (33.5, 25), (66, 25), (82, 31), (41, 46), (58.5, 46))], S('M22.5 39.5Q25 42.5 31 41.5M77.5 39.5Q75 42.5 69 41.5', 4), S('M43 56.5Q50 63 57 56.5', 5)), X(EL(50, 64, 37.5, 10.5), EL(50, 64, 32, 6), X(fat(fr, 1.6), R(0, 69.7, 100, 9)))))
redo('mi37', fg(D('M66.5 24Q70 21 74 22.5Q77 25 76.5 30L68 66.5Q75 66 84 61Q87 63 86 66L68 75.5Q60 77 60 68L67 38Q67 35 64 36L29 78Q23 84 16 80Q11 73 17 66Z')))
redo('mi51', fg(R(14, 24, 49, 7.5), R(14, 35.5, 36.5, 7.5), P('14,46 50,46 57.5,53.5 14,53.5'), S('M52 37H60L83 60Q86 64 83 67L79.5 70Q76 71 74 69L52 46Z', 3))); redo('mi59', fg(P('24,30 36.5,43 28.5,43 28.5,61 63,61 72,71 20,71 20,43 11.5,43'), P('27,29 80,29 80,57 88.5,57 75.5,70 63,57 70,57 70,39 36.5,39')))
redo('mi26', [(None, U(D('M33 24Q45 23 55 25.5V50L57 57Q50 61 49 73L39 75H35Z'), stretch(PAD, 53, 61.5, 20, 14))), (K, D('M36 28Q42 25 42.5 30L38.5 75H35.5Z'))])
BL = U(C(50, 18.8, 2.9), D('M50 20C62 21 68.5 29 68.5 40C68.5 54 70 57 75 61Q78 67 73 68.5H27Q22 67 25 61C30 57 31.5 54 31.5 40C31.5 29 38 21 50 20ZM40 71H60Q58 79 50 79Q42 79 40 71Z')); redo('mi44', fg(BL)); redo('mi45', fg(X(BL, S('M22 16L82 76', 9, 'b')), M(S('M20 18L80 78', 5.5, 'b'))))
redo('mi36', [(GR, C(50, 50, 30)), ('#62655f', U(*[arc(50, 50, 19.5, a, a+92, 4, 'b') for a in (-76, 44, 164)], C(50, 50, 6.5)))]); redo('mi40', L['mi40'][2][:2] + [(K, U(R(45.5, 38, 9, 25), R(45.5, 68, 9, 8)))]); redo('mi39', fg(X(C(50, 50, 42), S('M50 18V56L30 45', 7.5, 'b')))); redo('mi16', fg(X(HEART, M(HEART, .83, 0, -1.5))))
ST2 = fat(star(50, 54, 40, .46), 6); redo('mi15', [(None, ST2), ('#69767d', star(50, 54, 39, .46))])
hs2 = X(stretch(HEART, 21, 20, 60, 61), fat(stretch(NW, 61, 58, 27, 30), 3)); redo('mi20', [(None, hs2)] + place(now2, 61, 58, 89, 88))
# system
redo('sy2', fg(X(U(C(50, 50, 31), *[M(P('41,10 59,10 61.5,24 38.5,24'), rot=45*i) for i in range(8)]), C(50, 50, 16))))
redo('sy3', fg(X(R(22, 45, 36, 20, 2), R(34, 52.5, 13, 5), R(38, 48.5, 5, 13)), X(D('M21 68H57L56 79Q55 81 52 81H25Q22 81 21 79Z'), C(31, 74.5, 3), C(48, 74.5, 3)), *[arc(62, 41, 17, a, a+66, 11.5, 'b') for a in (-168, -78, 12)], T('?', 57, 40, 11, 24, wght=600))); redo('sy4', fg(X(stretch(SHD, 21, 15, 58, 68), fat(person(61, 55, 27, 28), 3), S('M37 43L45 52L58 33', 5, 'b')), person(61, 55, 27, 28)))
redo('sy6', fg(arc(50, 46, 30.5, 112, 428, 3.6, 'b'), arc(50, 46, 16, 112, 428, 3.6, 'b'), X(R(45, 44, 11, 32, 1), R(0, 0, 1, 1)), P('46,76 55,76 53,80 56,85 45,85 48,80')))
redo('sy8', fg(O(50, 50, 33, 2.6), R(43, 45, 29, 14, 1), P('27,45 33,45 37,48.5 44,48.5 44,55.5 37,55.5 33,59 27,59'), X(P('45,46 49,34.5 66,34.5 72,43 72,46'), P('49,43 51.5,37.5 64.5,37.5 68,43'))))
silver = ['#a4a4a4', '#8f8f8f', '#c4c4c4', '#f7f7f7', '#c4c4c4', '#8f8f8f', '#a4a4a4', '#f2f2f2', '#a4a4a4']; cd2 = conic(C(50, 50, 27), 50, 50, silver, -20, 340, 72) + [('#7e8696', C(50, 50, 9.5)), ('#c9d2e4', C(50, 50, 7.5)), ('#3a4f80', C(50, 50, 4))]; redo('sy15', cd2); redo('sy16', place(cd2, 28.5, 27.5, 73, 72) + [(None, lock(68, 63, 12.5))]); redo('sy18', fg(X(C(50.3, 50, 21.5), C(50.3, 50, 4)), lock(68, 63, 12.5)))
redo('sy30', fg(O(48, 51, 31, 6), C(48, 32, 4.6), S('M22 41L42 46H54L74 41', 6, 'b'), P('41,43.5 55,43.5 55,60 41,60'), S('M44 57L33 76M52 57L63 76', 6.5, 'b')))
K4 = lambda: X(R(10, 43.5, 51, 34, 1.5), *[R(16.5+10.5*i, y, 6, 6, 1) for i in range(4) for y in (49, 58.5)], R(21, 67.5, 29, 5, 1)); MS = lambda: U(X(R(63.5, 37, 15.5, 25, 7), R(70.7, 40, 1.4, 6)), S('M71 38Q71 34 68 33.5Q65.5 33 66 29', 2.4, 'b'))
redo('sy34', fg(K4(), MS())); kb = place([(None, U(K4(), MS()))], 7, 16, 77, 58)[0][1]; pd2 = stretch(PAD, 28, 45, 60, 40); redo('sy35', fg(X(kb, fat(pd2, 3)), pd2))
NJ = U(X(D('M46.5 17C63 17 78 37 78 57Q78 68 74 71Q70 74 68 80H27Q24 74 19 71Q15 68 15 57C15 37 30 17 46.5 17Z'), D('M30 43H64Q66 43 67.5 44.5L70 47Q71 48.5 71 51V57Q71 59.5 69.5 61L67.5 63Q66 64.5 64 64.5H30Q28 64.5 26.5 63L24.5 61Q23 59.5 23 57V51Q23 48.5 24.5 47L26.5 44.5Q28 43 30 43Z')), C(34.5, 53.5, 3.6), C(57.5, 53.5, 3.6)); redo('sy37', fg(NJ))
nf = stretch(NJ, 36, 36, 28, 28); redo('sy38', fg(X(D('M7 25Q24 13 48 25T93 28V71Q74 86 48 74T7 71Z'), nf)))
VE = [(W, C(50, 50, 33)), ('#1b7fe0', O(50, 50, 28, 2.3)), ('#1b7fe0', S('M33 50L46 62L68 39', 8, 'b'))]; redo('sy40', VE); redo('sy39', VE)
def two(a, b, s): f = face(*a, s); return U(X(face(*b, s), fat(R(*a, s, s, 7), 2.6)), f)
redo('sy42', fg(two((20, 37), (41, 16), 42))); redo('sy43', fg(box(6, 6, 88, 88, 5, 13), two((21, 37), (42, 16), 41))); redo('sy44', fg(X(face(14, 20, 41), fat(R(44, 43, 42, 42, 7), 2.6)), X(R(44, 43, 42, 42, 7), S('M52 55Q53 61 58 61Q63 61 65.5 55Q68 61 73 61Q77 61 79.5 55Q82 61 87 61', 2.2), C(57, 74, 4), C(74, 74, 4)), spark(89, 10, 8), spark(13.5, 79, 8)))
fp = person(28, 26, 45, 49); ha = fat(fp, 5); GP = U(X(person(10, 37, 34, 38), ha), X(person(56, 37, 34, 38), ha), fp); redo('sy47', fg(GP)); redo('sy48', fg(X(M(GP, 1, 0, 0), fat(lockp(63, 59, 23, True), 4)), lock(63, 59, 23)))
redo('sy58', fg(X(R(14, 31, 72, 40, 1), R(31.5, 35, 36, 31.5), *[EL(x, y, 5, 3.8) for x in (22, 78) for y in (39.5, 51, 62.5)]))); redo('sy57', fg(X(U(R(13, 28, 19, 47), R(68, 28, 19, 47), R(30, 33.5, 40, 4.3), R(30, 64, 40, 4.3)), *[EL(x, y, 5, 3.6) for x in (22.5, 77.5) for y in (28.5, 39.5, 51, 63, 74.5)])))
bs = star(50, 50, 36, .86, 24); redo('sy61', fg(bs))
for i, t in enumerate('NEO NOU NEU NY MOI ÚJ'.split()): w = {2: 27, 3: 49}[len(t)]; redo(f'sy{62+i}', [(W, bs), (K, tx(t, 50-w/2, 40 if t != 'ÚJ' else 34, w, 22 if t != 'ÚJ' else 28, 800))])
redo('sy68', [(W, bs), (K, stretch(T('ใหม่', 0, 0, 50, 50, 'ThaiLooped', 400), 26, 39.5, 43, 23))]); redo('sy69', [(W, bs), (K, stretch(T('جديد', 0, 0, 50, 50, 'NotoSansArabic', 400), 27, 48.5, 46.5, 18.5))])
redo('mi66', [('#d81f26', C(50, 50, 29)), (W, C(50, 50, 24)), (K, tx('19', 30, 37, 41, 26, 700))])
DS = D('M39 18L29 19.5Q22 22 18 27Q8 45 7 68Q16 78 29.5 79L34 72.5Q28 71 22 65Q34 73 50 73Q66 73 78 65Q72 71 66 72.5L70.5 79Q84 78 93 68Q92 45 82 27Q78 22 71 19.5L61 18V19.5Q71 21.5 78 27.5Q66 21 50 21Q34 21 21.5 27.5Q29 21.5 39 19.5Z')
redo('so11', fg(X(DS, EL(36.5, 53, 7.6, 8), EL(63.5, 53, 7.6, 8))))
redo('sy5', fg(O(49.5, 50, 29.5, 6), R(20, 47, 59, 6), X(EL(49.5, 50, 17, 32), EL(49.5, 50, 10.8, 30)), S('M27 32Q49.5 42 72 32', 6, 'b'), S('M27 68Q49.5 58 72 68', 6, 'b')))
redo('sy7', fg(C(36, 45.5, 5.2), X(P('36,54 48,76.5 24,76.5'), EL(36, 76.5, 6, 4.5)), *[arc(36, 45.5, r, a-h, a+h, 5, 'b') for r, h in ((12.5, 33), (22.5, 36)) for a in (0, 180)], U(S('M36.5 29V19.5H57', 5, 'b'), S('M65 19.5H83.5V29', 5, 'b'), S('M83.5 36V47.5H65', 5, 'b'))))
rg = X(C(62, 40, 22.5), C(62, 40, 12.3)); redo('sy3', fg(X(R(22, 43.5, 35.5, 17, 1), R(33, 50, 13, 4.5), R(37, 45.5, 5, 13.5)), X(D('M21 64H57V76L54.5 80Q53 81 51 81H26L21 76.5Z'), EL(32, 72, 4, 3.6), EL(47.5, 72, 4, 3.6)), I(rg, R(38, 16, 19, 19)), I(rg, R(66, 16, 22, 19)), I(rg, R(66, 44, 22, 22)), stretch(T('?', 0, 0, 50, 50, wght=400), 57, 31, 9.8, 23)))
tick = lambda *q: U(*[R(x-2.1, y-2.1, 4.2, 4.2, 1) for x, y in q]); ND = P('54,51.5 51.5,46 28,60.5 29.5,63.5')
redo('sy22', fg(C(50.5, 25, 5), S('M51 25C68 27 76 42 73.5 57', 3.6, 'b'), P('68.5,54.5 78.5,61 68.5,66'), ND, tick((39, 28.5), (30, 37), (27, 49), (39, 70), (50.5, 73.5), (62.5, 70))))
redo('sy23', fg(C(50.5, 25, 5), S('M50 25C34 27 25 42 27.5 57', 3.6, 'b'), ND, tick((62, 28.5), (71, 37), (74, 49), (71, 61), (62.5, 70), (50.5, 73.5), (39, 70))))
pt = lambda w: U(S('M22 70V29H77V52L72 54L60 44L52.5 51.5L40 39L22 55', 4, 'b'), S('M20 68H59', 4, 'b'), P('64,57 74,57 64,66.5')); redo('sy59', fg(pt(0))); redo('sy60', fg(pt(0)))
sh = R(16, 21, 63, 60, 3); redo('sy20', fg(X(sh, R(21, 26, 53, 22), R(21, 51, 53, 21), R(22, 76, 51, 6)), *[R(x, y, 4, 15) for x in (27, 36, 45, 55, 64) for y in (34, 58)]))
EY = X(D('M6 50Q26 24 50 24Q74 24 94 50Q74 76 50 76Q26 76 6 50Z'), O(50, 50, 16, 7.5)); redo('mi38', fg(X(EY, S('M8 15L92 83', 16, 'b')), S('M11.5 19L89 80', 5, 'b')))
redo('mi54', fg(X(C(31, 51, 19), P('35,50 60,30 60,71')), S('M53 34Q69 51 53 67.5', 4.2, 'b'), S('M61.5 27Q80 51 61.5 74', 4.2, 'b'), S('M70 19.5Q91 51 70 81.5', 4.2, 'b')))
def dial(c, small, *dots): # measured centres
    seg = X(O(*c, 20.5, 10.5), *[M(R(47.2, 20, 5.6, 25), rot=45*i+22.5, x=c[0]-50, y=c[1]-50) for i in range(8)]); return fg(X(seg, C(*small, 8.5)), O(*small, 9, 3.2), *[C(*d, 4) for d in dots])
for i, a in {11: ((52, 50), (17, 50), (70, 14)), 12: ((52, 50), (17, 50), (55, 14), (69, 14)), 24: ((39, 50.5), (74, 50.5), (74, 13.5)), 25: ((52, 52), (52, 18), (79, 13)), 26: ((51, 34), (51, 68), (83, 11)), 27: ((39, 50.5), (74, 50.5), (70, 13.5), (84, 13.5)), 28: ((52, 52), (52, 18), (78, 13.5), (78, 27)), 29: ((51, 34), (51, 68), (83, 11), (83, 24.5))}.items(): redo(f'sy{i}', dial(*a))
redo('sy55', fg(R(15, 26, 70, 48, 6), S('M43 18L51.5 27L60 18', 3.6, 'b'), P('23,73 33,73 27,83'), P('67,73 77,73 73,83'))); redo('sy45', fg(O(44, 54, 29, 5.5), C(35.5, 45, 5), C(52.5, 45, 5), D('M32 59H56Q54 71 44 71Q34 71 32 59Z'), S('M78 17V35M69 26H87', 2.6, 'b')))
gs2 = stretch(PAD, 6, 65, 28, 19); redo('sy19', fg(X(stretch(squares(1), 23, 23, 54, 54), fat(gs2, 3)), gs2)); redo('sy31', fg(stretch(PAD, 12, 14, 58.5, 38), stretch(T('?', 0, 0, 50, 50, wght=500), 73.5, 43, 14, 30)))
ub2 = U(C(48, 78, 4), S('M48 78H86M56 78L64 71H71M62 78L70 85H77', 2.4, 'b'), P('84,74 93,78 84,82'), C(72, 71, 2.8), R(75, 82.5, 5, 5)); redo('sy14', fg(X(stretch(cyl(), 31, 28, 39, 46), fat(ub2, 3)), ub2))
redo('co9', [(GR, R(13, 21, 74, 57, 11)), (DK, S('M50.5 32.5V63.5M25.5 45L38 64.5M75.5 45L63 64.5', 6, 'b'))]); redo('co10', [(GR, R(13, 21, 74, 57, 11)), (DK, U(*[R(29, y, 43, 6) for y in (36, 48.3, 60.8)]))])
redo('co19', [(GR, X(L['co19'][2][0][1], S('M30 30L70 70M70 30L30 70', 4, 'b')))]); redo('co20', [(GR, C(50, 50, 36.5)), ('#323232', LOGO(22.5, 23, 55))])
# batteries, pills, stars, hearts, sound
for n in range(4): redo(f'mi{27+n}', fg(box(14, 23, 77, 47, 3.6), R(7, 38, 8, 17), *[R(x, 34, 14, 25) for x in (65.5, 45.5, 27)[:n]]))
pil = lambda y: box(38, y, 27, 15, 2.8, 6.5)
for n in range(4): redo(f'mi{21+n}', [(None, U(*[pil(y) for y in (19, 42, 66)]))] + ([('#a3a5a4', U(*[R(41.5, y+3.5, 20, 8, 3.5) for y in (66, 42, 19)[:n]]))] if n else []))
SF = fat(star(50, 54, 38, .37), 6); SO = X(SF, star(50, 54, 38, .37)); redo('mi11', fg(SO)); redo('mi12', fg(SO, I(SF, R(0, 0, 50, 100)))); redo('mi13', fg(SF)); redo('mi14', fg(SF)); redo('mi15', [(None, SF), ('#69767d', star(50, 54, 38, .37))])
redo('mi17', fg(stretch(HEART, 20.5, 20, 59.5, 60), R(77, 17, 15, 4.3)))
redo('mi40', [(c, q) for c, q in place(L['mi40'][2][:2], *json.load(open(HERE + '/boxes.json'))['mi40'])] + [(K, U(R(46, 35.5, 7.5, 22), R(46, 65, 7.5, 7)))]); redo('mi65', [('#d81f26', C(50, 50, 29)), (W, U(P('45.5,31 55,31 53.5,58 47,58'), C(50.3, 67, 5.3)))])
for i, n in ((7, 1), (8, 2), (9, 2), (10, 3)): redo(f'mi{i}', fg(P('14,38 25,38 47,19 47,83 25,64 14,64'), *[S(f'M{x} {a}Q{x+q} 51 {x} {102-a}', 3.6, 'b') for x, a, q in ((53, 38, 10), (61, 31.5, 17), (69, 25, 24))[:n]]))
redo('mi25', fg(X(P('30,38 72,38 67,51 22,51'), fat(stretch(PAD, 57.5, 47, 20.5, 15.5), 3)), stretch(PAD, 57.5, 47, 20.5, 15.5)))
redo('mi57', fg(D('M14 28Q14 22 20 22H44Q48 22 50 25L51.5 28Q53 29.5 56 29.5H80Q86 29.5 86 36V74Q86 81 80 81H20Q14 81 14 75Z'))); redo('ke14', fg(S('M35 34Q36 20 50 20Q65 20 65 34Q65 43 57 48Q51 52 51 62', 10, 'b'), R(45.5, 69, 11, 11))); redo('ke13', fg(P('43,15 57,15 54.5,62 45.5,62'), R(44, 72, 12, 12))); redo('ke25', fg(D('M29 14C31 42 69 42 71 14H78C76 52 24 52 22 14Z')))
redo('ke18', fg(R(45, 25, 8, 9), D('M45 49H53V58Q53 66 46 68L45 64.5Q49 63 49 58H45Z'))); redo('ke22', fg(D('M44 10H55V20Q54 32 46 35L44.5 31Q49 28 49 21H44Z')))
redo('mi42', fg(X(R(30, 18, 40, 65, 8), R(37.5, 26, 25, 46)))); redo('sy83', fg(S('M24 80V61H76V80Q50 67 24 80Z', 1.6, 'b')))
redo('ke2', fg(D('M55 18V66H46V33Q42 36 38 37V29.5Q45 26 48 18Z'))); redo('sy46', fg(X(stretch(PAD, 51, 38, 36, 25), fat(P('24,46 37,46 37,38 57,50.5 37,63 37,55 24,55'), 3.4)), P('24,46 37,46 37,38 57,50.5 37,63 37,55 24,55')))
redo('mi56', fg(P('21,45.5 38,45.5 38,35 50,49.5 38,64 38,53.5 21,53.5'), S('M50 37L74.5 62M74.5 37L50 62', 3.6, 'b'))); redo('mi45', fg(X(BL, S('M20 23L84 87', 9.5, 'b')), S('M18 18L80 80', 5.5, 'b')))
redo('sy5', fg(O(49.5, 50, 29.2, 6.8), R(20, 47, 59, 6), X(EL(49.5, 50, 14.2, 31), EL(49.5, 50, 9.2, 26)), S('M31 31Q49.5 43 68 31', 5.4, 'b'), S('M31 69Q49.5 57 68 69', 5.4, 'b')))
redo('mi45', fg(X(BL, S('M13 11.5L86 85', 12.4, 'b')), S('M19 17.5L78 77', 8, 'b')))
FF = D('M39 68V42H35V38H39V36.5Q39 25 50 25Q55 25 61 27V68H56V30.5Q53 29.3 50 29.3Q44 29.3 44 36.5V38H51V42H44V68Z'); redo('mi47', fg(FF))
redo('mi48', fg(D('M39 68V42H35V38H39V36.5Q39 25 50 25Q55 25 58.7 26.7L57.3 30.7Q53.5 29.3 50 29.3Q44 29.3 44 36.5V38H61V68H56V42H44V68Z')))
# symbols traced from a picture (tools/trace.py) replace the drawn ones
for f in sorted(os.listdir(HERE + '/art')):
    lay = []
    for c, x, y, d in json.load(open(f'{HERE}/art/{f}'))['layers']:
        q = Path(); D(d).draw(TransformPen(q.getPen(glyphSet=None), (1, 0, 0, 1, x, y))); lay.append((c, q))
    redo(f[:-5], lay)
# every symbol sits exactly where the console's own does
for i, b in json.load(open(HERE + '/boxes.json')).items():
    L[i] = (*L[i][:2], place(L[i][2], *b), L[i][3])
# fine tuning: every contour has its own small shift and stretch (tools/parts.json)
def contours(p):
    out = []
    for c in U(p).contours:
        q = Path(); c.draw(q.getPen(glyphSet=None)); out.append(q)
    return out
def nudge(q, t):
    l, tp, r, b = q.bounds; return stretch(q, l+t[0], tp+t[1], max(.3, r-l+t[2]-t[0]), max(.3, b-tp+t[3]-t[1]))
def tuned(layers, parts):
    res = []; parts = iter(parts)
    for c, p in layers:
        out = Path()
        for q in contours(p): out = op(out, nudge(q, next(parts)), PathOp.XOR)
        res.append((c, out))
    return res
if os.path.exists(HERE + '/parts.json') and not os.environ.get('NO_PARTS'):
    for i, t in json.load(open(HERE + '/parts.json')).items(): L[i] = (*L[i][:2], tuned(L[i][2], t), L[i][3])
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
