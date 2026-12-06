"""Regression check: regenerate the example timeline and compare it with the copy kept in examples.

Usage: python regression_check.py

Runs gen_fcpxml's build (from the resolve-slideshows package) on examples\\<project>\\model.json and dims.json
and compares the FCPXML and the plan with the ones stored beside them. Needs no media, no ExifTool and no
Resolve, so it runs anywhere that package is installed.
They must be identical unless a change to gen_fcpxml.py was meant to alter the output; in that case, check the
new output in Resolve first and then replace the stored files.
"""
import json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import requirements_check
requirements_check.resolve_slideshows()
from resolve_slideshows import gen_fcpxml


def check(folder):
    title = os.path.basename(folder)
    model = json.load(open(os.path.join(folder, "model.json"), encoding="utf-8"))
    dims = gen_fcpxml.load_dims(os.path.join(folder, "dims.json"))
    root, summary = gen_fcpxml.build(model, dims, title)
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, title + ".fcpxml")
        plan_path = gen_fcpxml.write(root, summary, out)
        new_xml = open(out, encoding="utf-8").read()
        new_plan = json.load(open(plan_path, encoding="utf-8"))
    old_xml = open(os.path.join(folder, title + ".fcpxml"), encoding="utf-8").read()
    old_plan = json.load(open(os.path.join(folder, title + ".plan.json"), encoding="utf-8"))
    ok = True
    if new_xml != old_xml:
        ok = False
        pairs = list(zip(old_xml.splitlines(), new_xml.splitlines()))
        first = next((i for i, (a, b) in enumerate(pairs) if a != b), len(pairs))
        print(f"  FCPXML differs from line {first + 1}")
        if first < len(pairs):
            print("    stored:", pairs[first][0].strip()[:150])
            print("    new   :", pairs[first][1].strip()[:150])
    if new_plan != old_plan:
        ok = False
        print("  plan differs in:", sorted(k for k in set(old_plan) | set(new_plan) if old_plan.get(k) != new_plan.get(k)))
    return ok


if __name__ == "__main__":
    examples = os.path.join(HERE, "examples")
    bad = 0
    for name in sorted(os.listdir(examples)):
        folder = os.path.join(examples, name)
        if os.path.isfile(os.path.join(folder, "model.json")):
            print("==", name)
            good = check(folder)
            print("  identical" if good else "  DIFFERENT")
            bad += not good
    raise SystemExit(1 if bad else 0)
