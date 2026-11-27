---
name: texttest-python-commandline
description: Set up and write automated approval tests with TextTest (texttest.org), which runs a program and compares its outputs against approved versions. Use when a Python project contains command-line scripts and has config.<app> / testsuite.<app> / options.<app> files, or the user wants system-level "approval" or "golden master" tests of command-line tools instead of unit tests. Not for pytest or unit tests. For how to design the tests and printers, and keep them passing on several platforms, see texttest-design.
---

# Testing with TextTest

TextTest runs the program under test as a separate process, in a fresh sandbox folder for each test. It
saves what came out (stdout, stderr, exit code, any files you ask for) and compares it with the
approved versions stored in the test's folder. A test is a folder of plain text files, not code, so you
write tests by writing the command line and the starting data, running it once, and approving the
output after reading it carefully.

This skill is the mechanics: files, config, commands. What a test should be, how to write printers, and
how to keep results passing on other platforms and tool versions are in **texttest-design**.

## Documentation

Docs: https://texttest.sourceforge.net/ (version 4.5). Page URLs that work look like
`https://texttest.sourceforge.net/index.php@page=documentation_4_5&n=<page>.html`. The `?page=` form
returns the home page. Useful pages:
- `about_testsuites`: layout, how TextTest finds files, how files override each other, running the program
- `configfile_default`: table of every config setting
- `texttest_sandbox`: test data (`copy_test_path`, `link_test_path`, ...)
- `run_dependent_text`: filtering output that changes between runs (search the docs for it)

The docs are often brief. When they don't say whether something works, try it and check it really
took effect (see "Check it really works").

## Layout

Pick a short application name (the "app extension"), e.g. `yt`. Every TextTest file ends in `.<app>`.

```
tests/                          # the root suite; TEXTTEST_ROOT points here
  config.yt                     # application config (required)
  testsuite.yt                  # names of child suites/tests, one per line, in run order
  data/                         # shared test data, found via extra_search_directory
  some_command/                 # a suite: usually one per command under test
    config.yt                   # optional: overrides for this suite (e.g. its executable)
    testsuite.yt
    environment.yt              # optional: env vars for every test in the suite
    some_case/                  # a test
      options.yt                # the command-line arguments
      environment.yt            # optional: env vars for this test
      stdout.yt  stderr.yt  exitcode.yt   # approved results, written by TextTest when you approve
```

Folder names become test names. Tests are only run if they're listed in their parent's `testsuite.<app>`.

## config.<app> essentials

```
full_name:My project tools
filename_convention_scheme:standard          # stdout.<app>/stderr.<app> names, not output/errors

interpreter:uv run --quiet --project ${TEXTTEST_ROOT}/..
executable:${TEXTTEST_ROOT}/../src/mypkg/cli.py

copy_test_path:Sample input folder           # copied into each sandbox, if TextTest finds it

[extra_search_directory]
default:${TEXTTEST_ROOT}/data
[end]

[run_dependent_text]
stdout:{INTERNAL writedir}{REPLACE <sandbox>}
stdout:\\{REPLACE /}
stdout:\d{4}-\d\d-\d\d \d\d:\d\d{REPLACE <timestamp>}
```

- **Dictionaries** are written as `[name]` ... `[end]` sections of `key:value` lines.
- **Environment variables** like `${TEXTTEST_ROOT}` are expanded in config values. Use them so the
  suite works from any checkout. `TEXTTEST_ROOT` is always the root suite folder, even in a sub-suite's
  `config.<app>`.
- **The executable** must be an existing file path. The interpreter runs it, with the test's options
  added after it. For Python projects, running a module that ends in `if __name__ == "__main__": main()`
  through `uv run --project` works the same on Windows, macOS and Linux. It doesn't depend on
  `.venv/Scripts` vs `.venv/bin`, and the virtual environment doesn't need activating.
- **Exit codes** are recorded in `exitcode.<app>` automatically, so a changed exit code fails the test.
  The file is only written when the code isn't 0 (*verified*); no `exitcode.<app>` means exit 0.

## Test data and the sandbox

- **`copy_test_path:<name>`** copies a file or folder of that name into the sandbox (`link_test_path`
  symlinks it on UNIX). The value can contain spaces.
- **Where TextTest looks for it:** the test's folder first, then each parent suite up to the root, then
  the `extra_search_directory` folders. So shared data goes in one place (e.g. `tests/data/`), and a
  test or suite overrides it by having its own copy with the same name.
- **A missing file is silently skipped.** Add `test_data_require:<name>` if its absence should be an
  error.
- **Pointing the program at the sandbox copy:** use an `environment.<app>` file. The sandbox is
  `$TEXTTEST_SANDBOX`:
  ```
  MY_INPUT_DIR:$TEXTTEST_SANDBOX/Sample input folder
  ```
