"""Turns a transparent picture into flat colour layers for the font.

Usage: python3 tools/trace.py picture.png tools/art/ID.json   (needs: pip install pillow 'vtracer>=1.0')
"""
import json, re, sys
import vtracer
from PIL import Image

SIZE = 940
im = Image.open(sys.argv[1]).convert('RGBA')
im = im.crop(im.getchannel('A').point(lambda a: 255 if a > 127 else 0).getbbox())
im = im.convert('RGBa').resize((round(im.width*SIZE/im.height), SIZE), Image.LANCZOS).convert('RGBA')
a = im.getchannel('A').point(lambda a: 255 if a > 127 else 0)
# fixed colour steps keep the soft metal gradients from melting into one tone
im = im.convert('RGB').quantize(110, Image.Quantize.MEDIANCUT, kmeans=4, dither=Image.Dither.NONE).convert('RGBA'); im.putalpha(a)
svg = vtracer.Config(filter_speckle=6, color_precision=8, layer_difference=0, corner_threshold=70, path_precision=0, optimize=0).convert_pixels(im.tobytes(), *im.size)
out = []
for tag in re.findall(r'<path[^>]*>', svg):
    d = re.search(r' d="([^"]+)"', tag)[1]; c = re.search(r'fill="(#\w+)"', tag)[1].lower(); t = re.search(r'translate\(([-\d.]+),\s*([-\d.]+)\)', tag)
    out.append([c, float(t[1]) if t else 0, float(t[2]) if t else 0, d.strip()])
json.dump({'size': im.size, 'layers': out}, open(sys.argv[2], 'w'))
print(im.size, len(out), 'layers,', len({o[0] for o in out}), 'colours')
