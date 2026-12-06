# Working in this repository

`powerdirector-to-resolve` converts a CyberLink PowerDirector slideshow project (`.pds`) into a DaVinci Resolve Studio project made from native Resolve features. It only reads the `.pds`. Everything on the Resolve side is done by the separate `resolve-slideshows` package, which has to be installed in the Python that runs these scripts. `README.md` says how to set that up and how to run a conversion.

Read `docs\development-notes.md` before changing a script, and add to it when something new is learned. What Resolve's importer and scripting API accept is in the development notes of `resolve-slideshows`; read those too.

## Rules when converting a project

- Never modify, move, copy over or delete anything in a slideshow's source folder. The `.pds` and its media are only read. The only file ever written there is the `.drp`, and only when asked.
- Work files go in `conversions\<project name>\` here, or wherever `--work` says.
- One step at a time. Run the dry run (`convert_pds.py`) and report its notes and warnings before building anything in Resolve.
- Resolve has to be started by the user, with a project open. Say so before running `build-resolve`, which switches the project that is open, and let the user save first.
- Never overwrite an existing Resolve project or `.drp`. The commands refuse; do not work around that.
- Do experiments in a scratch Resolve project with an obviously throwaway name, and delete it afterwards.
- Build with Resolve's own features, even where a workaround would match PowerDirector more exactly. The aim is a project a person could have made by hand and can keep editing.
- Leave Resolve at its defaults: no colour management, no grading.
- When the converter stops or warns, say what it found. Do not guess at what an undecoded part of a project means.

## Rules when changing the scripts

- Run them with the environment that `resolve-slideshows` sets up, for example `..\resolve-slideshows\.venv\Scripts\python regression_check.py` on Windows.
- After any change here or in `resolve-slideshows`, run `regression_check.py`. It regenerates the example's timeline and compares it with the stored copy; they must be identical unless the change was meant to alter the output.
- The model that `parse_pds.py` writes is read by `gen_fcpxml` in `resolve-slideshows`, which other tools feed as well. Keep PowerDirector's own names on this side: the parser translates them into the model's neutral ones (a plain video fade is `fade`).
- Nothing personal goes into this repository: no names, no photos, no paths from anyone's computer, in code, documents, examples or commit messages. The example's paths are placeholders.
- Documents live in `docs\`, named in lowercase with hyphens. Only `README.md`, `CLAUDE.md` and `LICENSE` sit at the top.
