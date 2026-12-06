"""Add the PowerDirector-rendered MP4 to the project open in Resolve, in a bin called "reference".

Usage: python import_reference.py "<rendered.mp4>"      (Resolve Studio running)

export_frames.py --ref reads frames from the first clip in that bin. Do this in a scratch project,
not in the project you are delivering.
"""
import sys, os
if len(sys.argv) < 2:
    raise SystemExit(__doc__)
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # requirements_check.py
sys.dont_write_bytecode = True
import requirements_check
requirements_check.resolve_slideshows()
from resolve_slideshows.resolve_api import connect

resolve = connect()
pm = resolve.GetProjectManager()
proj = pm.GetCurrentProject()
mp = proj.GetMediaPool()
root = mp.GetRootFolder()
before = mp.GetCurrentFolder()
ref = next((sf for sf in root.GetSubFolderList() if sf.GetName() == "reference"), None) or mp.AddSubFolder(root, "reference")
mp.SetCurrentFolder(ref)
if not ref.GetClipList():
    mp.ImportMedia([sys.argv[1]])          # plain list of paths; the dict form returned nothing in 21.2
mp.SetCurrentFolder(before)
print("project:", proj.GetName(), "| reference clips:",
      [(c.GetName(), c.GetClipProperty("FPS"), c.GetClipProperty("Frames")) for c in ref.GetClipList()])
print("save:", pm.SaveProject())
