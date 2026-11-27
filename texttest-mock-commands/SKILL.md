---
name: texttest-mock-commands
description: Replace the external command-line programs a TextTest-tested program runs (date, git, curl, ffmpeg, ssh, cloud CLIs, ...) - either recorded and replayed with CaptureMock's [command line] interception, or simulated with a hand-written fake program put on PATH. Use when setting up command-line intercepts, reading or fixing externalmocks files and file_edits folders, filtering sandbox paths in recorded command lines, when a command's binary stdout comes out garbled, when a recorded command changes files or folders (including git checkouts), or when a dependency can't be recorded and needs a fake. The general CaptureMock workflow (record, approve, replay, mixed mode, editing recordings) is in texttest-setup-capturemock; for Python modules use texttest-mock-python.
---

# Replace external programs in TextTest tests

Two ways to stop a test depending on another program:
- **Record and replay it with CaptureMock** (most of this skill). The real program runs once, when
  recording; afterwards its recorded output is replayed. The recording also checks *how* the program
  called it.
- **Write a fake** (see "Writing your own fake program" below). Use it when there's nothing real to
  record (a remote machine that doesn't exist), or when the test needs the dependency to *behave* in
  a way you control.

The general workflow (setting up, recording, approving, replaying, mixed mode, making scenarios by
editing recordings) is in **texttest-setup-capturemock**. Worked examples, from
[texttest/tutorial_mocking_dependencies](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests):
[`current_time_system`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/current_time_system)
(`date`),
[`ci_script`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/ci_script)
(`git` with file edits, and a fake `ssh`) and the shell version in
[`petstore`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/petstore)
(`curl`).

## Which commands can be intercepted

CaptureMock puts a stand-in for the command first on PATH. So a command can only be intercepted if:
- **The program finds it through PATH.** A command called by absolute path (`/usr/bin/ffmpeg`,
  `C:\tools\ffmpeg.exe`) can't be intercepted. If the code does that, change it to use the bare name,
  or to look it up on PATH.
- **On Windows, it isn't in `C:\Windows\System32`** (e.g. intercepting `hostname` records nothing).
  The stand-in is an `.exe` on PATH, but Windows looks in System32 before PATH when it starts a
  program. Separately installed programs (git, ffmpeg, ...) are fine.

It works the same way however the program starts the command: Python's `subprocess`, a shell script
(`curl` inside `petstore.sh`), or anything else that searches PATH. Commands not listed keep running
for real, even in the same pipeline: in `curl ... | jq '.swagger'` only `curl` was intercepted, and
real `jq` processed the replayed output.

## Set up

In `capturemockrc.<app>`, in the suite's top folder:
```
[command line]
intercepts = git,curl
```

**Filter the sandbox path out of the recorded calls.** Command lines (and the folder the command
runs in) often contain absolute paths inside the sandbox, which is a new folder every run. Add to
`[run_dependent_text]` in the config:
```
externalmocks:{INTERNAL writedir}{REPLACE <sandbox>}
externalmocks:\\{REPLACE /}
```
or, when the same filter suits every file, a single `*:{INTERNAL writedir}{REPLACE <sandbox>}`.
Without this, replay still works, but the test fails on the differing path. The `\\` line makes
results recorded on Windows match on macOS and Linux. Check that the file really contains `\\`: shell
heredocs can turn it into `\`.

If the program uses Python's `tempfile`, point `TMP`, `TEMP` and `TMPDIR` at `$TEXTTEST_SANDBOX` in
`environment.<app>`, and filter the random folder names too:
```
externalmocks:tmp[a-z0-9_]{8}{REPLACE <tmp>}
```
Add filters for anything else in the recorded output that changes between runs or machines, such as
version numbers or timings.

## Reading `externalmocks.<app>`

Each call is a `<-CMD:` line, followed by what came back:
```
<-CMD:date -u "+%l:%M %p"
->OUT: 1:56 PM
<-CMD:date "+%l:%M %p"
->OUT: 2:56 PM
```
- `->OUT:` is its standard output, `->ERR:` its standard error, `->EXC:` a non-zero exit code, and
  `->FIL:` a file or folder it changed (see below). Each can run over several lines.
- Arguments are quoted as a shell would need them (`"+%l:%M %p"`), whatever the program passed.
- **If the command ran in another folder, that's recorded too**, as a `cd`:
  ```
  <-CMD:cd /home/student/.texttest/tmp/ci.27Nov114101.69918/ci/BuildFails/source; git pull --ff-only ../repo
  ->FIL:source
  ->OUT:Updating da2ef56..5d4409d
  Fast-forward
   main.c | 2 +-
   1 file changed, 1 insertion(+), 1 deletion(-)
  ->ERR:From ../repo
   * branch            HEAD       -> FETCH_HEAD
  ```
  TextTest saves the raw recording, so approved files still show the real sandbox path; the filter
  applies when comparing.

Replay doesn't need the command line to match exactly: a call whose sandbox path differs from the
recording still replays. Setting `use_exact_matching = true` in a `[general]` section of the rc file
makes it strict.

To make a failure scenario, edit `->OUT:`, `->ERR:` or `->EXC:` in a copy of a recorded test (see
texttest-setup-capturemock). For the petstore shell version, the `not_json` test's whole recording
became:
```
<-CMD:curl https://petstore.swagger.io/v2/swagger.json
->OUT:<html><body>Service unavailable</body></html>
```

## Noisy stderr from the command

What the command prints on stderr is recorded, and then reaches the program's own stderr on replay.
Progress meters and timings change on every recording: `curl` without `-s` recorded its
`% Total % Received ...` table in `->ERR:`. Prefer making the program call the command quietly
(`curl -s`, `ffmpeg -loglevel warning`), which needs a change to the program (ask first). Otherwise
filter those lines, or, if stderr says nothing the test needs, `discard_file:stderr` in the config.

## Files the command writes

When a command writes files, CaptureMock saves copies in the test's `file_edits/` folder when
recording, and recreates them when replaying, so the rest of the program finds them as usual. It's
recorded as a `->FIL:<name>` line.

It only watches paths it can see in the call: **absolute paths** given as arguments (including
`--option=/path`), **relative paths that already exist** before the command runs, and **the folder the
command runs in**. A new output file given as a relative path isn't captured, so pass absolute paths
to the command (e.g. `os.path.abspath(...)` in the program), or give the command an existing output
folder.

**A whole folder can be a file edit.** `git pull` run in `source` records `->FIL:source`, and saves
what changed under it, e.g. `file_edits/source/main.c` with the pulled change. On replay CaptureMock
writes the changed `main.c` into the sandbox's copy of `source` without running git, so the build that
follows really compiles the new code.

**git checkouts: `.git` files can't be committed.** The recording also contains everything git changed
under `source/.git`, and git refuses to commit any path containing a `.git` folder. Delete them from
`file_edits` before committing; TextTest doesn't need them if the config has `test_data_ignore:.git`.
When *only* `.git` files changed (a `git pull` that was already up to date), nothing is left for the
`->FIL:source` line to refer to, and replay no longer writes that line, so delete it from the approved
`externalmocks` too. Re-recording brings both back, so repeat the clean-up.

Identical calls aren't merged: three identical calls that each write `frames.rgb` are saved as
`frames.rgb`, `frames.rgb.edit_2` and `frames.rgb.edit_3`, each a full copy.

Points to watch:
- **Big outputs** (e.g. rendered videos) would be copied into the test folder and checked in. Make the
  test inputs small, so the outputs are small too, or leave those paths out with `ignore_edits` in the
  `[command line]` section (not yet tried in practice).
- `file_edits/` holds the recorded files, not compared results: changing one changes what the program
  reads on replay.

## Binary output on stdout doesn't work

A command whose standard output is binary (e.g. `ffmpeg ... -f rawvideo -`, read through a pipe) is
garbled by the stand-in **even while recording**: the program gets wrong data, and `->OUT:` is full of
mangled bytes. Look for this: the program's output looks plausible but wrong (in the example, every
measurement came out as 0.0).

The fix is to change the program so the command writes to a file instead (an absolute path, e.g. in a
`tempfile.TemporaryDirectory()`), and reads the file. CaptureMock then records it as a file edit. But
that changes the real tool for the tests' sake: it no longer streams, and needs temporary disk space.
Weigh that against not intercepting the command at all (see "Decide whether CaptureMock is worth it"
in texttest-setup-capturemock).

## Settings for one command

A section named after the command, e.g. `[ffmpeg]`, holds settings for it alone: `environment`
(environment variables to record with the call), `asynchronous` (it keeps running in the background),
`encoding`.

## Writing your own fake program

TextTest puts the test's sandbox **first on PATH**, so an executable of the right name in the sandbox
is found before the real one. Check a fake into the suite and bring it into every sandbox as test data.
From the CI tutorial, where the script builds remotely with `ssh my_other_machine gcc -o ... main.c`,
and `my_other_machine` doesn't exist:

```python
#!/usr/bin/env python

# Fake ssh: pretends to run the command on the given machine, but runs it locally
import sys, subprocess
machine = sys.argv[1]
print("Running remotely on", machine)
sys.stdout.flush()
exitcode = subprocess.call(sys.argv[2:])
sys.exit(exitcode)
```

```
# config.ci
# Fake ssh that runs the build locally: the sandbox is first on PATH
link_test_path:ssh
```

- **Make it executable** (`chmod +x ssh`, and commit that bit: `git update-index --chmod=+x ssh` if it
  was added without it). Any language works; a `#!` line picks the interpreter. On Windows the
  program would need an `.exe`, `.bat` or similar that it can find; not tried here.
- **Say what it pretended to do** (`Running remotely on my_other_machine`), and make sure that ends up
  in a compared result. Here it goes into the build log, which the config collates. A fake whose output
  nobody reads checks nothing.
- **Pass the exit code on**: the CI script decides from it whether the build failed and sends an email.
- **Flush before handing over** to the real command, or the order of lines in the output can change.
- A fake is part of the test, not a recording: it runs every time, and isn't changed by `-rectraffic`.
  Keep it small enough to be obviously right.

Choose a fake over CaptureMock when there's nothing to record, or when you want to control the
behaviour (e.g. a `--fail` mode chosen by an environment variable in one test's
`environment.<app>`). Choose CaptureMock when the real program exists and you want its real answers,
plus a check on how it was called.

## Known gaps

- `->EXC:` (a non-zero exit code) in practice: a failing command, and the program's error handling.
  Editing it into a copied recording should work; not yet tried.
- `ignore_edits`, and very large binary file edits.
- Fake programs on Windows.
