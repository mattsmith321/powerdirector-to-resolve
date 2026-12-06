# powerdirector-to-resolve

Converts a CyberLink PowerDirector slideshow project (`.pds`) into a DaVinci Resolve project built from native Resolve features: Dynamic Zoom for the pan and zoom, Cross Dissolves for the fades, trimmed clips for the videos.

This repository only reads the `.pds`. Everything on the Resolve side (generating the timeline file, building the project, rendering, backing it up) is done by the [resolve-slideshows](https://github.com/mattsmith321/resolve-slideshows) package, which this one needs installed. That repository also makes new slideshows from scratch, with no PowerDirector project involved.

- **How to run it** is on this page.
- **Why it works the way it does**, the `.pds` file format, and everything that was tried and abandoned are in [docs/development-notes.md](docs/development-notes.md). What Resolve's importer and scripting API do is in the same page of `resolve-slideshows`. Read both before changing any script.
- Adjusting the converted project by hand in Resolve is covered in `resolve-slideshows`: [editing-in-resolve.md](https://github.com/mattsmith321/resolve-slideshows/blob/main/docs/editing-in-resolve.md).

## Status (2026-12-06)

The converter was written for one person's slideshows, made in PowerDirector 23, and has been run on seven projects:

| Project | State |
| --- | --- |
| The example, `05 - Deep In The Heart Of Texas` (25 photos, 5 videos, one song) | Converted, built in Resolve and verified against the PowerDirector render. A fresh conversion still produces exactly the timeline stored in `examples`. |
| Two more slideshows of the same kind | Dry run passes with warnings: videos rotated inside PowerDirector, music volume changes, one audio transition |
| Three more | Dry run stops, because a file the project points to no longer exists (a fitted copy of the song in two, a photo in one) |
| A montage with titles (16 videos, 12 photos, nine titles) | Converted for the pictures, videos and song, and built in Resolve (12 photos checked against the PowerDirector render by eye); markers show where each title goes. Not converted: the nine titles, the transitions that straddle cuts, videos rotated inside PowerDirector, volume changes |

"Dry run" means steps 1 to 3 below, which only read the project and write to a work folder. The gaps are described in the development notes under *Open gaps*.

Expect a project made differently from these to need work. The converter stops, or warns, when it meets something it does not know.

## What you need

- **DaVinci Resolve Studio** (21.2 tested), running, for step 4. The free edition cannot be scripted from outside.
- **Python 3.10 or newer** on PATH (3.13 tested).
- **ExifTool**, on PATH or where its Windows installer puts it (`%LOCALAPPDATA%\Programs\ExifTool\exiftool.exe`), or set the `EXIFTOOL` environment variable.
- **resolve-slideshows**, installed in the Python that runs these scripts (see below).

Only Windows has been tested.

## Install

Clone the two repositories side by side and set up `resolve-slideshows`. Its setup makes the Python environment that both use:

```
git clone https://github.com/mattsmith321/resolve-slideshows
git clone https://github.com/mattsmith321/powerdirector-to-resolve
cd resolve-slideshows
python setup_env.py
cd ..\powerdirector-to-resolve
```

Run the scripts here with that environment's Python: `..\resolve-slideshows\.venv\Scripts\python` on Windows, `../resolve-slideshows/.venv/bin/python` on macOS. **`python` in the commands below means that one.** A script run with a Python that lacks the package stops and says which one to use.

The optional verification (step 5) needs `numpy`, `pillow` and `pillow-heif`, listed in `verify\requirements.txt`. That environment already has them.

## Converting a project

### Steps 1 to 3: read the project and generate the timeline file

```
python convert_pds.py "<path to project.pds>"
```

This reads the `.pds` (never writes to it or its folder), asks ExifTool about each photo, video and song, and writes four files to `conversions\<project name>\` in this folder:

| File | What it is |
| --- | --- |
| `model.json` | The PowerDirector timeline in plain form: clips, times, motion rectangles, transitions |
| `dims.json` | Size, orientation, duration and frame rate of every source file |
| `<name>.fcpxml` | The timeline in the form Resolve imports |
| `<name>.plan.json` | The layout the Resolve timeline is expected to have, plus notes and warnings |

Read the output before going on:

- **note** lines are deliberate small adjustments (see *Known differences* in the development notes).
- **WARNING** lines are parts of the PowerDirector project that were not carried over.
- If the script stops with a message, the project uses something the converter can't handle yet. Nothing has been changed; fix the cause or extend the converter.

### Step 4: build the Resolve project

`convert_pds.py` prints this command, filled in, when it finishes. `build-resolve` is a command of the resolve-slideshows package:

```
python -m resolve_slideshows build-resolve "<name>.fcpxml" "<name>.plan.json" --project "<name>" --timeline "<name>" --create --organize --export-drp "<folder of the .pds>\<name>.drp"
```

Resolve Studio must be running. This switches the project open in Resolve, so save your own work there first.

- `--create` makes a new 1920x1080, 29.97 fps project and refuses if one with that name already exists.
- `--organize` sorts the imported media into Photos, Videos and Music bins.
- `--export-drp` writes the `.drp` and refuses to overwrite an existing file.

The run is good when it ends with `PROBLEMS: none`. It checks every clip's name, position, media type and source In point against the plan, and that every photo has Dynamic Zoom enabled.

`python -m resolve_slideshows check-resolve` tests the connection to Resolve on its own and lists the projects in the library. The commands for what comes after a build (rendering, exporting a `.drp`, relinking, renaming) are listed in the `resolve-slideshows` README.

### Step 5 (optional): compare against the PowerDirector render

Used once, on the Texas project, to prove the motion matches. Do it in a scratch Resolve project, not the delivered one. All of these run from the `verify` folder.

1. Build into a scratch project: step 4 with a throwaway `--project` name and without `--export-drp`.
2. `python import_reference.py "<rendered.mp4>"` adds the PowerDirector render to a `reference` bin.
3. `python export_frames.py "<plan.json>" "<frames dir>" mine "<timeline name>" --ref` exports three test frames per photo from both.
4. `python verify.py "<model.json>" "<plan.json>" "<frames dir>" mine`. It reports, per frame, how far the Resolve motion is from PowerDirector's, in frames.
5. Delete the scratch project in Resolve's Project Manager.

The Texas result is in `examples\05 - Deep In The Heart Of Texas\verify_report.txt`: mean 0.4 frames, worst 1.0 frame.

## What is converted

| PowerDirector | Resolve | Converted |
| --- | --- | --- |
| Photos on the picture track | Still clips on V1 | Yes |
| Pan & Zoom on photos (start and end rectangle) | Dynamic Zoom, Linear | Yes |
| Fade transitions between clips | Cross Dissolve centred on the cut | Yes |
| Trimmed video clips with their sound | Trimmed clips on V1, their sound on an audio track | Yes, for sources of about 30 or 60 fps |
| Fade from and to black at the ends | Cross Dissolve on the outer clip edges | Yes |
| Music clip | Audio clip on its own track | Yes, position and trim only |
| Music volume changes and audio fades | | No (warning) |
| Pan & Zoom on video clips | | No (warning) |
| A rotation applied to a video inside PowerDirector | | No (warning). A phone video's own rotation is honoured by Resolve without help. |
| Videos at other frame rates (24, 25 fps) | | No (stops) |
| Titles | | No: recognised, listed in the plan with their text and times, and left out (warning) |
| Transitions that straddle a cut without the clips overlapping | | No (come out as straight cuts) |
| Extra video tracks, effects, speed changes | | No (warning or stops) |

Colour is deliberately left alone. Resolve stays at its defaults.

## Folder layout

```
powerdirector-to-resolve\
  README.md              this page
  CLAUDE.md              the rules Claude Code follows when working here
  LICENSE                MIT
  docs\development-notes.md   what was learned about .pds files and the conversion; read before changing scripts
  convert_pds.py         steps 1-3 in one command
  parse_pds.py           step 1: .pds -> model.json
  requirements_check.py  checks that the resolve-slideshows package is installed, or says what to do
  verify\                optional comparison against the PowerDirector render
  examples\              the files produced for the Texas project (use as a regression check)
  regression_check.py    regenerates the example timeline and compares it with the stored copy
  conversions\           created by convert_pds.py; one folder of work files per project

the resolve_slideshows package (the other repository; only what a conversion uses is listed)
  probe_media            step 2: ExifTool -> dims.json
  gen_fcpxml             step 3: model + dims -> .fcpxml + .plan.json
  build-resolve          step 4, a command: FCPXML -> Resolve project (+ .drp)
  check-resolve          a command: connection test
  resolve_api            finds Resolve's scripting module on Windows, macOS or Linux and connects
  docs\development-notes.md   what Resolve's FCPXML import and scripting API do
```

## Regression check after changing a script

```
python regression_check.py
```

It regenerates the Texas timeline from the files in `examples\05 - Deep In The Heart Of Texas\` with the `gen_fcpxml` of the resolve-slideshows package and compares the result with the stored copy. They must be identical unless the change was meant to alter the output. Run it after changing a script in either repository. To check the parser as well, run `convert_pds.py` on the Texas `.pds` with `--work` pointing at a temporary folder and compare the `.fcpxml` it writes with the stored one.

## House rules

- Never modify, move, copy or delete anything in a slideshow's source folder. The only file written there is the `.drp`, and only when asked.
- Never overwrite an existing `.drp` or Resolve project. The scripts refuse; don't work around that.
- Build with Resolve's own features, even where a workaround would match PowerDirector more exactly. The aim is a project a person could have made by hand.
