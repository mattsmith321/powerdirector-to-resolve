"""Check that the resolve-slideshows package can be imported, or stop with a message that says what to do.

    import requirements_check
    requirements_check.resolve_slideshows()
    from resolve_slideshows import gen_fcpxml, probe_media

resolve-slideshows does the Resolve side of a conversion (probe_media, gen_fcpxml, build_resolve, resolve_api).
It is a separate repository and has to be installed in the Python that runs these scripts.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))


def resolve_slideshows():
    try:
        import resolve_slideshows       # noqa: F401
        return
    except ImportError:
        pass
    sibling = os.path.join(os.path.dirname(HERE), "resolve-slideshows")
    python = os.path.join(sibling, ".venv", "Scripts", "python.exe") if os.name == "nt" \
        else os.path.join(sibling, ".venv", "bin", "python")
    lines = ["This needs the resolve-slideshows package, and the Python running it does not have it:",
             "  " + sys.executable, ""]
    if os.path.isfile(python):
        lines += ["resolve-slideshows is set up next to this folder. Run this script with its Python instead:",
                  "  " + python]
    elif os.path.isdir(sibling):
        lines += ["resolve-slideshows is next to this folder but not set up. Run its setup_env.py, then run this",
                  "script with the Python it reports:", "  " + python]
    else:
        lines += ["Clone https://github.com/mattsmith321/resolve-slideshows next to this folder and run its",
                  "setup_env.py, then run this script with the Python it reports. Or install the package into",
                  "your own Python: pip install git+https://github.com/mattsmith321/resolve-slideshows"]
    raise SystemExit("\n".join(lines))
