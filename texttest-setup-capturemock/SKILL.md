---
name: texttest-setup-capturemock
description: Add CaptureMock to a project's TextTest tests, so the program's calls to the outside world (other command-line tools, Python modules such as requests or smtplib, web APIs) are recorded once and replayed afterwards, making tests fast, offline and repeatable. Use when deciding whether and what to mock, setting up capturemockrc files, recording, approving and replaying, editing recordings to create new test scenarios, or when a replay misbehaves. Details for each kind of dependency are in texttest-mock-commands (external programs, externalmocks, file_edits, hand-written fake programs) and texttest-mock-python (Python modules, functions and classes, pythonmocks); for testing a web service by recording and replaying requests to it, see texttest-mock-http (httpmocks). Install first with the texttest-install skill; write the tests themselves with the texttest-commandline skill.
---

# Record and replay a program's dependencies with CaptureMock in TextTest

CaptureMock sits between the program under test and the outside world. When **recording**, it lets
the real call happen and saves the call and what came back in the test. When **replaying**, it
answers from the recording, so the real dependency isn't used, and doesn't even need to be there.
TextTest then compares the recorded calls like any other result, so a test also fails if the program
calls the dependency differently.

This skill covers what is the same whatever you intercept. Pick the skill for the dependency:

| The program depends on | Intercept with | Recording | Skill |
|---|---|---|---|
| Another program it runs (`date`, `git`, `curl`, `ffmpeg`, a cloud CLI) | `[command line]` | `externalmocks.<app>` (and `file_edits/`) | **texttest-mock-commands** |
| A Python module, function or class (`requests`, `smtplib`, your own API client) | `[python]` | `pythonmocks.<app>` | **texttest-mock-python** |
| Nothing: the program *is* an HTTP service with an API that other programs call, and the test is the requests made to it | `server_protocol = http` | `httpmocks.<app>` | **texttest-mock-http** |
| Other HTTP services, in a system of services that call each other | a CaptureMock proxy per connection, `server_protocol = http` | `<client>-<server>-mocks.<app>` | **texttest-microservices** |
| A program whose behaviour you need to *simulate*, not replay (e.g. `ssh` to a machine that doesn't exist) | A hand-written fake on PATH, no CaptureMock | none | **texttest-mock-commands** |

A web application that renders HTML pages for a browser isn't in this table: it has no API to
record, and needs no CaptureMock. Test its pages with **texttest-webgui**.

Before starting, CaptureMock must be installed where TextTest can import it (see the
**texttest-install** skill). If it isn't, tests fail with *"Test requires CaptureMock to be installed,
but the capturemock module could not be found"*.

## Worked examples

The TextTest mocking tutorial,
[texttest/tutorial_mocking_dependencies](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests)
(the `with_tests` branch has the finished tests; `main` has the exercises), has three complete suites:
- [`current_time_system`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/current_time_system):
  the smallest possible example, intercepting `date`.
- [`petstore`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/petstore):
  intercepting `requests` for a web service, editing the recording to make the failure tests, and the
  same tests run against a shell version that uses `curl`.
- [`ci_script`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/ci_script):
  `git` (with file edits), `smtplib` added later in mixed mode, and a hand-written fake `ssh`. Its
  `SOLUTION_NOTES.md` explains what was changed by hand before committing.

## Decide whether CaptureMock is worth it

Measure first: time the test with the real dependency, and look at how big the recording would be.
CaptureMock pays off when the real call is **slow, needs credentials or a network, changes something
outside the sandbox** (uploads, copies to a shared drive, sends emails), **or answers differently on
different machines or days** (the clock, a git repository others commit to, a public web service).
It doesn't pay off for a quick local tool on small test inputs.

Example: for a video-editing tool running ffmpeg on a 5-second test clip, replaying was *slower*
than running real ffmpeg (about 8 s against 5 s), and the recording would have put megabytes of
binary `file_edits` in git. The suite went back to real ffmpeg (details in texttest-video-editing).

What you give up by not intercepting: the tests need the tool installed, and its output can differ
between versions and platforms. In the CI tutorial `gcc` runs for real, so the failing build's error
messages differ between clang (macOS) and GNU gcc (Linux), and that test has to be approved per
platform. Rounding or filtering the output is often cheaper than storing recordings.

## Decide what to intercept

Intercept the program's boundary with things that are slow, need special set-up, or give different
answers on different machines or at different times. Keep the program's own logic running for real:
that's what the test is for. A program can have several boundaries handled differently: the CI
script records `git`, records `smtplib`, fakes `ssh` and runs `gcc` for real.

The whole program doesn't have to be "mockable". The CI tutorial gets repeatable tests for a script
**without changing it at all**. When a change is needed (a command called by absolute path, binary
data piped through stdout, a function too tangled to intercept), the dependency's skill says what to
change; ask the user first.

## Set up

1. **Turn it on** in the application's `config.<app>`:
   ```
   import_config_file:capturemock_config
   ```

2. **Say what to intercept** in a file `capturemockrc.<app>`. It's an INI-style file, with a section
   for each kind of interception:
   ```
   [command line]
   intercepts = git

   [python]
   intercepts = smtplib
   ```
   Put it in the suite's **top folder**, next to `config.<app>`. A `capturemockrc.<app>` in a test
   or sub-suite folder isn't ignored: TextTest passes the rc files from every level and CaptureMock
   merges them, so a test can add an intercept of its own. (The GUI's record dialog looks only at
   the top-level file, e.g. for `server_protocol`.) Tests that never make the call are unaffected by a command-line intercept, so one rc file for the
   whole suite is normal. (A whole-module Python intercept is slightly different; see
   texttest-mock-python.)

3. **For Python interception,** the *program's* Python must be able to import CaptureMock too (see
   texttest-mock-python).

