---
name: texttest-commandline
description: Set up and write automated approval tests with TextTest (texttest.org), which runs a command line program and compares its outputs against approved versions. Use when a project, in any language contains command-line programs or has config.<app> / testsuite.<app> / options.<app> / stdin.<app> files, or the user wants system-level "approval" or "golden master" tests of command-line tools, or of library code driven through a small test-rig program, instead of unit tests. For how to design the tests and printers, and keep them passing on several platforms, see texttest-design.
---

# Testing with TextTest

TextTest runs the program under test as a separate process, in a fresh sandbox folder for each test. It
saves what came out (stdout, stderr, exit code, any files you ask for) and compares it with the
approved versions stored in the test's folder. A test is a folder of plain text files, not code, so you
write tests by writing the command line and the starting data, running it once, and approving the
output after reading it carefully.

This skill is the mechanics: files, config, commands. What a test should be, how to write printers, and
how to keep results passing on other platforms and tool versions are in **texttest-design**.

TextTest doesn't care what language the program is written in: it starts a process and reads what
comes out. This file has what is the same for every language. What differs is how the program is
started (`executable` and `interpreter`), how it's built, where the tests sit in the project, how a
test rig gets at the code, and a few things the language's runtime prints or does differently on
another machine. **Read the file for the program's language too:**

| Language | Read | Worked example |
|---|---|---|
| Python | [python.md](python.md) | tutorial_part1_python |
| Java (Gradle) | [java.md](java.md) | tutorial_part1_java |
| C# / .NET (`dotnet` CLI) | [csharp.md](csharp.md) | tutorial_part1_csharp |
| C++ (CMake) | [cpp.md](cpp.md) | tutorial_part1_cpp |

Other languages have no file yet: see "Known gaps".

## Worked examples

