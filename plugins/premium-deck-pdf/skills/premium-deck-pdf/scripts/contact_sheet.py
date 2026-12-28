#!/usr/bin/env python3
"""Tile page PNGs into contact sheets for eyeball QA or a one-glance overview.
usage: python3 contact_sheet.py <glob> <out_prefix> [--cols 2] [--w 960] [--per 8]
  QA:       contact_sheet.py 'qa/pv_p*.png' qa/sheet --cols 2 --per 8
  overview: contact_sheet.py 'pdfpv-*.png' overview --cols 4 --w 480 --per 999
Files are sorted by the number in their name."""
import sys, glob, re, argparse
from PIL import Image
ap = argparse.ArgumentParser(); ap.add_argument('pattern'); ap.add_argument('out')
ap.add_argument('--cols', type=int, default=2); ap.add_argument('--w', type=int, default=960); ap.add_argument('--per', type=int, default=8)
a = ap.parse_args()
num = lambda f: int((re.findall(r'(\d+)(?=\.png$)', f) or ['0'])[0])
fs = sorted(glob.glob(a.pattern), key=num)
h = int(a.w * 9 / 16); g = 8
for k in range(0, len(fs), a.per):
    chunk = fs[k:k + a.per]; rows = (len(chunk) + a.cols - 1) // a.cols
    c = Image.new('RGB', (a.cols * a.w + (a.cols + 1) * g, rows * h + (rows + 1) * g), '#2a2a2a')
    for i, f in enumerate(chunk):
        im = Image.open(f).convert('RGB').resize((a.w, h))
        c.paste(im, (g + (i % a.cols) * (a.w + g), g + (i // a.cols) * (h + g)))
    out = f"{a.out}{k // a.per}.png" if len(fs) > a.per else f"{a.out}.png"
    c.save(out); print(out, len(chunk), 'pages')