- **Options files** at every level are combined. `{CLEAR}` drops the more general ones.
- **Environment files** are also combined, and the most specific value wins.

## Filtering output that changes between runs

`[run_dependent_text]` lines are `<file stem>:<regex>{REPLACE <text>}`. TextTest saves the **raw**
output and applies the filters to both sides only when it compares results. So approved files still show
real paths and times. That's expected, not a failure to filter.

Common filters:
- `{INTERNAL writedir}`: the sandbox path. Put this filter first.
- `\\{REPLACE /}`: Windows path separators. Results approved on Windows then also match on macOS and
  Linux.
- Dates and times, and file modified times. Copied test data may or may not keep the original
  timestamp.

Filters apply to one file stem each. When stderr also shows paths (e.g. error messages naming the
input file), repeat the filters with `stderr:` (*verified*).

- **A filter without `{REPLACE ...}` deletes each whole line it matches** (*verified*). Use it for lines
  whose number varies between machines, e.g. a warning printed once per CPU thread.
- **A suite's `[run_dependent_text]` adds to the root config's,** not replaces it (*verified*). So keep
  general filters in the root and put ones that concern a single command in its suite.

**Noisy tools on stderr:** some tools the program calls (e.g. ffmpeg) print a banner and statistics on
stderr that change with the tool's version. Prefer making the program quieter (for ffmpeg, `-loglevel
warning`) over filtering all of stderr. Real warnings then still show and fail the test, and users see
less noise too. This changes the program, so ask the user first. Warnings may still contain memory
addresses: `[aac @ 0000024431190880]` on Windows, `[aac @ 0x7fc48ef06800]` on macOS. Filter both with
`stderr: @ (0x)?[0-9a-fA-F]+\]{REPLACE  @ <address>]}` (*verified* on both).

**Pitfall:** the regex needs `\\` for a literal backslash. A single `\` before `{` silently turns into
an escaped brace. Shell heredocs can also lose backslashes, so read the config file back after writing
it.

## Running and approving

- **Where TextTest is:** on Windows it is usually installed as `texttest.exe` (GUI) and `texttestc.exe`
  (console), e.g. in `C:\TextTest`. Check with `which texttest texttestc` (Git Bash) or
  `Get-Command texttest`. On macOS and Linux, e.g. `~/.local/bin` (see texttest-install). If it isn't
  installed, `uvx --from texttest --with capturemock texttestc ...` runs the console version without
  installing anything (*verified* on macOS).
- **Always pass `-d <root suite folder>`.** Without it, TextTest searches the current folder and its
  immediate sub-folders for any `config.*` file (e.g. `.habit-hooks/config.toml`). It then tries to load
  each one as an application.
- **Commands:**
  - `texttest -d tests`: GUI. Easiest for people to review and approve.
  - `texttestc -d tests -a yt -con`: console mode, for agents. It asks about each failed test:
    `View details(v), Approve(a) or continue(any other key)?`. Pipe the answers in, e.g.
    `printf 'v\nq\n' | texttestc ...` to see the differences, and `printf 'a\n' | ...` to approve.
    **Always give it some stdin**: if stdin stays open (e.g. `texttestc ... | tail`), it waits at the
    prompt forever. `< /dev/null` answers "continue" to every prompt (*verified*).
    Answering `v` also opens the `diff_program` from the user's personal config (e.g. Meld) in a
    window, if one is set, as well as printing the text diff (*verified*). To keep windows off the
    user's screen, run with `-keeptmp < /dev/null` and diff the sandbox's files yourself.
  - **The exit code** is 0 when every test passed and 1 when any failed (*verified*), so scripts and CI
    can use it.
  - `-t <name pattern>`: run only some tests. `-ts <suite>` runs one suite, e.g. `-ts find_recording`
    (*verified*).
  - `-keeptmp`: keep the sandboxes, in `~/.texttest/tmp/<app>.<timestamp>/<app>/<suite>/<test>/`.
    Without it, the sandbox is deleted at the end, even for failed tests. Delete the ones you kept
    afterwards, by name. The folder may hold the user's own kept runs, so don't delete everything in it.
- **Approving by hand** (*verified*): run with `-keeptmp < /dev/null`, read the new `stdout.<app>`,
  `stderr.<app>` and `exitcode.<app>` in the sandbox, and copy the right ones into the test folder.
  This is the same as approving, and lets you read everything before deciding.
- **A new test's first run** reports "FAILED ... new results in exitcode,stderr,stdout". Read the new
  output and check it's right **before** approving. Approving decides what the test checks.


## Check it really works

A passing test proves less than it seems: a broken filter, or data that was never copied, can still
pass on the machine that recorded the results. After setting up a feature, show that it took effect:
- **Filters:** run with `-keeptmp`, then read `framework_tmp/stdout.<app>cmp` in the test's sandbox.
  That is the filtered text TextTest actually compared.
- **Test data / environment:** make sure the output depends on it, e.g. an error appears if the data
  is missing.
- **Config overrides** (such as a suite's executable): temporarily change the default to something
  else and confirm the tests still pass.
- **Printers:** temporarily give the test an option that makes a small visible change, and check the
  test fails with differences in the printout. Then put the option back.

## One executable per suite

When a project has several command-line scripts, give each suite its own `config.<app>` holding just its executable:

```
# tests/find_recording/config.yt
executable:${TEXTTEST_ROOT}/../src/mypkg/recordings/cli.py
```

The test's `options.<app>` then holds only that command's arguments.
Quirks:
- **The root `config.<app>` must still define an `executable`.** TextTest refuses to load the
  application without one. Point it at one of the commands and comment that suites override it.
- **A test can override it too**, with a `config.<app>` in the test's own folder (*verified*). Use
  this sparingly: for a test that runs a different command, not to wrap the usual one.
- **Build suite paths from `${TEXTTEST_ROOT}`, never relative to the suite folder.** Otherwise TextTest
  may also load the suite's `config.<app>` as a separate application and print "Rejected Application ...
  does not exist".

## One script to build and test

Give the project a script that works on every platform, in a new or existing clone, e.g.
`build_and_test.py` at the repo root using only Python's standard library (*verified* on macOS, in a
fresh clone and with TextTest not installed):
1. check the tools the tests need are on PATH (`uv`, and e.g. `ffmpeg`), with a clear message if not;
2. `uv sync` (creates `.venv` in a new clone, installs dev dependencies such as CaptureMock);
3. run `texttestc -d <repo>/tests -a <app> -con` plus any arguments it was given, with
   `stdin=subprocess.DEVNULL`, using `shutil.which("texttestc")` or else the `uvx` command above;
4. exit with TextTest's exit code.

Build every path from the script's own location (`Path(__file__).resolve().parent`), so it runs from
any folder. People still run `texttestc` directly to view and approve differences.

## Checking files the program writes

TextTest compares only stdout, stderr and the exit code unless you collate other files. `[collate_file]`
copies a file from the sandbox to a result file `<stem>.<app>`, and `[collate_script]` turns it into
text first. That's how you check a binary output (a video, an image, a database): a **printer** script
prints it as text that a diff can show.

The collate script belongs in the root `config.<app>`, keyed by a stem. Each test then names only the
file it produces:

```
# tests/config.<app>
[collate_script]
video:uv run --quiet --project ${TEXTTEST_ROOT}/.. python ${TEXTTEST_ROOT}/print_video.py

# the test's config.<app>
[collate_file]
video:out/result.mp4
```

How it behaves (*verified*):
- **The collated file's path is added as the script's last argument,** after any arguments written in
  the config.
- The script runs **in the test's sandbox**, `${TEXTTEST_ROOT}` is expanded, and stdin is empty.
- It gets the test's environment (its `environment.<app>` variables) plus `TEXTTEST_ROOT`,
  `TEXTTEST_SANDBOX` and `TEXTTEST_SANDBOX_ROOT` (from the TextTest source).
- The command is split on whitespace, so paths in it can't contain spaces.
- Its stdout becomes `video.<app>`. Its stderr goes to `framework_tmp/video.collate_errs` in the kept
  sandbox, not into the results, so look there when the printout is empty or missing.
- A failing script, or a missing file, shows up as a missing or changed `video.<app>`, so the test fails.

What the printer should print, and how to make it coarse enough to give the same printout on
other platforms and tool versions while still noticing real changes, is in **texttest-design**
("Printers for binary output"). In short: it prints only the file, never reads the approved results,
and is tuned by measuring cross-platform differences, false alarms and sensitivity.

To check changes to a folder rather than a file, use `create_catalogues:true` (see texttest-design).

## Input from an earlier step

When the command needs the output of another one, check in a copy of that output as test data (see
texttest-design for why) and copy it in with `copy_test_path`. Write down in the data folder how it
was made. Ask the user before checking in large binary files.

**Check git can see new test data:** a `.gitignore` rule for the project's work folder (e.g. `output/`
without a leading `/`) also matches a folder of that name under `tests/data/`. Run `git status` or
`git check-ignore -v <file>` after adding data. Anchor the rule (`/output/`) if it should only match
the top-level folder.

**Testing "the input is missing":** git doesn't keep empty folders, so a test can't have an empty
folder of its own to override the shared data. Point the program at a folder that doesn't exist
instead, in the test's `environment.<app>` (*verified*):
```
MY_WORK_DIR:$TEXTTEST_SANDBOX/empty_work_dir
```
