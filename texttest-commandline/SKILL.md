---
name: texttest-commandline
description: Set up and write automated approval tests with TextTest (texttest.org), which runs a command line program and compares its outputs against approved versions. Use when a project (Python especially, but the mechanics apply to any language) contains command-line scripts or has config.<app> / testsuite.<app> / options.<app> / stdin.<app> files, or the user wants system-level "approval" or "golden master" tests of command-line tools, or of library code driven through a small test-rig script, instead of unit tests. For how to design the tests and printers, and keep them passing on several platforms, see texttest-design.
---

# Testing with TextTest

TextTest runs the program under test as a separate process, in a fresh sandbox folder for each test. It
saves what came out (stdout, stderr, exit code, any files you ask for) and compares it with the
approved versions stored in the test's folder. A test is a folder of plain text files, not code, so you
write tests by writing the command line and the starting data, running it once, and approving the
output after reading it carefully.

This skill is the mechanics: files, config, commands. What a test should be, how to write printers, and
how to keep results passing on other platforms and tool versions are in **texttest-design**.

## Worked examples

Several examples below come from the TextTest tutorial,
[texttest/tutorial_part1](https://github.com/texttest/tutorial_part1/tree/with_tests) (the `with_tests` branch has the finished tests; `main` has the
starting code). Read them when you want a complete, working suite to copy from:
- [`supermarket_receipt`](https://github.com/texttest/tutorial_part1/tree/with_tests/supermarket_receipt): a test rig for library code, shared `catalog.csv` with per-test
  `cart.csv` / `offers.csv`.
- [`search_replace`](https://github.com/texttest/tutorial_part1/tree/with_tests/search_replace): options and stdin, collating an edited text file (`edited_fish`), filtering
  dates and sandbox paths.
- [`log_dump`](https://github.com/texttest/tutorial_part1/tree/with_tests/log_dump): redirecting a home-folder path with `LOG_LOCATION`, and a printer
  (`read_dump.py`) for a `.tar.gz` archive.

The mocking tutorial, [texttest/tutorial_mocking_dependencies](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests),
adds [`ci_script`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/ci_script)
(git repositories as test data, catalogues, wildcard filters and collation, unordered output) and
[`petstore`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/petstore)
(versions). Its CaptureMock parts are in texttest-setup-capturemock.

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
      stdin.yt                  # optional: piped to the program's standard input
      environment.yt            # optional: env vars for this test
      stdout.yt  stderr.yt  exitcode.yt   # approved results, written by TextTest when you approve
```

Folder names become test names. Tests are only run if they're listed in their parent's `testsuite.<app>`.

Other layouts work just as well; match what the project already has:
- **Flat:** `config.<app>`, `testsuite.<app>` and the test folders sit next to the program, with no
  `tests/` folder. Fine for a single small tool.
- **Tests beside the source:** e.g. `src/` and `test/`, with the suite in `test/` and the program's
  modules found through `environment.<app>` (`PYTHONPATH:${TEXTTEST_ROOT}/../src`).

**Making a test by hand**: create the folder, add its name to `testsuite.<app>`, and add
whichever input files it needs (`options`, `stdin`, data). A test with no input files at all is
valid: it runs the executable with no arguments. Run it; the first run reports "new results" and you
approve after reading them. A name in `testsuite.<app>` with no folder gives `WARNING: The test <name>
could not be found` and is skipped. (The GUI comments such lines out in the file for you.) Lines
starting with `#` are comments.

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
  suite works from any checkout. `TEXTTEST_ROOT` is always the root suite folder (the one holding the
  root `config.<app>`), even in a sub-suite's `config.<app>`.
- **Build paths from `${TEXTTEST_ROOT}`, not `${TEXTTEST_HOME}`.** `TEXTTEST_HOME` is whatever folder
  `-d` (or the current folder) pointed at, so it changes with how TextTest was started. For example, a
  suite in `test/` with `executable:${TEXTTEST_HOME}/test/test_rig.py` worked with `-d .` from the
  parent folder but was rejected with `-d test` ("executable program .../test/test/test_rig.py does
  not exist"). `${TEXTTEST_ROOT}/test_rig.py` worked both ways.
- **The executable** must be an existing file path. The interpreter runs it, with the test's options
  added after it.
- **`interpreter` is optional for common script types.** With no `interpreter` set, TextTest picks one
  from the executable's extension: `.py` runs with `python` (`py -3` on Windows), `.rb` with `ruby`,
  `.jar` with `java -jar` (`.py` scripts don't need the executable bit). Leaving it unset is the most portable choice
  for a plain script: `interpreter:python` fails on a machine where only `python3` is on PATH, and on
  Windows `py -3` is the launcher that's reliably there. Set it when the program needs a project
  environment, as below.
- **For Python projects with dependencies,** running a module that ends in `if __name__ ==
  "__main__": main()` through `uv run --project` works the same on Windows, macOS and Linux. It
  doesn't depend on `.venv/Scripts` vs `.venv/bin`, and the virtual environment doesn't need
  activating.
- **Exit codes** are recorded in `exitcode.<app>` automatically, so a changed exit code fails the test.
  The file is only written when the code isn't 0; no `exitcode.<app>` means exit 0.

## Giving the program its input

A test controls the program through four things, all plain files in the test folder:
- **`options.<app>`:** command-line arguments, on one line, separated by spaces.
- **`stdin.<app>`:** piped to standard input. Use it for programs that read data from stdin and for **interactive programs**: put the answers to their prompts in it, one per line.
- **`environment.<app>`:** environment variables (below).
- **Test data** copied into the sandbox (next section).

**The working folder is the sandbox.** Relative paths in options (`fish.txt`) and files the program
writes to its current folder (`logs.tar.gz`, `minesweeper.log`) land in the sandbox, so they never
touch the checkout. Look in a kept sandbox (`-keeptmp`) after the first run for files you didn't
expect, and decide whether to check them (collate) or not.

**Keep the program away from the real machine.** A program that reads from or writes to the user's
home folder, a fixed system path, a real service or the clock makes tests that depend on whoever runs
them. Look for a setting that redirects it (an environment variable, an option, a config file) and
point it into the sandbox. Example ([`log_dump`](https://github.com/texttest/tutorial_part1/tree/with_tests/log_dump)): a log collector that reads `~/logs/app*/errors.log`
unless `LOG_LOCATION` is set got `LOG_LOCATION:logs` in `environment.<app>` (relative: the program's
working folder is the sandbox) and a checked-in `logs/` folder with `copy_test_path:logs`. If there's
no such setting, adding one is a small change to the program that makes it testable: ask the user
first.

## Test data and the sandbox

- **`copy_test_path:<name>`** copies a file or folder of that name into the sandbox (`link_test_path`
  symlinks it on UNIX). The value can contain spaces.
- **Where TextTest looks for it:** the test's folder first, then each parent suite up to the root, then
  the `extra_search_directory` folders. So shared data goes in one place (e.g. `tests/data/`), and a
  test or suite overrides it by having its own copy with the same name. A typical pattern ([`supermarket_receipt`](https://github.com/texttest/tutorial_part1/tree/with_tests/supermarket_receipt)): a test
  rig reads `catalog.csv`, `offers.csv` and `cart.csv`; the root suite holds the shared
  `catalog.csv`, and each test folder holds only the `cart.csv` / `offers.csv` that make it a
  different scenario. A test with no `cart.csv` anywhere tested the empty cart.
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
  Linux. For example ([`search_replace`](https://github.com/texttest/tutorial_part1/tree/with_tests/search_replace)), `stdout:{INTERNAL writedir}{REPLACE <sandbox>}` alone turned a Windows-approved
  `Replacing in C:\Users\...\SearchInOneFile\fish.txt` into `<sandbox>\fish.txt`, which failed
  against `<sandbox>/fish.txt` on macOS; adding this line fixed it. Anything after
  `{INTERNAL writedir}` in the same filter is ignored, so it can't swallow the separator itself.
- Dates and times, and file modified times. Copied test data may or may not keep the original
  timestamp. Log lines that start with a timestamp: `stdout:^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3}{REPLACE
  <timestamp>}`.
- Process ids, port numbers, random temporary names.

**Keep the label, hide the value, with a back-reference**: `\1` in the replacement is
the first group of the regex, so `stdout:(process_id)=\d+{REPLACE \1=<pid>}` keeps the word and hides
the number, and `stdout:(running at ).*${REPLACE \1<date>}` keeps everything before the date.

**`home_operating_system` doesn't fix paths.** Setting `home_operating_system:nt` (the results were
approved on Windows) does not change separators in the output: the failure above still
fails with it set, and removing it from suites approved on Windows changes nothing on macOS. In the
4.5 source its only effect on comparison is to pass a file through an empty filter when it has no
`run_dependent_text` of its own (presumably to normalise line endings). Use the `\\` filter
for paths.

Filters apply to one file stem each. When stderr also shows paths (e.g. error messages naming the
input file), repeat the filters with `stderr:`. **A `*` key applies a filter to every file**,
including collated files, catalogues and CaptureMock recordings. The CI script from the
[mocking tutorial](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/ci_script)
writes its logs to a folder named after a 14-digit timestamp (`logs/.build20261127114101`), which shows
up in stdout, the catalogue and the recordings:
```
[run_dependent_text]
*:[0-9]{14}{REPLACE <timestamp>}
*:{INTERNAL writedir}{REPLACE <sandbox>}
```

**Lines that come out in a different order each run** (e.g. two builds running in parallel, each
printing `Build on <machine>: SUCCEEDED!` when it finishes): list them under `[unordered_text]`, keyed
by file stem, with a regex for the lines whose order doesn't matter:
```
[unordered_text]
stdout:Build on
```

**A file not worth comparing at all**: `discard_file:stderr` stops TextTest saving or comparing it
(e.g. a program that dumps a whole downloaded document to stderr for debugging). Prefer filtering when
some of the file still matters.

- **A filter without `{REPLACE ...}` deletes each whole line it matches**. Use it for lines
  whose number varies between machines, e.g. a warning printed once per CPU thread. This includes
  `{INTERNAL writedir}`: on its own it drops every line that mentions the sandbox (e.g. a
  `found dump: <sandbox path>/logs.tar.gz` line disappears). Prefer `{REPLACE <sandbox>}` unless the
  rest of the line says nothing either.
- **A suite's `[run_dependent_text]` adds to the root config's,** not replaces it. So keep
  general filters in the root and put ones that concern a single command in its suite.

**Noisy tools on stderr:** some tools the program calls (e.g. ffmpeg) print a banner and statistics on
stderr that change with the tool's version. Prefer making the program quieter (for ffmpeg, `-loglevel
warning`) over filtering all of stderr. Real warnings then still show and fail the test, and users see
less noise too. This changes the program, so ask the user first. Warnings may still contain memory
addresses (`0000024431190880` on Windows, `0x7fc48ef06800` on macOS): filter just the address with
`(0x)?[0-9a-fA-F]+`. The ffmpeg-specific filters are in texttest-video-editing.

**Pitfall:** the regex needs `\\` for a literal backslash. A single `\` before `{` silently turns into
an escaped brace. Shell heredocs can also lose backslashes, so read the config file back after writing
it.

## Running and approving

- **Where TextTest is:** on Windows it is usually installed as `texttest.exe` (GUI) and `texttestc.exe`
  (console), e.g. in `C:\TextTest`. Check with `which texttest texttestc` (Git Bash) or
  `Get-Command texttest`. On macOS and Linux, e.g. `~/.local/bin` (see texttest-install). If it isn't
  installed, `uvx --from texttest --with capturemock texttestc ...` runs the console version without
  installing anything.
- **Always pass `-d <root suite folder>`.** Without it, TextTest searches the current folder and its
  immediate sub-folders for any `config.*` file (e.g. `.habit-hooks/config.toml`). It then tries to load
  each one as an application. `-d` pointing at the folder *above* the suite also works (it finds
  `test/config.<app>` one level down), but has the same risk, so prefer the suite folder itself. Add
  `-a <app>` when the folder holds more than one application.
- **Commands:**
  - `texttest -d tests`: GUI. Easiest for people to review and approve.
  - `texttestc -d tests -a yt -con`: console mode, for agents. It asks about each failed test:
    `View details(v), Approve(a) or continue(any other key)?`. Pipe the answers in, e.g.
    `printf 'v\nq\n' | texttestc ...` to see the differences, and `printf 'a\n' | ...` to approve.
    **Always give it some stdin**: if stdin stays open (e.g. `texttestc ... | tail`), it waits at the
    prompt forever. `< /dev/null` answers "continue" to every prompt.
    Answering `v` also opens the `diff_program` from the user's personal config (e.g. Meld) in a
    window, if one is set, as well as printing the text diff. To keep windows off the
    user's screen, run with `-keeptmp < /dev/null` and diff the sandbox's files yourself.
  - **The exit code** is 0 when every test passed and 1 when any failed, so scripts and CI
    can use it. A `-d` folder that doesn't exist, or an `-a` with no matching `config.<app>`, exits
    1. **But when the application loads and no test is selected, it exits 0**: a
    `testsuite.<app>` naming only missing folders, or a `-t` that matches nothing, prints
    `Rejected Application ... no tests matching the selection criteria found` and exits 0. A build
    script should treat "Rejected Application" in the output, or no "succeeded"/"FAILED" lines, as a
    failure.
  - `-t <name pattern>`: run only some tests. `-ts <suite>` runs one suite, e.g. `-ts find_recording`.
  - `-keeptmp`: keep the sandboxes, in `~/.texttest/tmp/<app>.<timestamp>/<app>/<suite>/<test>/`.
    Without it, the sandbox is deleted at the end, even for failed tests. Delete the ones you kept
    afterwards, by name. The folder may hold the user's own kept runs, so don't delete everything in it.
- **Approving by hand**: run with `-keeptmp < /dev/null`, read the new `stdout.<app>`,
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
- **A test can override it too**, with a `config.<app>` in the test's own folder. Use
  this sparingly: for a test that runs a different command, not to wrap the usual one.
- **Build suite paths from `${TEXTTEST_ROOT}`, never relative to the suite folder.** Otherwise TextTest
  may also load the suite's `config.<app>` as a separate application and print "Rejected Application ...
  does not exist".

## One script to build and test

Give the project a script that works on every platform, in a new or existing clone, e.g.
`build_and_test.py` at the repo root using only Python's standard library, so it works in a
fresh clone even with TextTest not installed:
1. check the tools the tests need are on PATH (`uv`, and e.g. `ffmpeg`), with a clear message if not;
2. `uv sync` (creates `.venv` in a new clone, installs dev dependencies such as CaptureMock);
3. run `texttestc -d <repo>/tests -a <app> -con` plus any arguments it was given, with
   `stdin=subprocess.DEVNULL`, using `shutil.which("texttestc")` or else the `uvx` command above;
4. exit with TextTest's exit code, except exit non-zero if the output says "Rejected Application"
   (no tests ran, which TextTest reports as success; see "Running and approving").

Build every path from the script's own location (`Path(__file__).resolve().parent`), so it runs from
any folder. People still run `texttestc` directly to view and approve differences.

## Checking files the program writes

TextTest compares only stdout, stderr and the exit code unless you collate other files. `[collate_file]`
copies a file from the sandbox to a result file `<stem>.<app>`, and `[collate_script]` turns it into
text first. That's how you check a binary output (an archive, an image, a database, a video): a
**printer** script prints it as text that a diff can show.

**A text file needs no script**: a search-and-replace tool ([`search_replace`](https://github.com/texttest/tutorial_part1/tree/with_tests/search_replace)) edits `fish.txt` in place, so

```
copy_test_path:fish.txt

[collate_file]
edited_fish:fish.txt
[end]
```

copies the sandbox's `fish.txt` after the run to `edited_fish.<app>`. Pick a stem that says what it
is: here the file after editing, not the input.

**Only files created or changed during the run are collated**. A test where the user answers "no" and the file stays
as copied gets no `edited_fish.<app>` at all; if a bug made that run edit the file, the new
`edited_fish` result would fail the test. "Changed" means a new modification time, or a new checksum
with `detect_file_changes_by_checksum:true` (for tools that edit a file but keep its time).

**A binary file through a printer** ([`log_dump`](https://github.com/texttest/tutorial_part1/tree/with_tests/log_dump)): a tool that writes `logs.tar.gz`, with a small
`read_dump.py` that lists an archive's members:

```
[collate_file]
dump:logs.tar.gz
[end]

[collate_script]
dump:python ${TEXTTEST_ROOT}/read_dump.py
[end]
```

Check whether the project already has such a script (a debug dump, an `inspect` command, a report
mode) before writing one.

When several suites share a printer, the collate script belongs in the root `config.<app>`, keyed by
a stem. Each test then names only the file it produces:

```
# tests/config.<app>
[collate_script]
dump:uv run --quiet --project ${TEXTTEST_ROOT}/.. python ${TEXTTEST_ROOT}/read_dump.py

# the test's config.<app>
[collate_file]
dump:out/logs.tar.gz
```

How it behaves:
- **The collated file's path is added as the script's last argument,** after any arguments written in
  the config.
- The script runs **in the test's sandbox**, `${TEXTTEST_ROOT}` is expanded, and stdin is empty.
- It gets the test's environment (its `environment.<app>` variables) plus `TEXTTEST_ROOT`,
  `TEXTTEST_SANDBOX` and `TEXTTEST_SANDBOX_ROOT` (from the TextTest source).
- The command is split on whitespace, so paths in it can't contain spaces.
- Its stdout becomes `dump.<app>`. Its stderr goes to `framework_tmp/dump.collate_errs` in the kept
  sandbox, not into the results, so look there when the printout is empty or missing.
- A failing script, or a missing file, shows up as a missing or changed `dump.<app>`, so the test fails.

What the printer should print is in **texttest-design**. For a printer of rendered videos, see **texttest-video-editing**; for web pages, **texttest-webgui**; for Excel files, **texttest-spreadsheet**.

**Files whose names change each run**: use wildcards in the path, and `*` as the stem. The CI script
writes `src_update`, `log.localhost` and `log.my_other_machine` into a timestamped folder such as
`logs/.build20261127114101`:
```
[collate_file]
*:logs/.build*/*
```
Each matching file is collated under its own name, with dots turned into underscores:
`src_update.ci`, `log_localhost.ci`, `log_my_other_machine.ci`. **Names beginning with `.` don't match
a plain `*`**, so give the start of the name (`.build*`).

To check changes to a folder rather than a file, use `create_catalogues:true` (see texttest-design).

## Versions: the same tests against another program or setting

A *version* runs the same tests with extra config. Put the differences in `config.<app>.<version>`,
e.g. a second implementation of the program:
```
# config.petstore.sh
executable:${TEXTTEST_ROOT}/petstore.sh
```
Run it with `-v sh`. Its results are saved as `<stem>.<app>.<version>` (e.g. `stdout.petstore.sh`)
where they differ from the default version's, and the default results are used where they're the same.
`extra_version:sh` in `config.<app>` runs both every time. When approving in the console, pick
"Approve Version sh" to save the files for that version; plain "Approve" saves them as the default
results. A file the version doesn't produce at all is approved as a placeholder saying "Auto-generated
by TextTest to simulate missing file for this version...". With CaptureMock, see
texttest-setup-capturemock (the [petstore example](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/petstore)
runs a Python and a shell version of the program against the same tests).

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
instead, in the test's `environment.<app>`:
```
MY_WORK_DIR:$TEXTTEST_SANDBOX/empty_work_dir
```
