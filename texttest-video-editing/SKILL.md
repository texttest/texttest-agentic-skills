---
name: texttest-video-editing
description: Approval-test video and audio editing programs (typically built on ffmpeg/ffprobe) with TextTest - small checked-in test clips, real ffmpeg versus CaptureMock, keeping ffmpeg's stderr meaningful, and a printer (collate script) that prints a rendered video as text (streams, a timeline of picture change and loudness, character thumbnails) so a diff shows cuts, fades, silences and colour changes. Use when testing a tool that renders, cuts, keys, overlays or re-encodes video or audio, when writing or tuning a video printer, or when approved video printouts differ between platforms or ffmpeg versions. Builds on texttest-design (printers in general, coarse on purpose) and texttest-commandline (collate_file / collate_script mechanics).
---

# Testing video editing programs with TextTest

A video editing tool (replace a green screen, add an outro, cut, normalise loudness, re-encode)
produces a binary file nobody can diff. The approach that worked: run the real tool on tiny
checked-in clips, and **collate the rendered video through a printer** that prints it as text a
person can read and a diff can show. A person approves the first printout after watching the video;
from then on the printout notices any visible or audible change.

This skill is the video-specific part. The general rules for printers, filters and platforms are in
**texttest-design**; the `[collate_file]` / `[collate_script]` mechanics are in
**texttest-commandline**; recording external programs is **texttest-setup-capturemock**.

## Test data: small clips, written down

- **Cut the real material down**, keeping the formats the tool really gets (codec, frame rate, pixel
  format, audio codec and channels), but small: a few seconds at e.g. 640x360. A 5-second clip
  renders in a couple of seconds, so tests stay fast and the checked-in files stay a few hundred KB.
  Ask the user before checking in binary files.
- **Keep what the tool reacts to.** If it trims trailing silence, the clip needs speech then room
  tone; if it keys a green screen, the clip needs the edges and lights that make keying hard. Match
  relative sizes too (an overlay half the size of the main video, like 1080p over 4K).
- **Write a README next to the data:** for each file, what it was cut from, what's in it (length,
  size, frame rate, codecs, where speech starts and stops, loudness), and the **exact ffmpeg commands
  and ffmpeg version** that made it. For example:
  ```
  ffmpeg -ss 68.5 -i raw.mov -map 0:v -map 0:a -vf scale=640:360:flags=lanczos -c:v libx264 -preset slow -crf 26 -pix_fmt yuv420p -c:a libmp3lame -b:a 128k -ar 48000 -ac 2 clip.mov
  ```
- **A step that works on another step's output gets that output as checked-in data**, rendered by the
  earlier command with its default settings (write that command down too). Re-render it when the
  earlier command's output should change. Its printout should be identical to the earlier test's
  approved printout: a quick check that it's up to date.
- **Studio folders** (a shared drive of brand assets, a cloud-synced materials folder, a work folder)
  are redirected into the sandbox through environment variables in the root `environment.<app>`, with
  copies laid out the same way under `tests/data/` (see "Keep the program away from the real machine"
  in texttest-design).

## Real ffmpeg, usually not CaptureMock

Measure before reaching for CaptureMock. On a 5-second test clip, running real ffmpeg took about 5 s
per test through TextTest, and replaying from CaptureMock took about 8 s. The recording would also
have added 5.2 MB of binary `file_edits` to git (every rendered intermediate is copied), and the
program had to change to stop piping raw frames through stdout, which CaptureMock garbles (see
texttest-mock-commands). The suite went back to real ffmpeg.

What that costs: the tests need `ffmpeg` and `ffprobe` on PATH (have the build-and-test script check
for them with a clear message), and results can differ between ffmpeg versions and platforms. The
rest of this skill is about keeping that difference small. CaptureMock is still the right tool for
the *other* boundaries such a program has, e.g. a catalogue or publishing API (its `[python]`
interception, see texttest-mock-python).

## Keep ffmpeg's stderr meaningful

- **Run ffmpeg with `-loglevel warning`** in the program (ask the user: it changes the program). The
  banner and encoder statistics change with every version and say nothing; filtering all of stderr
  instead would also hide real warnings. Users see less noise too.
- **Warnings name objects by memory address**: `[aac @ 0000024431190880]` on Windows, `[aac @
  0x7fc48ef06800]` on macOS. Filter the address, keep the warning:
  ```
  stderr: @ (0x)?[0-9a-fA-F]+\]{REPLACE  @ <address>]}
  ```
