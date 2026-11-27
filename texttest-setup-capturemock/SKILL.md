---
name: texttest-setup-capturemock
description: DRAFT. Add CaptureMock to a project's TextTest tests, so calls the program makes to other command-line tools (ffmpeg, git, cloud CLIs, ...) are recorded once and replayed afterwards, making tests fast, offline and repeatable. Use when TextTest tests need to stub out or record an external program, when setting up capturemockrc files, or when reading or fixing externalmocks / file_edits results. Install first with the texttest-install skill; write the tests themselves with the texttest-python-commandline skill.
---

# Record and replay external programs with CaptureMock in TextTest

> **Draft.** The parts marked *verified* were tried on a real machine (Windows, TextTest installer,
> CaptureMock 2.11.0). The rest comes from the CaptureMock documentation and source, and is still to be
> tried. Update this skill as you find out more: move things into *verified*, and fix what was wrong.

CaptureMock sits between the program under test and the outside world. When **recording**, it runs
the real external command and saves the call and its results in the test. When **replaying**, it
answers from the recording, so the real command isn't run, and doesn't even need to be installed.
TextTest then compares the recorded calls like any other result, so a test also fails if the program
calls the external tool differently.

It can intercept command-line programs (this skill), Python functions (`[python]`, see below) and
client-server traffic such as HTTP (not yet tried).

Before starting, CaptureMock must be installed where TextTest can import it (see the
**texttest-install** skill). If it isn't, tests fail with *"Test requires CaptureMock to be installed,
but the capturemock module could not be found"*.

## Decide whether CaptureMock is worth it

Measure first: time the test with the real command, and look at how big the recording would be.
CaptureMock pays off when the real call is **slow, needs credentials or a network, changes something
outside the sandbox** (uploads, copies to a shared drive, sends messages), **or answers differently on
different machines or days**. It doesn't pay off for a quick local tool on small test inputs.

*Verified example* (a video-editing tool running ffmpeg on a 5-second test clip): running real ffmpeg took
about 5 s through TextTest, and replaying took about 8 s, so CaptureMock was *slower*. The recording
would have added 5.2 MB of binary `file_edits` to git, and the program had to change to be
interceptable (see "Binary output on stdout"). The suite went back to real ffmpeg. What you give up
that way: the tests need the tool installed, and its output can differ between versions and platforms.
Rounding or filtering the numbers in the program's output is cheaper than storing recordings.

## Decide what to intercept

Intercept the program's boundary with things that are slow, need special set-up, or give different
answers on different machines or at different times. Keep the program's own logic running for real:
that's what the test is for.

A command can only be intercepted if:
- **The program finds it through PATH.** CaptureMock puts a stand-in for it first on PATH. A command
  called by absolute path (`/usr/bin/ffmpeg`, `C:\tools\ffmpeg.exe`) can't be intercepted. If the code
  does that, change it to use the bare name, or to look it up on PATH.
- **On Windows, it isn't in `C:\Windows\System32`** (*verified*: intercepting `hostname` recorded
  nothing). The stand-in is an `.exe` on PATH, but Windows looks in System32 before PATH when it starts
  a program. Separately installed programs (git, ffmpeg, ...) are fine.

## Set up (verified)

1. **Turn it on** in the application's `config.<app>`:
   ```
   import_config_file:capturemock_config
   ```

