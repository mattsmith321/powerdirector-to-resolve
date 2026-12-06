# Conversion notes

Everything learned while converting the first PowerDirector slideshow to DaVinci Resolve, written so the next conversion doesn't start from zero. None of this is documented by CyberLink or Blackmagic; it was established by experiment on 2026-11-24 with PowerDirector 23 project files and DaVinci Resolve Studio 21.2.0.6 on Windows 11.

How to run the tools is in the [README](../README.md). What Resolve's FCPXML import does, and what was learned about Resolve's scripting API, moved with the scripts that use it to the `resolve-slideshows` repository: `docs\development-notes.md` there. Read both before changing a script.

## Aim

- Reproduce the slideshow so it looks almost identical, using the features a Resolve editor would use by hand: Dynamic Zoom, Cross Dissolve, trimmed clips, bins. The result should be a project a person can learn Resolve from and keep editing by hand.
- Not a frame-exact replica. When a workaround would match PowerDirector better than a native feature, use the native feature.
- Ease of creation comes first. Leave Resolve at its defaults: no colour management, no grading, no per-clip polish.

## The pipeline

```
.pds --parse_pds--> model.json --probe_media--> dims.json --gen_fcpxml--> .fcpxml + .plan.json --build_resolve--> Resolve project --> .drp
```

Only `parse_pds.py` is in this repository. `probe_media`, `gen_fcpxml` and `build_resolve` are modules of the `resolve-slideshows` package, which uses them to build new slideshows as well. That package has to be installed in the Python that runs the converter (`requirements_check.py` says what to do when it is not), and `build_resolve.py ...` in these notes means its command `build-resolve`.

FCPXML 1.10 is the import route because Resolve's scripting API can't set Dynamic Zoom rectangles, trims or transitions between clips directly, but its FCPXML importer creates all of them natively.

## PowerDirector .pds format (version 23)

- The file is XML. The real project is a second XML document stored as text inside `Project/Aurora/Playable/TimelineChunk/Buffer`. Its root is `PROJECT`.
- `Project/Aurora/Playable/Duration` is the total length.
- **Time unit: 100 ns ticks** (10,000,000 per second) everywhere.
- `PROJECT/LIBRARY` holds slots of `VIDEOOBJECT`, `IMAGEOBJECT` and `AUDIOOBJECT` entries with `ID`, `NAME` and `SRC` (full path). The library can list files that aren't on the timeline.
- `PROJECT/TITLE/TIMELINE` has `FRAMERATE` and `TRACK` elements (`ID`, `TYPE` = `VIDEO` or `AUDIO`), each with `CLIP` elements: `IDREF` (library ID), `START`, `STOP` (timeline), `MEDIASTART`, `MEDIASTOP` (source), `FGAIN`.
- Track layout in the six slideshow projects examined: video track 0 holds all the photos and videos; audio track 1 holds the video clips' own sound; the music is alone on audio track 3 or 5. The converter doesn't rely on those numbers: it takes the video track with the most clips, and treats audio-file clips on audio tracks as music.
- **Clips overlap by the transition length.** A 1-second fade between two clips is stored as the second clip starting 1 second before the first ends. Each clip carries `TRANSITION` children: `TYPE="POST"` on the outgoing clip, plus one `TYPE="PRE"` on the very first clip (fade from black). The last clip's `POST` is the fade to black. `GUID` ends in `CES_PlugIn.dll\DSP_TR_Fade` for the video fade.
- Clip settings are `EXTRA_DATA/PARAM` name/value pairs: `VIDEO_MOTIONPARAM`, `VIDEO_USERDATA_MOTION_STYLE` (21 on photos with pan and zoom, 0 on plain videos), `VIDEO_ROTATE_ANGLE`, `VIDEO_USERDATA_SPEED`.
- Audio: `EFFECT` with GUID ending `DSP_AU_VolumeAdj` holds volume keyframes (`LINEAR` elements with `TIME` and `VALUE`); `AUDIO_FADE_ATTR` holds fade in/out durations. Audio-only transitions appear as `SIMBA_AudTr_LinearFade`.

### Pan & Zoom (`VIDEO_MOTIONPARAM`)

