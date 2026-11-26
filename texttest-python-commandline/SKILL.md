---
name: texttest-python-commandline
description: Set up and write automated approval tests with TextTest (texttest.org), which runs a program and compares its outputs against approved versions. Use when a Python project contains command-line scripts and has config.<app> / testsuite.<app> / options.<app> files, or the user wants system-level "approval" or "golden master" tests of command-line tools instead of unit tests. Not for pytest or unit tests.
---

# Testing with TextTest

TextTest runs the program under test as a separate process, in a fresh sandbox folder for each test. It
saves what came out (stdout, stderr, exit code, any files you ask for) and compares it with the
approved versions stored in the test's folder. A test is a folder of plain text files, not code, so you
write tests by writing the command line and the starting data, running it once, and approving the
output after reading it carefully.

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

**Pitfall:** the regex needs `\\` for a literal backslash. A single `\` before `{` silently turns into
an escaped brace. Shell heredocs can also lose backslashes, so read the config file back after writing
it.

## Running and approving

- **Where TextTest is:** on Windows it is usually installed as `texttest.exe` (GUI) and `texttestc.exe`
  (console), e.g. in `C:\TextTest`. Check with `which texttest texttestc` (Git Bash) or
  `Get-Command texttest`.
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
  - `-t <name pattern>`: run only some tests. `-ts <suite>` runs one suite, e.g. `-ts find_recording`
    (*verified*).
  - `-keeptmp`: keep the sandboxes, in `~/.texttest/tmp/<app>.<timestamp>/<app>/<suite>/<test>/`.
    Without it, the sandbox is deleted at the end, even for failed tests. Delete them afterwards.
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

## One scenario per test

If a scenario needs the command run several ways (e.g. passing, and each of its warnings), make one
test for each, with its own `options.<app>`, not one test with a driver script that runs them all. A
combined test was tried and rejected by the user as confusing: the outputs run together, and one exit
code stands for several runs.
