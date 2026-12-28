#!/usr/bin/env python3
"""Prepare deck media.
  crop a screenshot:   prep_media.py crop <in.png> <out.jpg> x0 y0 x1 y1
  photo (B&W, sized):  prep_media.py photo <in.jpg> <out.jpg> [--color]
  shrink folder:       prep_media.py shrink <dir>          (max 1500px, JPEG q82)
  film grain tile:     prep_media.py grain <out.png>
Boxes are in pixels of the source (screenshots are usually 2x the CSS viewport)."""
import sys, glob, random
from PIL import Image, ImageOps
cmd = sys.argv[1]
def save(im, out):
    im.thumbnail((1500, 1500)); im.save(out, quality=82, optimize=True, progressive=True); print(out, im.size)
if cmd == 'crop':
    src, out, *box = sys.argv[2:]; im = Image.open(src).convert('RGB')
    x0, y0, x1, y1 = map(int, box); W, H = im.size
    save(im.crop((x0, y0, min(x1, W), min(y1, H))), out)
elif cmd == 'photo':
    src, out = sys.argv[2:4]; im = Image.open(src)
    im = im.convert('RGB') if '--color' in sys.argv else ImageOps.autocontrast(im.convert('L'), cutoff=0.5)
    save(im, out)
elif cmd == 'shrink':
    for f in glob.glob(sys.argv[2] + '/*.jpg'): save(Image.open(f), f)
elif cmd == 'grain':
    random.seed(3); n = Image.new('L', (300, 300)); n.putdata([random.randint(0, 255) for _ in range(90000)])
    w = Image.new('RGBA', (300, 300), (255, 255, 255, 0)); w.putalpha(n.point(lambda v: int(v * 0.07))); w.save(sys.argv[2]); print(sys.argv[2])