- **Some warnings repeat once per CPU thread** (a scaler's `No accelerated colorspace conversion`),
  so their count depends on the machine. Drop those lines with a filter without `{REPLACE}`, in the
  suite of the command that causes them.
- **Some warnings only appear in some versions** (ffmpeg 9.1 prints `Discarding stream metadata`
  when re-encoding, 9.0.2 doesn't). Drop the line, and comment the filter with the versions.
- A warning that's always there and expected gets approved, and noted in the scenarios file.

## Collating the rendered video

Put the printer in the root `config.<app>`, keyed by a stem, and let each test name the file it
renders in its own `config.<app>`:

```
# tests/config.<app>
[collate_script]
video:uv run --quiet --project ${TEXTTEST_ROOT}/.. python ${TEXTTEST_ROOT}/print_video.py

# tests/add_outro/full_render/config.<app>
[collate_file]
video:videos/clip/clip_with_outro.mp4
```

The printout becomes `video.<app>`. TextTest adds the file's path as the script's last argument and
runs it in the sandbox; its errors go to `framework_tmp/video.collate_errs` in a kept sandbox. A
test that should render nothing gets no `video.<app>`, and a stray render then fails it.

## What the video printer prints

The printer knows nothing about the test: it prints any video, and runs by hand
(`uv run python tests/print_video.py VIDEO`). One that worked prints, in this order:

1. **The streams**, from `ffprobe -v error -show_entries format=duration:stream -of json`: length
   (2 decimals), picture size, frame rate, codec, pixel format, colour space / primaries / transfer;
   sound codec, sample rate, channels. Wrong colour tags or a dropped audio stream show up here.
2. **A legend** for every character used below, so a reader needs nothing else.
3. **Timelines**, one character per 0.1 s, 5 s per line, under a seconds ruler:
   - *picture*: mean change per colour channel (0-255) since the previous sample, in bands
     (`_` under 1, `.` under 3, `o` under 8, `O` under 20, `@` more). Cuts are `@`, fades a run of
     `o`, a still picture `_`.
   - *sound*: RMS level in dB per 0.1 s, in bands (`_` under -60, `.` under -50, `o` under -40,
     `O` under -30, `@` louder). Silences, trimmed endings and music fading in are easy to see.
4. **A character thumbnail every second**: each cell the nearest of a few named colours.

```
seconds  0         1         2         3         4
picture  __.._____________________.._...__________oOOOOOO._
sound    O_..O@@@@oOO@OOOO@OOOo_____.@O@@@O@@@o___OOooooooO

0.0 s
|mmmmmmMMMMMMMMMMMMmmmmmm|
|mmmmmmmMMMMmtmMMMmmmmmmm|
|mmmmmmmmmmbbtbbmmmmmmmmm|
```

Getting the samples, both read through a pipe (fine in a printer, which CaptureMock never sees):

```
# pictures: 10 per second, scaled down with area averaging, as raw RGB
ffmpeg -v error -i VIDEO -an -vf fps=10,scale=48:14:flags=area -f rawvideo -pix_fmt rgb24 -
# sound: mono, 8 kHz, signed 16-bit little-endian; RMS over each 800 samples
ffmpeg -v error -i VIDEO -vn -ac 1 -ar 8000 -f s16le -
```

Make the thumbnail height follow the picture's shape, halved because characters are tall. Python's
standard library (`json`, `array`, `math`, `subprocess`) is enough; no numpy needed.

Rules that mattered:
- **Approve the first printout after watching the video**, not by reading the printout. The printout
  can't tell you the key looks wrong, only that it changed.
- **Missing data is an error, not zero.** A reference video shorter than the output gave an empty
  frame, which measured as "no change". Don't compare against reference videos at all: print the
  file on its own.
- **Name colours by what they are, not what they show:** "tan", "brown", "green screen", "black",
  not "skin" or "jacket". Skin comes in many colours, and the printer can't tell what an object is.
  Brand colours can be named after the brand's palette.
- **Never make it pass by reading the approved printout** (e.g. keeping the approved character when
  a value is "close enough"). That was rejected: it can no longer notice a change. (If the printout
  had numbers rather than characters, TextTest's own `floating_point_tolerance` would be the honest
  way to allow small differences; see texttest-commandline.)

## Coarse on purpose: tuning the thumbnails

Each thumbnail cell is a measurement turned into a character, so a colour sitting on the boundary
between two palette colours flips with the slightest difference. Another ffmpeg version, platform or
encoder setting moves colours by a level or two. The first printer (48 cells across, 17 colours
including greys and the backdrop gradient in quarter steps) printed renders from Windows (ffmpeg 9.1)
and macOS (9.0.2) with 10-14 thumbnail lines (up to 21 cells) different: cells within 1.5 colour
levels of a boundary.
What fixed it:

- **Average more per cell**: each character is the average of 2x2 samples (24 across instead of 48).
- **Few, far-apart colours.** Drop palette colours that sit close to colours the content really has:
  greys and a sand next to the backdrop gradient and a brown jacket were 20-44 levels apart, and
  caused most flips. Show a gradient in three steps rather than five. Far-away colours (red, orange,
  blue) cost nothing: keep them.
- **Coarsen only what flips.** The timelines never differed between platforms, so they kept full
  detail, measured on the full 48-across samples; only the thumbnails got coarser.
- **Fewer cells alone isn't enough:** the palette change mattered more than the size, and at some
  sizes a cell just happens to land on a boundary. Measure, don't guess.

After that, the Windows and macOS renders printed identically.

**How to measure**, for each candidate printer, in a table:
1. **Cross-platform:** a render checked in from the other platform (rendered there), printed here.
   Differences there come from the printer's own ffmpeg; the rest come from the program. Target: none.
2. **False alarms:** the same render printed twice (must be identical), and re-encoded with other
   settings that look the same. With the final printer `--crf 23` changed 1 thumbnail line and
   `--preset ultrafast` none.
3. **Sensitivity:** variants with small real changes, each of which should still change lines. With
   the final printer: the presenter shifted 2% (21 lines), the backdrop's edge a different colour
   (24), the key similarity changed from the default to 0.10 (3), a wider matte (2), a different
   blend (1). Add a timing variant too (a cut 0.1 s later), which the timeline should show.

Write the numbers in the tests' README, so the next person knows how much a failing line means and
what a false alarm looks like.

## When printouts change after an upgrade

Expect an ffmpeg or x264 upgrade, or a platform nobody has tried yet, to flip a cell now and then.
Check the diff is only single thumbnail cells (or version-specific warning lines), then re-approve.
A changed timeline, stream line or many cells is a real change in the render: watch the video.
Note the ffmpeg version the test data and approved results were made with.
