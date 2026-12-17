---
name: texttest-design
description: How to design TextTest (texttest.org) approval tests - which interface a suite tests through, what one test is, choosing scenarios and test data, what to compare, printers, filtering run-dependent text, reading a set of failures, and keeping results passing on Windows, macOS and Linux and across tool versions. Use when planning, writing or reviewing TextTest tests, when deciding which suites a project needs and at what level, when writing or tuning a printer or test rig, when many tests fail at once, when approved results fail on another machine, platform or tool version, when deciding what to filter, or when a test shows a bug that won't be fixed yet.
---

# Designing TextTest approval tests

TextTest runs the program the way a user (or an agent) runs it, and compares **everything** that
came out with results a person has read and approved. The approved files are the assertions: what
you approve is what the test checks. Design so that a reader of the test folder can see what the
scenario is, and so that a real change fails the test while a run on another machine doesn't.

The mechanics (layout, config, sandbox, commands) are in **texttest-commandline**. This skill
is the reasoning behind them.

## Worked examples

Several examples below come from the TextTest tutorial,
[texttest/tutorial_part1_python](https://github.com/texttest/tutorial_part1_python/tree/with_tests) (the `with_tests` branch has the finished tests; `main` has the
starting code). Read them when you want a complete, working suite to copy from:
- [`supermarket_receipt`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/supermarket_receipt): a test rig for library code, shared `catalog.csv` with per-test
  `cart.csv` / `offers.csv`.
- [`search_replace`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/search_replace): options and stdin, collating an edited text file (`edited_fish`), filtering
  dates and sandbox paths.
- [`log_dump`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/log_dump): redirecting a home-folder path with `LOG_LOCATION`, and a printer
  (`read_dump.py`) for a `.tar.gz` archive.

## Choose the interface each suite tests through

Before writing a test, decide **who uses the program and through what**. An approval test is a
scenario its users would recognise, and the approved files are in their terms: a person reads a
page or a terminal, another program reads JSON. Test through that interface, so a change users
would notice fails a test, and a change they wouldn't notice doesn't.

| The program's users are | Test through | Skill |
|---|---|---|
| People at a terminal, or scripts | its command line | texttest-commandline |
| People in a browser | the pages, in a real browser | texttest-webgui |
| Other programs, over HTTP (a JSON or XML API, with a documented contract) | the API: requests and responses | texttest-mock-http |
| Its own code: rules, calculations, a library | a test rig that calls the code (below) | texttest-design, texttest-commandline |

**Two levels are usually enough**: a test rig for the rules, where there are many cases and each
must be fast, and use cases through the real interface, which show the whole thing works for a
user. Before adding a suite in between, check that it tests something neither of those does, or is needed to get feedback faster.

**A web application whose server renders the pages has no API.** Spring MVC with Thymeleaf,
Django or Flask templates, Rails, ASP.NET MVC with Razor, PHP: every answer is a whole HTML page,
a form post is answered with a redirect to the next page, and the only client is the browser. Its
HTTP traffic is the browser's traffic, not an interface anyone programs against. Recording it with
CaptureMock and replaying it (texttest-mock-http) gives tests written as form posts and headers,
and approved results that are markup. Test such an application through its pages (texttest-webgui), and its rules through a test rig.

