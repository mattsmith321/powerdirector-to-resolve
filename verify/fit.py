"""Fit the actual on-screen placement of a photo in exported Resolve frames (venv python).

Usage: python fit.py <model.json> <plan.json> <frames_dir> <tag> --clips 14,17
Reports, per test frame: fitted displayed image width Dw (px at 1920x1080), centre offset (ox right, oy up),
next to the Zoom/Pan/Tilt the plan asked for at that frame.
"""
import sys, os, json
if len(sys.argv) < 5:
    raise SystemExit(__doc__)
import numpy as np
from PIL import Image, ImageOps
import pillow_heif
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
from testframes import load_plan, test_frames, picture_clips

pillow_heif.register_heif_opener()
W, H = 160, 90


def norm(a):
    a = a - a.mean()
    s = a.std()
    return a / s if s > 1e-6 else a


def render(im, dw, ox, oy):
    """image displayed dw px wide, centred at frame centre + (ox, -oy) (oy up)."""
    iw, ih = im.size
    dh = dw * ih / iw
    x0 = (0 - 960 - ox) / dw + 0.5
    x1 = (1920 - 960 - ox) / dw + 0.5
    y0 = (0 - 540 + oy) / dh + 0.5
    y1 = (1080 - 540 + oy) / dh + 0.5
    return np.asarray(im.transform((W, H), Image.EXTENT, (x0 * iw, y0 * ih, x1 * iw, y1 * ih), resample=Image.BILINEAR, fillcolor=0), dtype=np.float32)


def fit(im, frame):
    f = norm(frame)
    best = (9e9, None)
    for dw in np.geomspace(500, 5000, 47):
        for ox in np.arange(-1200, 1201, 60):
            for oy in np.arange(-1500, 1501, 60):
                e = float(np.abs(norm(render(im, dw, ox, oy)) - f).mean())
                if e < best[0]:
                    best = (e, (dw, ox, oy))
    for step_s, step_p in ((1.02, 15), (1.005, 4), (1.002, 1)):
        dw, ox, oy = best[1]
        for a in (-2, -1, 0, 1, 2):
            for b in (-2, -1, 0, 1, 2):
                for c in (-2, -1, 0, 1, 2):
                    cand = (dw * step_s ** a, ox + b * step_p, oy + c * step_p)
                    e = float(np.abs(norm(render(im, *cand)) - f).mean())
                    if e < best[0]:
                        best = (e, cand)
    return best


def main():
    model = json.load(open(sys.argv[1], encoding="utf-8"))
    plan = load_plan(sys.argv[2])
    fdir, tag = sys.argv[3], sys.argv[4]
    clips = [int(x) for x in sys.argv[sys.argv.index("--clips") + 1].split(",")]
    which = sys.argv[sys.argv.index("--which") + 1] if "--which" in sys.argv else tag
    media = {m["id"]: m for m in model["media"]}
    vclips = picture_clips(model)
    for tf in test_frames(plan, clips):
        i, f = tf["clip"], tf["frame"]
        pc = plan["clips"][i]
        im = ImageOps.exif_transpose(Image.open(media[vclips[i]["media_id"]]["src"])).convert("L")
        im.thumbnail((1600, 1600))
        fr = np.asarray(Image.open(os.path.join(fdir, "%s_f%04d.jpg" % (which, f))).convert("L").resize((W, H), Image.BILINEAR), dtype=np.float32)
        e, (dw, ox, oy) = fit(im, fr)
        k0, k1 = pc["keyframes"][0], pc["keyframes"][-1]
        t = (f - pc["model_start"]) / (pc["model_end"] - pc["model_start"])
        z = k0["zoom"] + t * (k1["zoom"] - k0["zoom"])
        pan = k0["pan"] + t * (k1["pan"] - k0["pan"])
        tilt = k0["tilt"] + t * (k1["tilt"] - k0["tilt"])
        print("clip %2d f%4d %-26s img %dx%d | fitted Dw %7.1f ox %7.1f oy %7.1f err %.3f | asked zoom %.4f pan %7.1f tilt %7.1f | Dw/zoom %7.1f ox/pan %s oy/tilt %s" % (
            i, f, pc["name"], im.size[0], im.size[1], dw, ox, oy, e, z, pan, tilt, dw / z,
            ("%.3f" % (ox / pan)) if abs(pan) > 20 else "  -  ", ("%.3f" % (oy / tilt)) if abs(tilt) > 20 else "  -  "))


if __name__ == "__main__":
    main()
