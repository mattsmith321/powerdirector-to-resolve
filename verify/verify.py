"""Numerically compare Resolve frames and reference (PowerDirector-rendered) frames against the
PowerDirector motion model (linear interpolation of the source rectangle).

Usage (venv python): python verify.py <model.json> <plan.json> <frames_dir> <tag> [--clips 0,1,2] [--noref]

For every test frame it reports
  t_pd    : where PowerDirector should be along the motion (0..1)
  ref  t* : best-fitting position along the PD motion for the reference frame, and residual error
  mine t* : same for the Resolve timeline frame
  mad(mine,ref): direct difference between the two frames (0 = identical, ~0.1 is a close match)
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
W, H = 240, 135
_cache = {}


def source(path):
    if path not in _cache:
        im = ImageOps.exif_transpose(Image.open(path)).convert("L")
        im.thumbnail((2016, 2016))
        _cache[path] = im
    return _cache[path]


def render(im, rect):
    iw, ih = im.size
    x0 = (rect[0] - rect[2] / 2) * iw
    y0 = (rect[1] - rect[3] / 2) * ih
    x1 = (rect[0] + rect[2] / 2) * iw
    y1 = (rect[1] + rect[3] / 2) * ih
    out = im.transform((W, H), Image.EXTENT, (x0, y0, x1, y1), resample=Image.BILINEAR, fillcolor=0)
    return np.asarray(out, dtype=np.float32)


def norm(a):
    a = a - a.mean()
    s = a.std()
    return a / s if s > 1e-6 else a


def load_frame(path):
    im = Image.open(path).convert("L").resize((W, H), Image.BILINEAR)
    return np.asarray(im, dtype=np.float32)


def mad(a, b):
    return float(np.abs(norm(a) - norm(b)).mean())


def rect_at(k0, k1, t):
    return [k0[i] + t * (k1[i] - k0[i]) for i in range(4)]


def best_t(im, k0, k1, frame):
    best = (9e9, None)
    for t in np.arange(-0.30, 1.3001, 0.01):
        d = mad(render(im, rect_at(k0, k1, t)), frame)
        if d < best[0]:
            best = (d, float(t))
    return best[1], best[0]


def main():
    model = json.load(open(sys.argv[1], encoding="utf-8"))
    plan = load_plan(sys.argv[2])
    fdir, tag = sys.argv[3], sys.argv[4]
    clips = None
    if "--clips" in sys.argv:
        clips = [int(x) for x in sys.argv[sys.argv.index("--clips") + 1].split(",")]
    use_ref = "--noref" not in sys.argv
    media = {m["id"]: m for m in model["media"]}
    vclips = picture_clips(model)
    print("clip frame  t_pd | ref t*   err  | mine t*  err  | dt(mine-pd) frames | mad(mine,ref)  file")
    lags, mads = [], []
    for tf in test_frames(plan, clips):
        i, f = tf["clip"], tf["frame"]
        pc = plan["clips"][i]
        c = vclips[i]
        kf = c["motion"]["keyframes"]
        k0 = [kf[0][k] for k in ("cx", "cy", "w", "h")]
        k1 = [kf[1][k] for k in ("cx", "cy", "w", "h")]
        dur = pc["model_end"] - pc["model_start"]
        t_pd = (f - pc["model_start"]) / dur
        im = source(media[c["media_id"]]["src"])
        mine_p = os.path.join(fdir, "%s_f%04d.jpg" % (tag, f))
        ref_p = os.path.join(fdir, "ref_f%04d.jpg" % f)
        cols = ["%4d %5d %5.2f |" % (i, f, t_pd)]
        ref = mine = None
        if use_ref and os.path.exists(ref_p):
            ref = load_frame(ref_p)
            t, e = best_t(im, k0, k1, ref)
            cols.append("%5.2f %6.3f |" % (t, e))
        else:
            cols.append("   -      -  |")
        if os.path.exists(mine_p):
            mine = load_frame(mine_p)
            t, e = best_t(im, k0, k1, mine)
            lag = (t - t_pd) * dur
            lags.append(lag)
            cols.append("%5.2f %6.3f | %+6.1f            |" % (t, e, lag))
        else:
            cols.append("   -      -  |    -              |")
        if ref is not None and mine is not None:
            m = mad(mine, ref)
            mads.append(m)
            cols.append("%6.3f" % m)
        cols.append("  " + pc["name"])
        print(" ".join(cols))
    if lags:
        print("mine: mean |lag| %.1f frames, max |lag| %.1f frames" % (np.mean(np.abs(lags)), np.max(np.abs(lags))))
    if mads:
        print("mine vs ref: mean mad %.3f, max mad %.3f" % (np.mean(mads), np.max(mads)))


if __name__ == "__main__":
    main()
