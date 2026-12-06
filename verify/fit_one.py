"""Measure where a photo sits in exported Resolve frames (the environment's Python).

Usage: python fit_one.py <source photo> <exported frame.jpg> [<another frame.jpg> ...]
Prints, per frame, the fitted width of the photo on screen and its offset from the centre.
"""
import sys, os, numpy as np
if len(sys.argv) < 3:
    raise SystemExit(__doc__)
from PIL import Image, ImageOps
import pillow_heif
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import fit as F
pillow_heif.register_heif_opener()
src = sys.argv[1]
im = ImageOps.exif_transpose(Image.open(src)).convert("L"); im.thumbnail((1600, 1600))
iw, ih = im.size
for p in sys.argv[2:]:
    fr = np.asarray(Image.open(p).convert("L").resize((F.W, F.H), Image.BILINEAR), dtype=np.float32)
    e, (dw, ox, oy) = F.fit(im, fr)
    dh = dw * ih / iw
    # visible window in normalised image coords
    x0 = (0 - 960 - ox) / dw + 0.5; x1 = (1920 - 960 - ox) / dw + 0.5
    y0 = (0 - 540 + oy) / dh + 0.5; y1 = (1080 - 540 + oy) / dh + 0.5
    print("%-22s Dw %7.1f ox %6.1f oy %6.1f err %.3f | visible image window: x %.3f..%.3f  y %.3f..%.3f  (cx %.3f cy %.3f w %.3f h %.3f)" % (
        os.path.basename(p), dw, ox, oy, e, x0, x1, y0, y1, (x0+x1)/2, (y0+y1)/2, x1-x0, y1-y0))
