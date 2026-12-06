"""Shared: choose test frames from a plan.json (pure python, no dependencies)."""
import json


def load_plan(path):
    return json.load(open(path, encoding="utf-8"))


def picture_clips(model):
    """Clips of the main picture track in timeline order (same choice as gen_fcpxml.pick_tracks)."""
    vtracks = [t for t in model["tracks"] if t["type"] == "VIDEO" and t["clips"]]
    vt = max(vtracks, key=lambda t: len(t["clips"]))
    return sorted(vt["clips"], key=lambda c: c["start_s"])


def test_frames(plan, clip_indices=None, margin=32):
    """Frames where exactly one still clip is on screen (outside dissolves): start, middle, end of each clip."""
    out = []
    clips = plan["clips"]
    n = len(clips)
    for c in clips:
        if c["kind"] != "image" or "dynamic_zoom" not in c:
            continue
        if clip_indices is not None and c["index"] not in clip_indices:
            continue
        lo = c["model_start"] + (margin if c["index"] > 0 else 35)
        hi = c["model_end"] - (margin if c["index"] < n - 1 else 35)
        for f in (lo, (lo + hi) // 2, hi):
            out.append({"clip": c["index"], "frame": f})
    return out
