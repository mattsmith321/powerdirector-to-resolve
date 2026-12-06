"""Export an explicit list of frames from the current timeline or from the reference clip.
Usage: python extra_frames.py <out_dir> <tag|ref> <f1,f2,...> [--project NAME]"""
import sys, os
if len(sys.argv) < 4:
    raise SystemExit(__doc__)
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # requirements_check.py
sys.dont_write_bytecode = True
import requirements_check
requirements_check.resolve_slideshows()
from resolve_slideshows.resolve_api import bmd
out_dir, tag, frames = sys.argv[1], sys.argv[2], [int(x) for x in sys.argv[3].split(",")]
r = bmd.scriptapp("Resolve"); pm = r.GetProjectManager()
if "--project" in sys.argv:
    name = sys.argv[sys.argv.index("--project") + 1]
    if pm.GetCurrentProject().GetName() != name:
        pm.SaveProject()
        if not pm.LoadProject(name):
            raise SystemExit("cannot load " + name)
proj = pm.GetCurrentProject()
print("project:", proj.GetName())
if tag == "ref":
    root = proj.GetMediaPool().GetRootFolder()
    src = [sf for sf in root.GetSubFolderList() if sf.GetName() == "reference"][0].GetClipList()[0]
else:
    src = proj.GetCurrentTimeline()
    print("timeline:", src.GetName())
ok = 0
for f in frames:
    res = src.ExportFrame(f, {"outputType": "file", "filePath": os.path.join(out_dir, "%s_f%04d.jpg" % (tag, f)), "maxDimension": 960, "quality": 92})
    ok += 1 if res.get("success") else 0
print("exported", ok, "of", len(frames))
