"""Steps 1-3 in one go: PowerDirector .pds -> model.json -> dims.json -> FCPXML + plan.

Usage: python convert_pds.py "<path to project.pds>" [--work DIR] [--title NAME] [--src-fps N]
                             [--relocate "<old folder>" "<new folder>"]

--relocate   read the files the project keeps in <old folder> from <new folder> instead, where a file of the same
             name exists there (a song the project still points to outside the slideshow's own folder, say).

Nothing is written next to the .pds and Resolve is not touched. Output goes to
    <this folder>\\conversions\\<title>\\      (override with --work)
The script finishes by printing the build-resolve command for step 4.

Steps 2 to 4 are done by the resolve-slideshows package, which has to be installed in the Python that runs this
(see README.md and requirements_check.py).
"""
import sys, os, json

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True          # no __pycache__ folders next to the scripts
import requirements_check
requirements_check.resolve_slideshows()
import parse_pds
from resolve_slideshows import probe_media, gen_fcpxml


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    if len(sys.argv) < 2 or sys.argv[1].startswith("--"):
        raise SystemExit(__doc__)
    pds = os.path.abspath(sys.argv[1])
    if not os.path.isfile(pds):
        raise SystemExit("not found: " + pds)
    title = arg("--title", os.path.splitext(os.path.basename(pds))[0])
    work = os.path.abspath(arg("--work", os.path.join(HERE, "conversions", title)))
    os.makedirs(work, exist_ok=True)
    if arg("--src-fps"):
        gen_fcpxml.SRC_FPS = int(arg("--src-fps"))

    model_path = os.path.join(work, "model.json")
    dims_path = os.path.join(work, "dims.json")
    fcpxml_path = os.path.join(work, title + ".fcpxml")

    print("== 1. parse", pds)
    parse_pds.main(pds, model_path)
    model = json.load(open(model_path, encoding="utf-8"))
    if "--relocate" in sys.argv:
        i = sys.argv.index("--relocate")
        old, new = (os.path.normcase(os.path.normpath(a)) for a in sys.argv[i + 1:i + 3])
        for m in model["media"]:
            there = os.path.join(sys.argv[i + 2], os.path.basename(m["src"]))
            if os.path.normcase(os.path.normpath(os.path.dirname(m["src"]))) == old and os.path.isfile(there):
                print(f"  relocated: {m['name']} is read from {sys.argv[i + 2]}")
                m["src"] = os.path.normpath(there)
        json.dump(model, open(model_path, "w", encoding="utf-8"), indent=1)
    print("== 2. probe media")
    probe_media.probe(model, dims_path)
    print("== 3. generate FCPXML")
    root, summary = gen_fcpxml.build(model, gen_fcpxml.load_dims(dims_path), title)
    plan_path = gen_fcpxml.write(root, summary, fcpxml_path)

    drp = os.path.join(os.path.dirname(pds), title + ".drp")
    print("\nNext (Resolve Studio must be running):")
    print(f'  "{sys.executable}" -m resolve_slideshows build-resolve "{fcpxml_path}" "{plan_path}" '
          f'--project "{title}" --timeline "{title}" --create --organize --export-drp "{drp}"')
    if summary["warnings"]:
        print(f"\n{len(summary['warnings'])} WARNING(S) above: parts of the PowerDirector project were not converted.")


if __name__ == "__main__":
    main()