4. **Filter what changes from run to run in the recordings**, such as sandbox paths, with
   `[run_dependent_text]` keyed on `externalmocks` or `pythonmocks` (or `*` for every file). The
   filters for each kind are in its skill.

## Record, approve, replay

1. **Record** with the real dependency available:
   ```
   texttestc -d <suite folder> -a <app> -con -rectraffic 1 -t <test>
   ```
   `-rectraffic` takes `0` replay (the default), `1` record everything again, `2` mixed (replay what's
   recorded, record anything new; see below) or `3` disable CaptureMock and use the real dependency
   (handy for timing the test against it). In the GUI it's the CaptureMock option on the "Running" tab.
   A new test reports `FAILED ... new results in externalmocks,stderr,stdout` (or `pythonmocks`).
   With `-con`, texttestc then waits at a "View details(v), Approve Version rectraffic(1), Approve(a)
   ..." prompt; `a` is the plain approve. "Approve Version rectraffic" would save the files under a
   version called `rectraffic`, which no normal run reads. From a script or an agent, give it
   stdin that ends (texttest-running-tests): it then carries on without approving and deletes the
   sandbox, so add `-keeptmp` to keep the recording for reading.

2. **Read the recording before approving**: it's now part of what the test checks. Check the program
   makes the calls you expect, with the arguments you expect, and that the answers look like the real
   thing. Also check what you're about to commit: recordings hold whatever came back, e.g. private
   links, user names, email contents. The formats are in each dependency's skill.

3. **Replay** by running normally, without `-rectraffic`. The recorded answers are used.

4. **Prove the replay is real** (do this once per new setup). Either remove the dependency (take the
   command off PATH, turn the network off, stop the mail server, set an invalid API token), or edit an
   answer in the recording and check the program's output changes to match. Don't approve that edit:
   put it back.

### "missing results for externalmocks / pythonmocks" on replay

This means the run made **no** intercepted calls, so CaptureMock wasn't there, and the real dependency
was used. **Don't approve it: approving deletes the recording.** Usual causes:
- Python interception: the program ran in a Python that can't import CaptureMock (e.g. the
  `interpreter:` line was removed from the config). See texttest-mock-python.
- The rc file isn't in the test's folder or any folder above it, its name has a suffix for another
  application or for a version that isn't being run (a plain `capturemockrc` with no suffix is
  found), or `import_config_file:capturemock_config` is missing.
- The program stopped calling the dependency. Then the deletion may be right, but check why first.

## Mixed mode: add an intercept to tests already recorded