- A hex string. The layout decoded so far is **76 bytes** read as little-endian 32-bit values: dword 0 = keyframe count (2); dwords 2 to 5 as floats = start rectangle; dwords 11 to 14 = end rectangle.
- Each rectangle is **centre x, centre y, width, height**, normalised 0 to 1 against the photo *after* EXIF orientation is applied, y pointing down. It is the part of the photo that fills the screen.
- Rectangles can extend past the edge of the photo (black shows there).
- PowerDirector moves the rectangle **linearly** from start to end over the clip's whole stored length, including the parts overlapped by transitions.
- One video clip in one of those projects has a 40-byte blob with count 2. That layout is not decoded; the parser flags it `unknown_layout` and the converter warns.

## Verification method

1. Build the timeline in a scratch project and import the PowerDirector-rendered MP4 into a `reference` bin.
2. Export the same frame numbers from both: three per photo (near the start, middle and end, outside the dissolves).
3. For each frame, find the position along PowerDirector's rectangle motion that best matches the picture, for the reference and for Resolve, and compare. `verify.py` reports the difference in frames.

Result for the Texas project, 75 test frames: mean 0.4 frames, worst 1.0 frame. Fades and dissolves matched in brightness, and video clips were in sync. `verify\fit_one.py` is a lower-level tool that measures where a photo actually sits in an exported frame; it settled the portrait-photo and unit questions. (`fit.py` supplies its fitting routine. `fit.py`'s own command line expects the older keyframe-style plan and won't run against a current plan.)

## Known differences from the PowerDirector original

- Video clips that PowerDirector used edge to edge start 1 source frame later and end 2 frames sooner, so their dissolves are 28 frames instead of 30.
- A video clip's sound starts and stops at the cut. PowerDirector let it run through the half-second of overlap on each side.
- The fade from and to black is a Cross Dissolve on the outer clip edge, not a fade handle. It looks the same.
- iPhone videos are HLG HDR. At Resolve's defaults they look flatter and brighter than in the PowerDirector render. Several colour-management settings were tried; none matched PowerDirector, and the decision was to leave Resolve at its defaults.

## Dead ends

Each of these was tried while converting the first project and abandoned. The experimental scripts are not in this repository; what they showed is.

| Tried | Result |
| --- | --- |
| Overlapping clips as stored by PowerDirector | Picture and sound slipped 30 frames; odd transitions |
| Transform keyframes (Zoom, Pan, Tilt) on photos | Keyframe times corrupted on import; static pictures |
| Giving photo assets a real duration | Imported as image sequences |
| Keyframes on compound "donor" clips, copied to plain photos with `CopyAttributes` | Worked, but a machine-made trick nobody would build by hand; replaced by Dynamic Zoom |
| Dynamic Zoom rectangles sampled at the cut points | Motion ran at 79% speed |
| `SetFades` for the fade in and out | Not saved with the project |
| Resolve Color Management variants for the HDR videos | Videos brighter, photos darker; none matched |

The scripts that produced the first converted project were written for it alone. `gen_fcpxml.py` and `build_resolve.py` are the same logic made general, and they reproduce that project's FCPXML exactly, which is what `regression_check.py` checks.

### A montage, not a slideshow (2026-11-26)

The first project tried that is not a plain slideshow: 16 trimmed videos and 12 photos, nine titles, a song that ducks under speech. What it taught:

- **Titles are `CLIP` elements with `TYPE="TEMPLATE"`**, on any video track (here eight on track 2 and the end card on the main track). Their `IDREF` is `0`, which is also a real library ID, so the parser used to mistake every title for the first video in the library. `parse_pds.py` now marks them `media_kind` `title`. The design is in `SCRIPTBUFFER`: base64 of UTF-16 XML, one `MetaString` per block of text, whose `MetaCharacter` elements carry the characters (`Value` = code point, `LineIndex`) and whose `MetaFont` has `Facename`. `TITLE_USERDATA_ALIAS` only holds the first block. `gen_fcpxml.py` keeps titles off the picture track, lists them in the plan (`titles`: start, end, track, strings) and warns; nothing creates them in Resolve yet.
- **A picture track that starts late** (a title card first) is written as a `<gap>` at the head of the spine with the music hanging from the gap. Resolve imports that correctly: first clip at frame 120, music at 0 (scratch build, `PROBLEMS: none`).
- **Shortening a clip at a straight cut left the next clip with a negative overlap** (plan asked for source frame -1). At a cut the clip now gives up 1 frame, not 2, and the next clip starts that frame sooner, so no black frame is left. The Texas regression output is unchanged.
- **Transitions that straddle a cut without the clips overlapping** (`TRANSITION` from half a second before the cut to half a second after, clips butted end to start) are NOT converted: the converter only makes a dissolve from an overlap, so these 27 come out as straight cuts. Converting them needs spare footage on both sides of each cut, and several clips here are used from their first frame. One is `DSP_TR_Fade`; the rest are a patterned transition (`Dsp_Tr_D2D_T6`) with no Resolve twin.
- Volume keyframes on the song (7) and on each video's own sound (2 each) are parsed and not converted, as before.
- `--relocate` on `convert_pds.py` reads files from another folder (the song was still pointed at the Music library).
- The real project was then built as it stood, with the titles, transitions and levels left to be added by hand. `Timeline.AddMarker(frame, "Blue", name, note, duration)` put one marker per title, carrying its text and font, over the span the title covers; frames count from the timeline start. Mid-clip frames of all 12 photos matched the PowerDirector render by eye.
- The API can insert titles (`Timeline.InsertFusionTitleIntoTimeline`), trim items (`SetLeftOffset` / `SetRightOffset`) and set a clip's `AudioVolume`; none of that has been tried here.
- **Found later, not fixed: one-frame gaps and no handles in that build.** Read back from the finished project, two of the 28 picture clips sit one frame off the plan (the first clip ends a frame early, the third starts a frame late), leaving two one-frame gaps on V1 that the build's `PROBLEMS: none` check did not report. A transition cannot be added across a gap. Separately, most clips start on their first source frame (PowerDirector used them edge to edge), so `GetLeftOffset()` is 0 and a centred Cross Dissolve has no room; a dissolve set to "Start on Edit" needs only the outgoing clip's `GetRightOffset()`, which most have. The build should compare each item's start and end with the plan and report gaps, and should report cuts where neither alignment has a second of handle.

## Open gaps

Found by running steps 1 to 3 on five more slideshow projects. Each needs a small experiment in a scratch Resolve project before it is trusted. The middle column is how many of those five showed it.

| Gap | Seen in | Thoughts |
| --- | --- | --- |
| Video sources at 24 or 25 fps | none yet | 30 and 60 fps sources are handled (see *Videos* in the `resolve-slideshows` development notes). The edge-to-edge slip logic has only been exercised at 30. |
| PowerDirector's own rotation of a video (`VIDEO_ROTATE_ANGLE` 90) | 2 | Resolve turns a phone clip upright by itself from the file's rotation tag (verified). Still to check: whether these projects' `VIDEO_ROTATE_ANGLE` is that same rotation or an extra one applied in PowerDirector. |
| Pan & Zoom on video clips (76-byte motion data on a video) | 2 | The same `<adjust-crop mode="pan">` on an `<asset-clip>` may import as Dynamic Zoom. Untested. |
| Undecoded 40-byte motion layout | 1 (one video clip) | Looks like a single rectangle (0.5, 0.443, 0.348, 0.348), perhaps a fixed crop. Compare with the render. |
| Music volume keyframes and fades | 1 | Could become a clip volume or fade set through the API or left for a hand edit. |
| Audio transitions on video clip sound (`SIMBA_AudTr_LinearFade`) | 2 | Probably safe to ignore or replace with short audio fades. |
| Missing music: a `<name>_remix(n).wav` file outside the slideshow's folder | 2 | These look like PowerDirector Smart Fit output, saved in PowerDirector's own projects folder on a drive that is no longer there. The original song file is still with the slideshow but is the un-fitted length. Resolve's AI Music Editor is the native equivalent. |
| A missing photo whose name ends in ` (1)` | 1 | A file of the same name without the ` (1)` is in the folder. Whether it is the same picture has to be checked by eye; the converter stops and lists what is missing. |
| Only 29.97 fps, 1920x1080 timelines | all | Constants in `gen_fcpxml.py`; the converter stops on any other project frame rate. |

## Environment facts

- The projects examined were laid out as `<year folder>\Slideshows\<NN - Song>\` with the `.pds` and media; music in `<year folder>\Music\<NN - Song>.mp3`; renders in a `Videos` folder as `<YYYY> - <NN> - <Song>.mp4`.
- Verification needs `numpy`, `pillow` and `pillow-heif` (HEIC photos). Versions used: numpy 2.5.5, pillow 13.0.0, pillow_heif 1.8.1 on Python 3.13.