### Example with two suites
PetClinic has [two suites](https://github.com/emilybache/spring-petclinic/tree/main/src/test/texttest): `pets`, a Java rig for the "Add New Pet" form's rules, and
`gui`, the use cases in a browser.
Signs that a web application has a real API instead: answers in JSON or XML, an OpenAPI or Swagger
description, clients other than its own pages (a mobile app, other services, a JavaScript front end
that calls it). One endpoint that also answers JSON (PetClinic's `/vets`) doesn't make an API; a
unit or controller test covers it.

A plan that names a skill for each suite is still a plan: check that the program fits the skill's
examples before building, not after.

## One test is one act

- **A test runs the command once**, with its own inputs: options, stdin, environment or data. Before
  adding a test, check its inputs differ from every existing test; if not, improve the existing test.
  Same options with a different answer on stdin (commit the edit, or don't) is a different scenario.
- **Check every aspect of that one run in the same test**, through its stdout, stderr, exit code and
  collated files. Several tests with identical inputs that only collate or check different things
  repeat the same act, and reviewers find them confusing.
- **Several runs are several tests.** Don't combine runs in one test with a driver script: the outputs
  run together and one exit code stands for several runs. (A driver that runs *one* scenario through
  library code is fine: see "Test rigs" below.)
- **A command that works on another command's output gets it as checked-in test data**, not by running
  the earlier command first. Write down next to the data how it was made (exact commands, tool
  versions), so it can be re-made. Changes to the earlier step then can't break this step's tests.
- **Test the happy path and the failures that matter, not every option.** Keep a scenarios file listing
  what's tested, what's planned, and what's deliberately not tested, so nobody re-litigates it.
  For an application with users, write it in their words and in priority order, so they can
  review it: OSPOS's [`texttest-scenarios.md`](https://github.com/emilybache/opensourcepos/blob/texttest_demo/docs/texttest-scenarios.md) gives each scenario as
  Given/When/Then a cashier would recognise, marks which are automated, and notes what each
  approved printout can and can't show.
- **Cover the behaviour, then its edges.** Typical first suite for a small tool: the help or usage
  text (often what it prints with no arguments or `--help`), the sample from its documentation, one
  test per feature or rule, and edge cases on the boundaries of each rule. For a "5 for the price of
  X" offer that means 4 items (no offer), 5, 6 and 16; for a grid, 1x1, a single row, a single
  column, all filled. Programs often ship sample input: start with it.
- **Name each test after its scenario** (`five_for_y_discount_with_four`, `ReplaceInOneFile`,
  `helptext`). When many tests fail at once, the names of the failing ones are the first clue (see
  "Reading a set of failures").

## Choosing test data

- **Share what's common, override what makes the scenario.** Put default data in the root suite
  folder and give each test only the files that differ. Each test folder then shows at a glance what
  its scenario is (e.g. the [supermarket test rig](https://github.com/texttest/tutorial_part1_python/tree/with_tests/supermarket_receipt): a shared product catalogue at the root, and
  in each test only the cart and special offers it needs).
- **Put data at the lowest level that uses it, and move it up when a second test needs it.** Data
  most tests in a suite use goes in the suite's folder; data only one test uses goes in that test's
  folder, and nowhere else. OSPOS's shop suite began with one item at suite level; Tea Towel
  started in the one test that sold it, and moved up when a second test did. So a test folder
  shows what's special about its scenario, and the shared data holds only what's really shared.
  When moving data up, the tests that already used it should pass unchanged: that checks the move.
- **Keep data small and readable.** A reviewer should be able to check the approved output against
  the input by hand. A 7x16 grid is a good "large" case; 10,000 lines isn't. Choose values that
  make that easy: OSPOS's shop sells items at 8.00, 12.50 and 4.00, so every receipt can be
  checked by mental arithmetic.
- **Empty files and folders are data too.** A program that only collects files doesn't care about
  their content, so empty files are fine (git keeps empty files, not empty folders).
- **An absent file can be a scenario** if the program handles it: a test rig that treats a missing
  `cart.csv` as an empty cart gets an "empty cart" test with no data at all.
- **Link what the program only reads, copy what it changes.** A CI script that pulls from `repo` into
  a checkout `source` gets `link_test_path:repo` (shared, never changed) and `copy_test_path:source`
  (each run updates its own copy, so the test can run again and again). With `create_catalogues:true`,
  add `test_data_ignore:.git` so git's internal files don't show up as changes. A real repository
  changes when people commit to it; record the git calls with CaptureMock (texttest-mock-commands) so
  the tests stop depending on its state.

## Keep the program away from the real machine

A test has to give the same result for anyone, anywhere, any day. Look for everything the program
reads from or writes to outside its arguments and working folder:
- **Home folder, fixed paths, real services:** redirect them into the sandbox through an environment
  variable, option or config file (e.g. a log collector reading `~/logs` unless `LOG_LOCATION` is
  set). If the program has no such setting, adding one is the smallest change that makes it
  testable; ask the user first.
- **Other programs and services** (git, a web API, a mail server, a remote machine): record and
  replay them with CaptureMock (texttest-setup-capturemock), or put a hand-written fake program on
  PATH (texttest-mock-commands). Or run them for real, if they're quick, local and answer the same
  everywhere. Each boundary can be handled differently: the
  [CI tutorial](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/ci_script)
  records `git` and `smtplib`, fakes `ssh` and runs `gcc` for real, without changing the script.
- **Environment variables the program reads** end up in its output and recordings: the CI script built
  email addresses from `$USER`, so its approved results only passed for the person who approved them.
  Fix them for the tests in `environment.<app>` (`USER:ci_user`).
- **The clock, process ids, random names:** filter them (see below), or better, keep them out of what
  the test checks. A test rig can pass a fixed date to the code instead of letting it read the clock.
- **Files a server writes in its own folders** (a cache, sessions, uploads, compiled templates)
  are shared by every test's server, and by the developer's running copy, even when each test has
  its own database and port. OSPOS counts login attempts in its file cache for a rate limit (5 a
  minute), so two runs of a suite with four logins, one soon after the other, locked tests out at
  random; its settings are cached there too.
  Point such folders into the sandbox (texttest-webgui, "Keep each test's server apart").
- **Files written to the working folder** (logs, archives, temp files) land in the sandbox. After the
  first run, look at the kept sandbox and decide for each one: collate it, or ignore it on purpose
  (and say so in the scenarios file). *Example:* a puzzle solver writes `minesweeper.log` with
  millisecond timings on every line. Ignoring it is reasonable; collating it with the timings
  filtered would also check what it logged.
- **Delays:** a program that sleeps or waits makes the suite slow, but isn't a correctness problem.
  Leave it unless the suite gets too slow to run often.

## Test rigs: when there's no command line

TextTest runs a program, but the code to test is often a library, a class or one part of a bigger
system (a pricing engine, a parser, a rules module). Write a small **test rig**: a script that

1. reads the scenario from plain data files in its working folder (CSV, JSON, text),
2. builds the objects and calls the code, faking only what can't run in a test (a database
   catalogue becomes an in-memory one filled from the data file),
3. prints the outcome with a **printer for the domain object**, e.g. a receipt with each line, each
   discount and the total, laid out for a person to read.

For example, the [supermarket receipt](https://github.com/texttest/tutorial_part1_python/tree/with_tests/supermarket_receipt) exercise: `test_rig.py` reads `catalog.csv`, `offers.csv` and `cart.csv`,
asks the real `Teller` to check out, and prints the receipt. Each test is just the CSV files that
differ, and the approved `stdout` is a receipt anyone can check with a calculator. Adding a test
needs no code at all.

Points that matter:
- **The rig stays dumb:** read, call, print. No expected values, no assertions, no branching on the
  scenario. The approved output is the assertion.
- **The printer shows everything about the result,** not just the one number a test was written for,
  so changes nobody thought to check still show up. Keep it beside the rig, in the test folder, so
  changing the production code's own formatting doesn't change what the tests compare. (Or, if the
  printout *is* the product, use the production printer and accept that its changes show up too.)
- **Make the data format easy to write by hand,** with names a domain expert would use
  (`TEN_PERCENT_DISCOUNT`, `KILO`), so new scenarios can come from people who don't read the code.
- **Point the rig at the code** through the environment, e.g. `PYTHONPATH:${TEXTTEST_ROOT}/../src` in
  `environment.<app>`, rather than copying the code or installing it.

## Compare everything the run produces

- stdout, stderr and the exit code are compared automatically. Usage messages, warnings on stderr and
  a non-zero exit for bad input are behaviour too: a test with no arguments is often worth having.
- **Files the program writes:** collate them, through a printer if they're binary (below). A file
  edited in place (search and replace) is collated after the run; TextTest only collates files the
  run created or changed, so a run that should leave it alone gets no result file for it, and a
  stray edit shows up as a new one.
- **Changes to a folder:** `create_catalogues:true` gives `catalogue.<app>`, TextTest's list of files
  created, edited or deleted in the sandbox. It shows the new file's name *and* that nothing else
  changed. A collate script can't do this: TextTest collates files, not folders.
- **Keep stderr meaningful.** If a tool the program calls is chatty (banners, statistics), make the
  program quieter (e.g. ffmpeg `-loglevel warning`) rather than filtering all of stderr, so real
  warnings still show and fail the test. A known warning that stays gets approved and noted in the
  scenarios file. Progress messages a program prints to stderr on purpose ("adding file
  logs/app1/errors.log") are useful: they show what it did, so keep them.
- **Interactive programs:** answer their prompts through `stdin.<app>`, one answer per line, and make
  a test for each answer that matters (yes, no, nothing). The prompt itself is in stdout, so the test
  also checks what the user was asked. If the program calls another tool (e.g. `diff`) to show the
  user something, that tool's output is part of the result too, and must exist on every machine that
  runs the tests.

## Printers for binary output

A printer is a collate script that prints a file (archive, database, image, video...) as text a diff
can show. (A test rig's printer for domain objects, above, follows the same rules.)

- **It prints the file and knows nothing about the test.** No options, expected values, reference
  files or verdicts. A script that checks particular things chosen for one test is a set of
  assertions: it misses what it wasn't told about. It should also run by hand on any file.
- **It never reads the approved results** (or any other expected output) to decide what to print.
  The printout must depend only on the file. A printer that kept the approved character when a value
  was "close enough" made the tests pass everywhere, and was rejected as backwards: it can no longer
  notice a change. When "close enough" is right for *numbers*, print the numbers and let TextTest
  compare them with `floating_point_tolerance` / `relative_float_tolerance` (texttest-commandline,
  "Filtering output that changes between runs"): it knows both sides, and a change beyond the
  tolerance still fails.
- **Look for one the project already has**: a debug dump, an `inspect` or `list` command, a small
  helper like a `read_dump.py` that lists an archive's members. Reusing it also means the printout
  matches what developers already look at.
- **Render it so a person can read it and a diff can show changes.** Examples:
  - an archive: one line per member with its path and size, in a stable order;
  - a database: each table's rows, sorted, one per line;
  - a structured file (JSON, XML): pretty-printed with sorted keys;
  - an image: its size and format, and a character thumbnail, each cell the nearest of a few named
    colours, with a legend;
  - a video: see **texttest-video-editing** (streams, timelines of picture change and loudness,
    thumbnails).
- **Leave out what depends on the machine, not the program.** File permissions, owners and
  modification times inside an archive depend on the umask and platform: a tar listing showed mode
  `438` for members archived on Windows and `436` on macOS, and the sample solution filtered it with
  `43\d`, which only works by luck. If the program doesn't set those values on purpose, don't print
  them (or filter the whole field).
- **The user approves the first printout after looking at the real file** (opening the image,
  watching the video). From then on the printout is what notices a change.
- **Make missing data an error, not zero.** An empty sample can look like a match.

## Filtering run-dependent text, aka Scrubbing or Scrubbers

`[run_dependent_text]` filters apply when comparing; the raw output is what's saved. Filter only
what genuinely varies, and comment each filter with an example of what it hides, from each platform.

- **Run to run:** sandbox paths, times (a timestamp at the start of every log line), file
  modification times, process ids, temporary names. Keep the label and replace only the value
  (`process_id=<pid>`), so the line still checks that the program reported it.
- **Machine to machine:** path separators; memory addresses (`0000024431190880` on Windows,
  `0x7fc48ef06800` on macOS, so `(0x)?[0-9a-fA-F]+`); lines repeated once per CPU thread (drop them:
  a filter without `{REPLACE}` deletes the line).
- **Tool version to version:** a warning only some versions print (drop the line); a measured value
  that differs in its last digit.
- **Hide the value, keep what's derived from it.** When a measured colour differed by one step
  (`#39A146` vs `#39A145`), the filter replaced the hex value but kept the distance from the key
  colour that's computed from it, so the check still means something.
- If output varies because the program is genuinely non-deterministic, fix the program instead.
- **Filter narrowly.** `(running at ).*` hides everything after the date, including anything the
  program later adds to that line. Match the value's shape (`\d\d[A-Z][a-z]{2}\d\d:\d\d:\d\d`) when
  it's easy to.
- **Check the filter in the filtered text, not the pass.** A test approved on the same machine passes
  even if a filter doesn't work; read `framework_tmp/<stem>.<app>cmp` in a kept sandbox (see
  texttest-commandline).
- **A new filter for a failing test can be checked without re-running it:** reconnect to the kept
  run with `-reconnect <run folder> -reconnfull` ("Recompute Status" in the GUI), and TextTest
  compares the old raw output again with the new filters. See texttest-running-tests ("Scrubbing an
  insignificant change"), which also says to ask the user before scrubbing.

## Passing on several platforms

Results approved on one platform will fail somewhere else at first. Sort each difference:
- **Environment** (paths, addresses, CPU counts): filter. The most common one is the path separator
  just after the sandbox path, which `{INTERNAL writedir}` doesn't cover: a tutorial's sample
  solutions approved on Windows passed on macOS in every suite except the one that printed
  `<sandbox>\fish.txt`, until `\\{REPLACE /}` was added. Platform-specific settings such as
  interpreter paths go in a per-OS config (texttest-versions, "One suite on several platforms").
- **Tool version** (e.g. two ffmpeg versions printing different warnings and pixel values one or two
  levels apart): filter, or make the printer coarser. Note the versions the test data was made with.
- **A real difference in behaviour:** that's a bug, or something to discuss with the user.

**Find which side the difference comes from.** Print a checked-in output made on the other platform
here: differences there come from the printer's own tools, the rest from the program. Re-run that
comparison after changing the printer: the target is no difference at all.

Give the project **one build-and-test command** that works everywhere (texttest-commandline, "One
command to build and test"). Then a new clone on any platform is one command away from a test run.

## Reading a set of failures

Before opening any one diff, look at the summary: **which** tests failed and **in which files**. The
pattern usually says what kind of change it is.

| What the summary shows | What it usually means |
|---|---|
| `new results in exitcode, differences in stderr,stdout` | The program crashed. Read stderr (the traceback) first; stdout is just cut short. One percent-discount test did this after a division by zero went in. |
| Every test fails, all in `stdout` | One change that touches all output: a new banner or header line, a changed layout, a renamed label. Read one diff, check a few others are the same change, then decide once for all of them. |
| Only the tests for one feature fail (all the `five_for_y_*` tests) | A change in that feature's logic or wording. Read whether it's a new label (`BONUS: 5 for 6.99`) or new numbers. |
| Tests across several features fail, but not all | A shared calculation changed (totals with discounts added the wrong way round failed every test that had a discount, and none without). Compare the failing set with the passing set to find what they share. |
| Fewer tests fail than you'd expect from the change | The suite doesn't cover it. Add a test before approving anything. |

Then decide, test by test or group by group: is the new output **right** (approve), **wrong** (it's a
bug: fix the code, don't approve; if it can't be fixed now, see "Known bugs" below), or **not for you to decide** (a changed label, a new banner: ask the
user)? A pure formatting change and a real bug can look the same in the summary; only reading the diff
tells them apart.

## Approving

The user's approval policy, how to approve from the console, and what never to approve are in
**texttest-running-tests**. In short: read every new result before approving, and if something
is surprising, tell the user rather than approving it.

## Known bugs: a test that fails for a reason you already know

When a test shows a bug that won't be fixed straight away, **don't approve the wrong output**. Then
the bug becomes the specification: a reader takes it for intended behaviour, and the fix later
shows up as a failure. Instead, keep the expected results **right**, let the test fail, and tell
TextTest why it fails with a `knownbugs.<app>` file. TextTest then reports the test as "known bugs"
with your short description instead of a plain failure, and **a known bug doesn't fail the run**
(exit code 0, like success). When the bug is fixed, the test simply passes. Ask the user before
deciding which behaviour is right; a spec, API documentation or the user can say.

Example from [texttest/restful-booker](https://github.com/texttest/restful-booker/tree/with_texttests),
a deliberately buggy API. A search with an invalid date crashes with a 500, while the API's OpenAPI
spec documents a 400. The test `search_bookings_invalid_date` has the documented 400 in its
`httpmocks.rb`, an empty `stderr.rb`, and `knownbugs.rb` next to them:
```
[Invalid date in search crashes the server]
search_string:RangeError: Invalid time value
search_file:stderr
ignore_other_errors:1
brief_description:invalid date gives 500, not 400
full_description:GET /booking with a checkin or checkout that isn't a date crashes in routes/index.js ...
```
and the run reports:
```
S: Restful Booker test-case search_bookings_invalid_date had known bugs (invalid date gives 500, not 400) on ... : differences in httpmocks,stderr
```

How it works (TextTest 4.5, `texttestlib/default/knownbugs`):
- **The file is INI-style.** Each `[section]` is one bug; the section name is free text (the GUI
  writes `[Reported by <user> at <time>]`). Put it in the test's folder, or in a suite's folder to
  cover every test below it. TextTest reads every `knownbugs.<app>` from the test up to the root.
- **Make it in the GUI**: select the failed test (or a suite), "Enter Failure Information". The dialog
  appends a section to the file. Or write it by hand, as above.
- **`search_string`** is a regular expression (`use_regexp:0` for plain text), matched line by line
  against the **new, unfiltered** file named by `search_file` (a file stem such as `stderr`, or
  `brief_text` / `free_text` for the result summary or the whole difference report). Use `\n` in it
  for several lines.
- **It's only checked when the test fails, and that file differs.** `trigger_on_success:1` checks it
  even when the file compares as equal.
- **If another file differs too, the bug doesn't trigger** unless `ignore_other_errors:1`. A crash
  usually changes more than one file (here `httpmocks` and `stderr`), so set it, and keep the
  `knownbugs` file in the test's own folder so it can't hide other tests' failures.
- **Other options**: `trigger_on_absence:1` (the bug is that some text is *missing*),
  `trigger_on_identical:1`, `internal_error:1` (report as "internal error", which does fail the run:
  use it for problems in the test environment, not the program), `execution_hosts` (only on some
  machines), and `rerun_count` (rerun the test that many times when it triggers, for flaky
  failures). If it still triggers after the last rerun, the test is reported as an **internal
  error**, unless `allow_all_reruns_fail:1` makes it a known bug instead. `rerun_only:1` uses the
  entry only to trigger reruns, without reporting a known bug.
- **Link to a bug tracker** instead of a description: `bug_system:` one of `github`, `jira`,
  `bugzilla`, `trac`, `azdevops`, plus `bug_id:`, and the tracker's address in the config entry
  `bug_system_location`. TextTest then shows the bug's title and status, and reports a bug that is
  closed in the tracker as an internal error, since the fix should have made the test pass.

Points to watch:
- **The expected result for a known bug is written by hand** (nobody has seen the program produce
  it). Base it on the spec or what the user says, keep it close to what the program produces for
  similar cases, and expect to adjust details (a message's wording) once the fix exists.
- **Search for what identifies the bug**, not just "something changed": the exception message, the
  wrong status line. Too wide a pattern turns new, different failures into "known bugs".
- **Behaviour approved before anyone noticed it was wrong** (in restful-booker, `DELETE /booking/2`
  answering `201 Created`) can be moved to a known bug the same way: put the right result in the
  expected file and add a `knownbugs` entry. Ask the user first.