Several examples below come from the TextTest tutorial,
[texttest/tutorial_part1_python](https://github.com/texttest/tutorial_part1_python/tree/with_tests) (the `with_tests` branch has the finished tests; `main` has the
starting code). Its programs are in Python; the same exercises in Java, built with Gradle, are in
[texttest/tutorial_part1_java](https://github.com/texttest/tutorial_part1_java/tree/with_tests), and
in C#, built with the `dotnet` CLI, in
[texttest/tutorial_part1_csharp](https://github.com/texttest/tutorial_part1_csharp/tree/with_tests),
and in C++, built with CMake, in
[texttest/tutorial_part1_cpp](https://github.com/texttest/tutorial_part1_cpp/tree/with_tests), with
the same tests and (nearly) the same approved results. Comparing the suites shows which parts
of a suite depend on the language: only the `executable` and `interpreter` lines of `config.<app>`,
and where the suite sits.
Read them when you want a complete, working suite to copy from:
- [`supermarket_receipt`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/supermarket_receipt): a test rig for library code, shared `catalog.csv` with per-test
  `cart.csv` / `offers.csv`.
- [`search_replace`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/search_replace): options and stdin, collating an edited text file (`edited_fish`), filtering
  dates and sandbox paths.
- [`log_dump`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/log_dump): redirecting a home-folder path with `LOG_LOCATION`, and a printer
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
- **Tests beside the source:** e.g. `src/` and `test/`, with the suite in `test/`.
- **Where the language's build tool expects tests:** e.g. `src/test/texttest/` in a Gradle or Maven
  project, next to `src/test/java/` (see [java.md](java.md)), `test/texttest/` beside the
  `src/<Project>` folders of a .NET solution (see [csharp.md](csharp.md)), or beside `src/` in a
  CMake project (see [cpp.md](cpp.md)).

Wherever it is, start TextTest with `-d <that folder>`, and build every path in the config from
`${TEXTTEST_ROOT}` (below).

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

executable:${TEXTTEST_ROOT}/../src/mypkg/cli.py   # how to start the program: see below
interpreter:...                              # and the file for its language

copy_test_path:Sample input folder           # copied into each sandbox, if TextTest finds it

[extra_search_directory]
default:${TEXTTEST_ROOT}/data
[end]

[run_dependent_text]
stdout:{INTERNAL writedir}{REPLACE <sandbox>}
stdout:\\{REPLACE /}
stdout:\d{4}-\d\d-\d\d \d\d:\d\d{REPLACE <timestamp>}
```

- **Dictionaries** are written as `[name]` ... `[end]` sections of `key:value` lines. Ordinary
  settings added *after* a section without an `[end]` are read as part of it: TextTest warns
  (`Config entry name '...' found in section '...', but defined at global scope. Did you forget an
  [end] marker?`), and some of them (e.g. `batch_external_format`) then silently have no effect.
  Append new settings above the first section, or close it with `[end]`.
- **`${TEXTTEST_ROOT}` is set for the test, not for TextTest itself**: it works in `executable`,
  `interpreter`, `copy_test_path` and the like, but not in settings TextTest uses on its own behalf,
  such as `batch_external_folder` (texttest-ci).
- **Environment variables** like `${TEXTTEST_ROOT}` are expanded in config values. Use them so the
  suite works from any checkout. `TEXTTEST_ROOT` is always the root suite folder (the one holding the
  root `config.<app>`), even in a sub-suite's `config.<app>`.
- **Build paths from `${TEXTTEST_ROOT}`, not `${TEXTTEST_HOME}`.** `TEXTTEST_HOME` is whatever folder
  `-d` (or the current folder) pointed at, so it changes with how TextTest was started. For example, a
  suite in `test/` with `executable:${TEXTTEST_HOME}/test/test_rig.py` worked with `-d .` from the
  parent folder but was rejected with `-d test` ("executable program .../test/test/test_rig.py does
  not exist"). `${TEXTTEST_ROOT}/test_rig.py` worked both ways.
- **Exit codes** are recorded in `exitcode.<app>` automatically, so a changed exit code fails the test.
  The file is only written when the code isn't 0; no `exitcode.<app>` means exit 0.

## Starting the program: `executable` and `interpreter`

TextTest runs `<interpreter words> <executable> <the test's options>`, with the sandbox as the working
folder. So for any language, decide what goes in each:

| The program is | `executable` | `interpreter` |
|---|---|---|
| a native binary (C, C++, Go, Rust, a .NET app host) | the built binary's path | none |
| a script (Python, Ruby, shell, Node) | the script's path | the language's runner, often optional |
| a JVM program | its main class name, or a `.jar` | `java` and its classpath |
| started through a project tool (`uv run`, `dotnet`, `node`) | the script or built program | the tool with its arguments |

How TextTest treats them (from the 4.5 source, `checkExecutableExists` and `getInterpreter`):
- **An absolute `executable` path must exist**, or the application is rejected ("The executable
  program '...' does not exist"). A relative one is checked too, except a `.jar`, a file copied in
  as test data, or anything when the interpreter contains `java`: that is what lets a Java main
  class name be the executable.
- **An `interpreter` that is an absolute path must exist**; a bare command name (`python`, `java`,
  `uv`) is looked up on PATH when the test runs.
- **With no `interpreter`, TextTest picks one from the executable's extension:** `.py` runs with
  `python` (`py -3` on Windows), `.rb` with `ruby`, `.jar` with `java -jar`. Anything else runs
  directly, so on UNIX a script needs its executable bit and a `#!` line.
- **The interpreter is a command line split into words**, and may carry its own arguments
  (`java -cp ...`, `uv run --quiet --project ...`). It isn't run through a shell, so no `&&` or
  redirections; anything like a `*` is passed to the interpreter as it is.

Prefer whatever the project's own tools already produce and use, so the tests run the program the
same way users and CI do.

## Compiled programs: TextTest doesn't build

For a compiled language, TextTest runs whatever build output is there; it never compiles. So:
- **Build before every run.** A stale build makes tests pass or fail for code that isn't the code
  you're looking at. A missing one fails every test with the runtime's own error on stderr and a new
  exit code (Java: `Error: Could not find or load main class ...`, exit 1); read that as "not
  built", not as a behaviour change, and don't approve it. (An absolute `executable` path that
  doesn't exist, such as a .NET `.dll`, rejects the application instead, so no tests run.)
- **Point the config at the build tool's output** (Gradle's `build/...`, CMake's build folder,
  `bin/Release/...`), the same path in every clone, not an IDE's private output folder.
- **Give the project one command that builds, then runs the tests** (see "One command to build and
  test"). People still start the TextTest GUI themselves to view and approve, after building.
- **Several build configurations** (Debug/Release, two compilers): a *version* per configuration,
  with its own `executable` (see "Versions").

## A test rig for library code

When the code to test isn't a command-line program (a library, a class with no `main`), write a
small **test rig**: a program in the same language that reads the test's data files from its
working folder (the sandbox), calls the code, and prints the result with a printer. TextTest runs
the rig as its `executable`. In the [`supermarket_receipt`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/supermarket_receipt)
example the rig reads `catalog.csv`, `offers.csv` and `cart.csv` if they exist, checks out the cart,
and prints the receipt.
- Keep the rig with the project's test code (`test/`, `src/test/<language>/`), not in the shipped
  program, and build it with the tests.
- Treat a missing data file as "none" (an empty cart), so a test needs only the files that make it
  different.
- The rig must see the code under test: a module search path, a classpath, a project reference or a
  linked library. How depends on the language; see its file.
- Keep it small. The more logic it has, the more of the test is testing the rig.

## Giving the program its input

A test controls the program through four things, all plain files in the test folder:
- **`options.<app>`:** command-line arguments, on one line, separated by spaces. On Windows, a
  string containing `Program Files` (here, in `interpreter`, or in `executable`) is **not split at
  all**: TextTest treats the whole thing as one path, so `interpreter:C:\Program Files\Python312\python.exe -u`
  looks for a program called `python.exe -u`. Keep arguments out of such strings (or install
  outside `Program Files`); from `plugins.splitcmd`, not tried on Windows.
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
point it into the sandbox. Example ([`log_dump`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/log_dump)): a log collector that reads `~/logs/app*/errors.log`
unless `LOG_LOCATION` is set got `LOG_LOCATION:logs` in `environment.<app>` (relative: the program's
working folder is the sandbox) and a checked-in `logs/` folder with `copy_test_path:logs`. If there's
no such setting, adding one is a small change to the program that makes it testable: ask the user
first.

## Test data and the sandbox

- **`copy_test_path:<name>`** copies a file or folder of that name into the sandbox (`link_test_path`
  symlinks it on UNIX). The value can contain spaces.
- **Where TextTest looks for it:** the test's folder first, then each parent suite up to the root, then
  the `extra_search_directory` folders. So shared data goes in one place (e.g. `tests/data/`), and a
  test or suite overrides it by having its own copy with the same name. A typical pattern ([`supermarket_receipt`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/supermarket_receipt)): a test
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
- **Options files** at every level are combined. `{CLEAR}` drops the more general ones, and
  `{CLEAR <option>}` just one (see "Removing an inherited setting" below). `$VAR` and `${VAR}` in
  them are replaced from the test's environment, e.g. `--input $TEXTTEST_SANDBOX/in.txt`.
- **The environment variable can name the data instead**: `copy_test_path:$MY_DATA` copies whatever
  `MY_DATA` points to (from `environment.<app>` or the outside environment) and changes `MY_DATA` to
  the copy in the sandbox. Or keep the name and add `[test_data_environment]` `data:MY_DATA`, which
  sets `MY_DATA` to the sandbox copy of `data`. Both set the variable even when no data is found.
  This is the cure when a program finds its input through a variable and the test can't find the
  file: no option or path needs changing.
- **Variants of the same data**: `copy_test_path_merge:<name>` combines every `<name>` found from
  the root down to the test instead of taking the nearest: files are appended (general first),
  folders are merged with the most specific copy of each file winning. Good for a settings file or a
  data folder where tests change one file. `copy_test_path_script` (`<name>:<script>`) runs your
  script with source and destination instead of copying, e.g. to fill in a template; and test data,
  like results, can have a version suffix (`data.<app>.mssql`) picked up only with that version.
  `partial_copy_test_path` (UNIX only) copies only the files a test changes and links the rest, for
  very large data.
- **Environment files** are also combined, and the most specific value wins.

## Filtering output that changes between runs

`[run_dependent_text]` lines are `<file stem>:<regex>{REPLACE <text>}`. TextTest saves the **raw**
output and applies the filters to both sides only when it compares results. So approved files still show
real paths and times. That's expected, not a failure to filter.

Common filters:
- `{INTERNAL writedir}`: the sandbox path. Put this filter first.
- `\\{REPLACE /}`: Windows path separators. Results approved on Windows then also match on macOS and
  Linux. For example ([`search_replace`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/search_replace)), `stdout:{INTERNAL writedir}{REPLACE <sandbox>}` alone turned a Windows-approved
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

**`home_operating_system` doesn't fix paths, but it does load per-platform config.** Setting
`home_operating_system:nt` (the results were approved on Windows) does not change separators in the
output: the failure above still fails with it set. Use the `\\` filter for paths. What it does do:
on any other OS, TextTest adds that OS's name (`posix` or `nt`, Python's `os.name`) as an implied
base version, so `config.<app>.posix` (and any `*.posix` result or data file) is loaded on macOS and
Linux without `-v`. That is how BeeFriendly and newsletter-microservices switch `venv/Scripts/` to
`venv/bin/`. **Don't remove it from a suite that has `.posix` files**: they stop loading. For a suite
approved on macOS/Linux, `home_operating_system:posix` plus `config.<app>.nt` works the same way on
Windows. (It also passes files with no `run_dependent_text` through an empty filter, presumably to
normalise line endings. The implied version isn't in the 4.5 docs; it's from `default/__init__.py`.)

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
some of the file still matters. Two narrower forms: `discard_file_if_empty:<stem>` drops the file only
when it has nothing but whitespace (so an empty stderr needs no approved file, but any output still
fails), and `[discard_file_text]` `<stem>:<pattern>` drops it when it contains the pattern.

**Numbers that differ in the last digits** between compilers, platforms or library versions: rather
than filtering them away, give a tolerance. `[floating_point_tolerance]` `stdout:0.01` treats two
floating-point numbers as equal when they differ by at most 0.01 (absolute);
`[relative_float_tolerance]` `stdout:0.01` allows 1%. TextTest compares the two numbers itself, after
the other filters, so the approved file keeps its value and a bigger change still fails (checked:
`1.005` against an approved `1.000` passes with 0.01, `1.05` fails). The relative tolerance is
measured against the approved value. It compares line *n* of the approved file with line *n* of the
new one, not a real diff, so the numbers must be at the same place on the same line, and **when a
line is added or removed, the tolerance stops applying to every line after it**: their numbers show
as differences too (from the source). `[floating_point_split]` gives the separator when numbers are
glued to other text.

**More than one line, or part of a line** (from the 4.5 filter syntax, not all tried here):
- `<pattern>{LINES 3}` removes the matching line and the 2 after it; `{PREVLINES 2}` the 2 before.
- `<start>{->}<end>` removes everything between the two matches (`{[->]}` also removes the start and
  end lines). Use it for a block such as a stack trace or a dump whose size varies.
- `{LINE 1}` removes line 1; `<pattern>{WORD 3}` removes only the third word (`{WORD -1}` the last,
  `{WORD 4+}` from the fourth on), and can be combined with `{REPLACE}`; `<pattern>{MATCH 2}` only the
  second matching line.

**Removing an inherited setting**: a list value `{CLEAR LIST}` empties what more general configs
set, and `{CLEAR <value>}` removes one value, e.g. in a suite's config `[run_dependent_text]`
`stdout:{CLEAR LIST}` to drop the root's stdout filters there. The same works in `options.<app>`:
`{CLEAR}` drops the more general files' options, `{CLEAR --verbose}` one flag, and
`{CLEAR -o out.txt}` an option with its value (the words must match as a sequence: `{CLEAR -o}`
alone would leave `out.txt` behind).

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

How to run the tests, choose which ones, read the results and diffs, approve, and report to the
user is in **texttest-running-tests**. 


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

## One command to build and test

Give the project one command that works on every platform, in a new or existing clone, and does:
1. check the tools the tests need are on PATH (TextTest, and e.g. `ffmpeg`), with a clear message if
   not;
2. build the program and any test rig, and install dependencies (in a new clone too);
3. run `texttestc -d <the suite folder> -a <app> -con` plus any arguments it was given, **with stdin
   empty**: otherwise the console asks "Approve?" for every failed test and waits;
4. fail (exit non-zero) when TextTest does, and also when the output says "Rejected Application ...
   no tests matching the selection criteria found": nothing ran, and TextTest exits 0 for that
   (see texttest-running-tests). That line is on **stderr**, so check both streams. Other
   rejections (a config error, a missing executable) already exit 1.

Use the project's own build tool where it has one, so the command is the one developers and CI
already know: a `build_and_test.py` for Python, a Gradle task for Java (`./gradlew texttest`), an MSBuild target for C# (`dotnet build -t:TextTest`), a CTest test for C++ (`cmake --build` then `ctest`); see
the language's file. Build every path from the project's location, not the current folder, so it runs
from anywhere. People still run `texttest` / `texttestc` directly to view and approve differences.

## Checking files the program writes

TextTest compares only stdout, stderr and the exit code unless you collate other files. `[collate_file]`
copies a file from the sandbox to a result file `<stem>.<app>`, and `[collate_script]` turns it into
text first. That's how you check a binary output (an archive, an image, a database, a video): a
**printer** script prints it as text that a diff can show.

**A text file needs no script**: a search-and-replace tool ([`search_replace`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/search_replace)) edits `fish.txt` in place, so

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

**A binary file through a printer** ([`log_dump`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/log_dump)): a tool that writes `logs.tar.gz`, with a small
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

**The printer needn't be in the program's language.** It's a separate command, so write it in
whatever reads the format most easily and is sure to be installed where the tests run: often Python,
even for a Java or C++ program, or the project's own language when it already has the code that
reads its output. Write the interpreter into the command (`python ...`, `java -cp ... `): the
`interpreter` setting doesn't apply to collate scripts, and the guess from the file's extension is
only made on Windows (from the 4.5 source, `runCollationScript`).

When several suites share a printer, the collate script belongs in the root `config.<app>`, keyed by
a stem. Each test then names only the file it produces:

```
# tests/config.<app>
[collate_script]
dump:python ${TEXTTEST_ROOT}/read_dump.py

# the test's config.<app>
[collate_file]
dump:out/logs.tar.gz
```

How it behaves:
- **The collated file's path is added as the script's last argument,** after any arguments written in
  the config.
- The script runs **in the test's sandbox** and `${TEXTTEST_ROOT}` is expanded. Its stdin is **not**
  empty: it inherits TextTest's, so a printer that reads stdin hangs in an interactive console run.
  (With several scripts for one stem, each later one reads the previous one's stdout.)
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
runs a Python and a shell version of the program against the same tests). More on versions, base
versions, the OS versions TextTest adds by itself, and approving into the right one: **texttest-versions**.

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

## Known gaps

- **Languages without a file yet** (Go, Rust, Ruby, JavaScript, ...): the generic sections above
  apply; check each language-specific point by trying it, and write a file for the language like
  [python.md](python.md), [java.md](java.md), [csharp.md](csharp.md) and [cpp.md](cpp.md) once it
  has a worked example.