When you start intercepting something new, re-recording everything (`-rectraffic 1`) would also redo
the calls you've already recorded, which may need set-up you no longer have. In the CI tutorial the
`git` calls were recorded against specially prepared repositories; later, `smtplib` was added to the
rc file. Running with `-rectraffic 2` (mixed mode), with only the mail server running, replayed `git`
from the existing recordings and recorded just the new `smtplib` calls. After approving, the tests
needed neither the repositories nor the mail server.

## Make new scenarios by editing a recording

The real dependency usually only gives you the happy path. A recording is plain text, so you can make
the other outcomes by hand: copy a recorded test under a new name (add it to `testsuite.<app>`), edit
the answer in the copy's recording, run it, and approve the new output if it's right. From the
petstore tutorial, where the program downloads a Swagger document:
- **Wrong version:** change `"swagger":"2.0"` to `"swagger":"3.0"` in the recorded response. The
  program now prints `Swagger version is incorrect` and exits with 255.
- **Not JSON:** change the recorded `Content-Type` from `'application/json'` to `'text/html'`. The
  program then never reads the body, so also **delete the calls it no longer makes** (here
  `response1.text` and its long answer). The recording has to match what the program will do.

Name the test after the scenario (`wrong_version`, `not_json`), and keep the edit small, so a reader
can see what differs from the recorded original. Re-recording such a test with `-rectraffic 1` throws
the edit away.

## Keep machine-specific values out of recordings

Recordings capture whatever the program sent, including values it took from the environment. In the
CI tutorial the email addresses were built from `$USER`, so the recorded `pythonmocks` only matched for
the person who recorded them. Fix the value for the tests in `environment.<app>`:
```
USER:ci_user
```
and record again. Look for user names, host names, home folders and dates in every recording before
approving it.

## One suite, two implementations: versions

The same tests can run against a second program, as a TextTest *version*. In the petstore tutorial
`petstore.py` (using `requests`) and `petstore.sh` (using `curl` and `jq`) share their tests:

```
# config.petstore.sh
executable:${TEXTTEST_ROOT}/petstore.sh

# config.petstore: run both every time
extra_version:sh

# capturemockrc.petstore: one section for each
[command line]
intercepts = curl

[python]
intercepts = requests
```

Run and record the version with `-v sh -rectraffic 1`. Its results are saved as
`<stem>.petstore.sh` (e.g. `externalmocks.petstore.sh`, `stdout.petstore.sh`), next to the default
version's. Points to watch:
- **Approve with "Approve Version sh"**, not "Approve Version sh.rectraffic" (which saves the files
  under a version nobody runs). The console numbers its options, so read which number is which.
- The shell version makes no Python calls, so TextTest reports "missing results for pythonmocks".
  That's expected: approving version `sh` writes a `pythonmocks.petstore.sh` placeholder saying
  "Auto-generated by TextTest to simulate missing file for this version...", which records that the
  file is absent for this version.
- Each version needs its own edited recordings for the made-up scenarios (above).

## Re-recording

Record again (`-rectraffic 1`) when the program starts calling a dependency differently, or when the
real dependency's behaviour should be checked again (e.g. a new version of a tool, a changed API).
Then compare the new recording with the old before approving: that shows exactly what changed in how
the program uses it. Tests whose recordings were edited by hand (above) or cleaned up before committing
(e.g. `.git` files in `file_edits`, see texttest-mock-commands) need the same edits again.

## Other rc file settings

- `[general]`: `use_exact_matching = true` (replay only a call that matches the recording exactly;
  by default a close match is replayed, e.g. one whose sandbox path differs), `record_timestamps`.
- Per-command sections for command-line interception: see texttest-mock-commands.

## Known gaps

Not yet covered by these skills. If you run into one of these, find out what happens before relying
on it:
- Intercepting only in some suites (a `capturemockrc.<app>` in a sub-suite folder rather than the top
  folder).
- What a plain replay run does when the program makes a call that isn't in the recording.
- CaptureMock's client-server modes for a program that is a *client* of another service (HTTP and
  other protocols), when it isn't written in Python. For a Python program, intercept the library or
  your own API client instead (texttest-mock-python). Testing an HTTP *service* by replaying requests
  to it is covered in texttest-mock-http, and a system of services calling each other in
  texttest-microservices.
