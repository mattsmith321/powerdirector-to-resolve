"""Export test frames from a Resolve timeline and/or the reference clip (Resolve Studio running).

Usage: python export_frames.py <plan.json> <out_dir> <tag> <timeline_name|-> [--ref] [--clips 0,1,2]
The project currently open in Resolve is used.
"""
import sys, os
if len(sys.argv) < 5:
    raise SystemExit(__doc__)
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # requirements_check.py
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import requirements_check
requirements_check.resolve_slideshows()
from resolve_slideshows.resolve_api import bmd
from testframes import load_plan, test_frames

plan_path, out_dir, tag, tl_name = sys.argv[1:5]
clips = None
if "--clips" in sys.argv:
    clips = [int(x) for x in sys.argv[sys.argv.index("--clips") + 1].split(",")]
os.makedirs(out_dir, exist_ok=True)
frames = sorted({t["frame"] for t in test_frames(load_plan(plan_path), clips)})

resolve = bmd.scriptapp("Resolve")
proj = resolve.GetProjectManager().GetCurrentProject()
print("project:", proj.GetName(), "| frames:", len(frames))
if tl_name != "-":
    tl = None
    for i in range(1, proj.GetTimelineCount() + 1):
        t = proj.GetTimelineByIndex(i)
        if t.GetName() == tl_name:
            tl = t
    if not tl:
        raise SystemExit("timeline not found: " + tl_name)
    proj.SetCurrentTimeline(tl)
    ok = 0
    for f in frames:
        r = tl.ExportFrame(f, {"outputType": "file", "filePath": os.path.join(out_dir, "%s_f%04d.jpg" % (tag, f)), "maxDimension": 960, "quality": 92})
        ok += 1 if r.get("success") else 0
        if not r.get("success"):
            print("  FAIL", f, r.get("error"))
    print("timeline frames exported:", ok)
if "--ref" in sys.argv:
    root = proj.GetMediaPool().GetRootFolder()
    ref = [sf for sf in root.GetSubFolderList() if sf.GetName() == "reference"][0].GetClipList()[0]
    ok = 0
    for f in frames:
        r = ref.ExportFrame(f, {"outputType": "file", "filePath": os.path.join(out_dir, "ref_f%04d.jpg" % f), "maxDimension": 960, "quality": 92})
        ok += 1 if r.get("success") else 0
        if not r.get("success"):
            print("  FAIL ref", f, r.get("error"))
    print("reference frames exported:", ok)
