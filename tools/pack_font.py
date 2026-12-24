"""Pack a licensed font, unmodified, inside a script so the site never serves it as a font file.
usage: python3 tools/pack_font.py FONT.otf type.js   (keep the original font out of the repository)"""
import base64, sys
data = bytes(b ^ 0x5A for b in open(sys.argv[1], 'rb').read())
open(sys.argv[2], 'w').write('''/* Thmanyah Serif Display Black, (c) Thmanyah (font.thmanyah.com). Packed for this site only; do not extract or redistribute. */
(() => {
  const s = atob("%s"), d = new Uint8Array(s.length);
  for (let i = 0; i < d.length; i++) d[i] = s.charCodeAt(i) ^ 90;
  // every weight maps to the one supplied cut, and only Arabic text uses it
  const f = new FontFace('Thmanyah', d, { weight: '100 900', unicodeRange: 'U+600-6FF,U+750-77F,U+200C-200F,U+FB50-FDFF,U+FE70-FEFC' });
  document.fonts.add(f); f.load();
})();
''' % base64.b64encode(data).decode())