2. **Say what to intercept** in a file `capturemockrc.<app>`. It's an INI-style file:
   ```
   [command line]
   intercepts = ffmpeg,ffprobe
   ```
   Put it in the suite's **top folder**, next to `config.<app>`: in a test's own folder it was ignored.
   (Not yet tried: in a sub-suite's folder, to intercept only for that suite.)

3. **Filter the sandbox path out of the recorded calls.** Command lines often contain absolute paths
   inside the sandbox, which is a new folder every run. Add to `[run_dependent_text]` in the config:
   ```
   externalmocks:{INTERNAL writedir}{REPLACE <sandbox>}
   externalmocks:\\{REPLACE /}
   ```
   Without this, replay still works, but the test fails on the differing path. The second line makes
   results recorded on Windows match on macOS and Linux. Check that the file really contains `\\`:
   shell heredocs can turn it into `\` (*verified*: it happened).

   If the program uses Python's `tempfile`, point `TMP`, `TEMP` and `TMPDIR` at `$TEXTTEST_SANDBOX` in
   `environment.<app>`, and filter the random folder names too (*verified*):
   ```
   externalmocks:tmp[a-z0-9_]{8}{REPLACE <tmp>}
   ```
   Add filters for anything else in the recorded output that changes between runs or machines, such
   as version numbers or timings.

## Record, approve, replay (verified)

1. **Record** with real commands available on PATH:
   ```
   texttestc -d <suite folder> -a <app> -con -rectraffic 1 -t <test>
   ```
   `-rectraffic` takes `0` replay (the default), `1` record everything again, `2` mixed (replay what's
   recorded, record anything new) or `3` disable CaptureMock and run the real commands (*1, 3 and the
   default were tried*; `3` is handy for timing the test against the real tool).
   A new test reports `FAILED ... new results in externalmocks,stderr,stdout`.
   With `-con`, texttestc then waits at a "View details(v), Approve Version rectraffic(1), Approve(a)
   ..." prompt; `a` is the plain approve. From a script or an agent, give it `< /dev/null` (it carries
   on, and deletes the sandbox; with stdin left open it waits forever), and add `-keeptmp` to keep the
   sandbox for reading (*verified*).

2. **Read the recording before approving**, in `externalmocks.<app>`. Each call is a `<-CMD:` line,
   followed by what came back:
   ```
   <-CMD:git config --file C:\...\sandbox\settings.cfg user.name "Test Person"
   ->FIL:settings.cfg
   ```
   `->OUT:` is its standard output and `->FIL:` a file it wrote (see below). From the source but not
   yet seen: `->ERR:` is standard error and `->EXC:` a non-zero exit code. Check that it calls what you
   expect, with the arguments you expect. This is now part of what the test checks.

3. **Replay** by running normally, without `-rectraffic`. The recorded answers are used.

4. **Prove the replay is real** (do this once per new setup). Either run with the real command removed
   from PATH (*verified*: works, and the program's own `shutil.which("ffmpeg")` check still passes,
   because it finds CaptureMock's stand-in), or edit an answer in the recording (e.g. change an
   `->OUT:` line) and check the program's output changes to match. Don't approve that change: put the
   line back.

Replay doesn't need the command line to match exactly (*verified*: a call whose sandbox path differed
from the recording still replayed). Setting `use_exact_matching = true` in a `[general]` section of the
rc file makes it strict (*not tried*).

## Binary output on stdout doesn't work (verified)

A command whose standard output is binary (e.g. `ffmpeg ... -f rawvideo -`, read through a pipe) is
garbled by the stand-in **even while recording**: the program gets wrong data, and `->OUT:` is full of
mangled bytes. Look for this: the program's output looks plausible but wrong (in the example, every
measurement came out as 0.0).

The fix is to change the program so the command writes to a file instead (an absolute path, e.g. in a
`tempfile.TemporaryDirectory()`), and reads the file. CaptureMock then records it as a file edit
(*verified*, it works). But that changes the real tool for the tests' sake: it no longer streams, and
needs temporary disk space. Weigh that against not intercepting the command at all (see "Decide
whether CaptureMock is worth it").

## Files the command writes (verified, with small and 1.7 MB binary files)

When a command writes files, CaptureMock saves copies in the test's `file_edits/` folder when
recording, and recreates them when replaying, so the rest of the program finds them as usual. It's
recorded as a `->FIL:<name>` line.

It only watches paths it can see in the command line: **absolute paths** given as arguments
(including `--option=/path`), and **relative paths that already exist** before the command runs. A
new output file given as a relative path isn't captured, so pass absolute paths to the command (e.g.
`os.path.abspath(...)` in the program), or give the command an existing output folder.

Identical calls aren't merged: three identical calls that each write `frames.rgb` are saved as
`frames.rgb`, `frames.rgb.edit_2` and `frames.rgb.edit_3`, each a full copy (*verified*).

Points to watch:
- **Big outputs** (e.g. rendered videos) would be copied into the test folder and checked in.
  Make the test inputs small, so the outputs are small too, or leave those paths out with
  `ignore_edits` in the `[command line]` section (*not tried*).
- `file_edits/` holds the recorded files, not compared results: changing one changes what the program
  reads on replay, as when proving the replay above.

## Re-recording

Record again (`-rectraffic 1`) when the program starts calling a command differently, or when the real
tool's behaviour should be checked again (e.g. a new version). Then compare the new `externalmocks`
with the old before approving. That shows exactly what changed in how the program uses the tool.

Not yet known: what a plain replay run does when the program makes a call that isn't in the recording.
Find out, and write it here.

## Python functions, e.g. a web API (verified)

For a program written in Python, CaptureMock can record calls to one of its functions and replay
what they returned. Use it for HTTPS APIs called from Python (urllib, requests), which the command
line interception can't see. *Verified* on a tool that fetches a record from Airtable:

```
[python]
intercepts = mypackage.api_client.fetch_record
```

- **CaptureMock must be importable by the program's own Python**, e.g. a dev dependency of the
  project (`uv add --dev capturemock`). TextTest puts a `sitecustomize.py` on `PYTHONPATH` that
  calls `capturemock.process_startup()` when Python starts; you don't need to write one. That
  worked through `uv run` too.
- **It replaces the module with a stand-in when it's imported**, so it intercepts calls from
  *other* modules (`from mypackage.api_client import fetch_record`), not calls within the same
  module. Pick a function that the code you're testing calls from outside its module.
- **Pick a function whose arguments contain no secrets.** The call is recorded with its arguments'
  `repr`, e.g. `<-PYT:mypackage.api_client.fetch_record(VideoId(prefix='AD', ...), whole_table=True)`,
  and the return value as `->RET:` (a Python literal). If the function loads the API token itself,
  the token never reaches the recording, and on replay the function isn't run, so no token is
  needed. Prove it: replay with an invalid token set, which a real call would reject.
- The recording is `pythonmocks.<app>`, recorded and approved with `-rectraffic 1` like command lines.
  Read it before approving: it holds whatever the API returned, e.g. private links.
- Tests that don't call the function are unaffected, so the rc file can stay in the suite's top folder.
- **A recording made on Windows replays on macOS** (*verified*: tests recorded on Windows passed on
  macOS with no change).

**Intercepting a class** (*verified*, on Windows and macOS): `intercepts =
mypackage.catalogue.airtable_catalogue.AirtableCatalogue` records each call to the object's methods,
e.g. `find(...)`, and what came back. Give the program a small interface (e.g. a `VideoCatalogue`
protocol) with that class as the one real implementation, so the boundary CaptureMock replaces is
clear. Points that mattered:
- **Values that cross the boundary need a `repr` that evaluates back to the object, with full module
  names** (e.g. `mypackage.catalogue.VideoRecord(...)`): on replay CaptureMock evaluates the recorded
  text.
- **Constructing the class takes no secrets**, and it loads the token inside each call. The token
  then never reaches the recording, and isn't needed on replay.
- **Don't make the class subclass a `typing.Protocol`:** CaptureMock then tries to build its replay
  class with the protocol as a base, and fails. Structural typing doesn't need the subclass.

## Other rc file settings (from the source, not tried)

- `[<command name>]` sections, e.g. `[ffmpeg]`, for settings on one command: `environment` (environment
  variables to record with the call), `asynchronous` (it keeps running in the background), `encoding`.
- `[general]`: `use_exact_matching` (see above), `record_timestamps`.

## Still to find out

- Intercepting only in some suites (a `capturemockrc` in a sub-suite folder).
- Replay of a call that isn't recorded; mixed mode in practice.
- `->ERR:` and `->EXC:` in practice: a failing command, and the program's error handling.
- Large binary file edits, and `ignore_edits`.
- Command-line interception on macOS and Linux (Python interception replays on macOS, see above).
