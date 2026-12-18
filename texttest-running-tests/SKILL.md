---
name: texttest-running-tests
description: Run a project's TextTest (texttest.org) tests as an agent - finding the suite and the right command, choosing which tests to run, reading the results and diffs, sorting failures into right, wrong and not-yours-to-decide, approving only within the user's policy, and reporting to the user, including results left unapproved or uncommitted and versions nobody has run. Also what TextTest does when nothing ran ("Rejected Application", exit 0), parallel runs and tests that clash, and hanging tests (kill_timeout). Use whenever you run texttest, check that a change didn't break the approval tests, investigate failed TextTest tests, are asked to approve results, write a script or build task that runs texttestc, or when tests pass alone but fail in a full run. For designing new tests, see texttest-design.
---

# Running TextTest tests and reporting the results

Run TextTest so it never needs a person at the keyboard. Choose the tests that answer the question
you have. Read what changed before judging it, and tell the user what you found. Leave the decisions
that belong to the user with them: approving results decides what the tests check from then on.

This skill covers running tests that already exist. The
reasoning behind a good test, filters and printers is in **texttest-design**.

## Documentation

TextTest 4.5 docs: https://texttest.sourceforge.net/. Page URLs look like
`https://texttest.sourceforge.net/index.php@page=documentation_4_5&n=<page>.html`. Pages for running:
- `guide_to_texttest_ui`: the three interfaces, console mode, `-o` and `-n`
- `static_gui`: every test selection option and its command-line flag
- `options_default`: a table of every command-line option
- `running_texttest_unattended`: batch mode, exit codes, `-reconnect`
- `automatic_failure_interpretation`: known bugs

The `command_line` and `running_texttest_interactively` pages return 404. Where the docs are
silent, the source (`texttestlib/default/__init__.py`, `default/console.py`) is the reference. It
is installed with TextTest, e.g. under `C:\TextTest\lib\texttestlib` or in the Python
`site-packages`.

## Before the first run

- **Find the suite.** Look for `config.<app>` and `testsuite.<app>` files. The extension is the
  application name (`-a`), and the folder that holds the root `config.<app>` is the root suite
  (`-d`). A repository can hold more than one suite.
- **Read the project's instructions first:** `AGENTS.md`, `CLAUDE.md`, the tests' `README.md`, and a
  scenarios file. They often give the exact command, how long a test takes, what has to be installed
  (MongoDB, .NET, ffmpeg) and the approval policy. 
- **Look for a project script** that sets up the environment and runs TextTest:
  `start_texttest.bat`, `run_texttests.bat`, `build_and_test.py`, `npm run test:integration`.
  These scripts create the test rig's virtual environment and install its requirements. Use one if it
  passes on its arguments, but read it first (see "Project scripts" below).
- **Find out the approval policy** (see "Approving"). If you can't find one, ask before you approve
  anything.
- **Look for unfinished work before you start.** Approving and committing results is often left to
  the user, and work that's left over doesn't show in a passing run. Check two things:
  - `git status --short <root>`: **untracked or modified files in test folders** (`stdout.<app>`,
    `db_*.<app>.<version>`, `*mocks`) are results someone approved but nobody committed. Files
    under `.gitignore` won't show; that's fine.
  - **Every version the suite has** (`config.<app>.*` files, `extra_version`,
    `[batch_extra_version]`). Look for results that only that version writes, as
    `<file>.<app>.<version>` in the test folders. Suppose a version changes what the program
    writes (a database version that dumps rows, say) and has no such files anywhere. Then it
    has probably never been run and approved. spring-petclinic's `mariadb` version stayed that way
    until the user happened to run it.

  Tell the user what you found in a line or two before you start. They may have forgotten, and your
  own results will get mixed up with theirs. Don't approve or commit those files yourself.
- **If `texttestc` isn't found,** see texttest-install. `uvx --from texttest --with capturemock
  texttestc ...` runs it without installing anything.

## Never open a window, never wait at a prompt

`texttest` and `texttestc` are the same program. On Windows `texttestc.exe` only adds a console. If
you don't name an interface, **both start the static GUI**, because the `default_interface` setting
defaults to `static_gui`. The GUI window interrupts the user, and the agent waits until someone
closes it. So:

- **Always pass `-con` (console) or `-b <session>` (batch).** Never pass `-g` or `-gx`, and don't run
  `texttest` without one of these options, not even "to see what happens".
- **Always give it stdin that ends.** In console mode TextTest asks about each failed test:
  `View details(v), Approve(a) or continue(any other key)?`. If stdin stays open (e.g. piping its
  output into `tail` or `head`), it waits forever. In Git Bash use `< /dev/null`, which answers
  "continue" to every prompt. In `cmd` use `< NUL`. In PowerShell, run it through the Bash tool, or
  through `cmd /c "texttestc ... < NUL"` (or pipe `$null` into it: checked in Windows PowerShell 5.1, where it went past two failing
  tests' prompts and exited with 1).
  The same goes for any script or build tool that runs `texttestc` for you: it must give it empty
  stdin.
- **Don't answer `v` to see a diff.** It also opens the `diff_program` from the user's personal
  config (e.g. Meld) in a window. It also cuts the diff off after 30 lines (`lines_of_text_difference`).
  Read the diff from the kept sandbox instead (see "Reading the differences").
- **Other options that open something on the user's screen:** `-rectraffic 1` with an HTTP test rig
  opens Swagger UI in a browser and waits for a person to click (texttest-mock-http). A Selenium rig
  may run a visible browser when `USECASE_REPLAY_DELAY` is set (texttest-webgui). Recording is the user's job unless they ask
  you to do it.

## The command

```
texttestc -d <root suite folder> -a <app> -con -keeptmp < /dev/null
```

- **`-d` is the root suite folder** (the one holding the root `config.<app>`). Without `-d`, TextTest
  uses `TEXTTEST_HOME` if it's set (the install instructions suggest setting it), and only otherwise
  the current folder; it searches that folder and its immediate sub-folders for any `config.*`, and
  tries to load each one as an application. Pass `-d` so neither matters.
- **`-a <app>`** is needed when the folder holds more than one application, and does no harm when it
  doesn't.
- **Always pass `-keeptmp`.** It keeps each test's sandbox, in
  `$TEXTTEST_PERSONAL_CONFIG/tmp` (by default `~/.texttest/tmp`, or wherever `TEXTTEST_TMP` points),
  in a run folder `<app>[.<version>].<date><time>.<pid>/`. Without it, the sandbox is deleted at the end, even
  for failed tests. Then a test that failed once and passes on the next run (a flaky test, a
  first build, a service that was slow to start) leaves you not knowing why it failed, and that's
  worse than having spare files around. The kept runs also make "Recompute Status" possible (see
  "Scrubbing an insignificant change"). **Leave the run folders there** when you've finished. The
  user can clear `~/.texttest/tmp` whenever it gets big.
- **`-zen`** colours the output. Leave it off: the colour codes clutter what you read.
- **Long runs:** a suite that starts services, databases or browsers takes seconds per test. Run it
  in the background and wait for it to finish. Don't poll and don't kill it early: a killed run leaves
  servers running and sandboxes behind.

### Console mode or batch mode

Two ways to run without a person:

| | `-con < /dev/null` | `-b <session>` |
|---|---|---|
| Prompts | one per failed test, answered "continue" by the empty stdin | none |
| Output | one line per test as it finishes | the same, plus a summary at the end: `Tests that did not succeed:` and a count line such as `Tests Run: 12, Failures: 2` |
| Side effects | none | whatever the project configured for batch sessions |

**Use console mode by default.** It works on every project and has no side effects. For the
summary of a long run, collect the `FAILED` lines yourself. Batch mode is an alternative when a
summary at the end would help. **Check `config.<app>` for `batch_` settings before using it.** `batch_recipients` sends email,
and `batch_result_repository` / `historical_report_location` write a report. These settings are
keyed by session name, and the `default` key applies to every session. Use a session name the
project doesn't use, e.g. `-b agent`, and use batch mode only if nothing is set under `default`.
Pass `-keeptmp` here too: batch mode keeps the run it's doing even without it, but it deletes the
earlier runs' folders, which may be the ones you need.
(This comes from the 4.5 source, `console.TextDisplayResponder`. The summary hasn't been checked
on a real run yet.)

### Project scripts

A project script is the right way in when it sets up what the tests need, but check how it runs
TextTest:
- A script like `integration_tests/run_texttests.bat` that runs `texttestc.exe -con @args` is good: extra
  arguments such as `-t` are passed on. Give it stdin.
- `newsletter-microservices/start_texttest.bat` and `BeeFriendly/start_texttest.bat` run plain
  `texttestc.exe` with no `-con`, which opens the GUI. Don't run these. Do their setup steps yourself
  (create `venv`, `pip install -r requirements.txt`), then run `texttestc ... -con` directly.
- Scripts that `pause` when a step fails wait for a key press. Stdin that ends (`< NUL`) handles that.

### Options a suite adds

A suite's config module can add its own options. The newsletter microservices suite adds one per
service (`-users`, `-newsletter`, `-greeting`), and **the command line doesn't fill in their
defaults**: `texttestc -a news -con` alone starts no services and passes every test in about a second
(texttest-microservices). Read the project's instructions for such options, and give every one you
need. To find them, look for `config_module` in the config file and read the module's
`addToOptionGroups` (texttest-config-module).

## Choosing which tests to run

Run the **whole suite** before you report that a change is finished, and before you approve anything.
Approving after a partial run hides what the change did to the rest. While you're working on one
area, run just the tests for it, to get answers faster.

**The whole suite means every version, too**, not only the one a plain run uses: e.g. `-v ,mariadb`
runs the default and then `mariadb`. A version nobody runs can't fail, so its results stay wrong or
missing without anyone noticing. If a version can't run here (no database server, wrong OS), say so
in the report. Don't just leave it out.

Selection options (TextTest runs only the tests that match **all** of them):
- **`-t <text>`**: test names containing the text. It is a regular expression, so `-t '^Add'` or
  `-t 'five_for_y'` work. Commas separate alternatives: `-t GetCoins,InsertCoin`.
  **It matches anywhere in the name**, so `-t add_owner` also selects `add_owner_with_errors`.
  To pick exactly one test, anchor it: `-t '^add_owner$'`, or several: `-t '^(add_owner|find_owner)$'`.
  An extra test isn't just slower: a CaptureMock test that has no recording yet starts recording
  when selected, and may wait for a person to make requests (texttest-mock-http). Check the
  `Submitting ... test-case` lines for what was really selected.
- **`-ts <text>`**: the test's path from the root contains the text, e.g. `-ts publish` for every test
  in the `publish` suite. `-ts publish -t publish_advert` picks one test in one suite.
- **`-grep <regex>`**, with **`-grepfile <stem>`**: tests that have a file containing the text, e.g.
  every test whose `options` mention `--dry-run`. `-grepfile` takes a glob; `*` searches every file.
- **`-desc <text>`**: tests whose description (the comment above them in `testsuite.<app>`) matches.
- **`-f <file>`**: the tests listed in a filter file, saved from the GUI with "Save Selection"
  (by default in `filter_files/` next to the config). `-finverse`, `-funion` and `-fintersect` combine
  filter files.
- **`-r <time>`**: by approved run time, for suites that store `performance.<app>`
  (texttest-performance).
- **`-bx <session>`**: the tests a batch session would run (its `batch_filter_file`,
  `batch_timelimit`, `batch_extra_version`), without batch mode; e.g. to reproduce what CI ran
  (texttest-ci).

Other options worth knowing:
- **`-l`** (one test at a time) and **`-stop`** (stop at the first failure): see "Tests run in
  parallel".
- **`kill_timeout:<seconds>`** in the config kills a test after that much wall-clock time. The
  default, 0, never does, so a program that hangs (waits for input, a server that never answers)
  holds the run forever. A killed test is reported as `... were terminated before completion
  (TIMEOUT)`, counted as `Incomplete` in a batch summary, and fails the run (exit 1). Suggest it to
  the user for suites with servers or networks, set a few times longer than the slowest test.
- **`-c <folder>`** sets the checkout, `$TEXTTEST_CHECKOUT`, for configs that find the program
  through it (`executable:${TEXTTEST_CHECKOUT}/build/...`), so one suite can test another clone.
- **`-vanilla`** ignores the personal config (`~/.texttest/config`) and the site config, e.g. to
  check a failure isn't caused by someone's local settings; `-vanilla personal` or `-vanilla site`
  ignores just one. Careful on Windows: the personal config is where
  `capturemock_path` usually is (texttest-install), so CaptureMock tests may then fail for that
  reason alone.
- **`-v <version>`**: run a version (`config.<app>.<version>`), e.g. `-v mssql` to run the database
  tests against SQL Server, or `-v sh` for the shell version of petstore. It never means "print
  TextTest's version": there's no such option. `texttestc -v` on its own is a run with no version
  and no `-con`, so like plain `texttestc` it opens the GUI and waits, printing nothing. An agent's
  shell just sees a command that never returns.
- **`-cp <n>`**: run each selected test n times. Use it to check whether a failure is flaky.

## Check that the tests you meant actually ran

A selection that matches nothing, or a `testsuite.<app>` that names only missing folders, prints
`Rejected Application ... no tests matching the selection criteria found` and **exits 0**, as if
everything passed. That line is on **stderr**. Other rejections (a config error, an absolute
`executable` that doesn't exist) print a `Rejected Application ...` line too, but exit 1.

- **When you run the tests:** count the `succeeded` / `FAILED` lines, and compare the time taken
  with what the suite normally takes. A "pass" in one second for a suite that starts services means
  nothing ran.
- **In a script, build task or CI step that runs TextTest:** capture both streams (`2>&1`) and fail
  when the output contains `Rejected Application`, as well as when TextTest's exit code isn't 0.
  Checking stdout alone never sees the line. In batch mode, failing when there's **no** `Tests Run:`
  line also works: when nothing runs there's no summary at all.

## Tests run in parallel

On a multi-core machine TextTest runs tests **in parallel by default**, one per core, on "local
queues". So tests that share anything fixed (a port, a file outside the sandbox, a database, the
services behind a GUI) can get in each other's way. **A test that passes alone but fails in a full
run** usually has this problem, and `-l` (one at a time) confirms it. A different core count or
speed only changes which tests happen to overlap, which is why it often shows first on another
machine or on CI.

- Fix the sharing: free ports for each test, files in the sandbox, a private database per test.
- Or limit the parallelism: `queue_system_max_capacity:<n>` in the config runs at most n tests at
  once (from the source), and `-l` runs one at a time. Slower; also useful to read the output of one
  test at a time.
- **`-stop`** cancels the rest of the run after the first failure, but **only with `-l`**: by default
  the tests are all submitted at once, so `-stop` alone stops nothing (checked on macOS).

## Reading the results

Each test prints one line when it finishes, in the order they finish. When the tests run in parallel
(above), TextTest first prints a `Q: Submitting ...` line per test, and prefixes each result with
`S:`. A run of the VendingMachineService suite:
```
Using local queues for Application Vending Machine
Q: Submitting Vending Machine test-case GetCoins to default local queue
...
S: Vending Machine test-case Display succeeded on EC2AMAZ-R97I74H
S: Vending Machine test-case GetCoins FAILED on EC2AMAZ-R97I74H : differences in stderr
View details(v), Approve(a) or continue(any other key)?
S: Restful Booker test-case search_bookings_invalid_date had known bugs (invalid date gives 500, not 400) on ... : differences in httpmocks,stderr
```
(The last line is from restful-booker, for comparison.)

What the results mean:

| Result | Meaning |
|---|---|
| `succeeded` | Every file compared equal, after the filters. |
| `FAILED ... differences in <files>` | Those files differ from the approved ones. |
| `FAILED ... new results in <files>` | The run produced files that have no approved version yet. For a new test that's expected. For an old one, it is new output, e.g. `exitcode` after a crash, or a file the run shouldn't have written. |
| `FAILED ... missing results for <files>` | An approved file that this run didn't produce. Often the program stopped early, a collated file was never written, or (for `externalmocks` / `pythonmocks` / `httpmocks`) CaptureMock wasn't active. **Never approve this without knowing why: approving deletes the approved file, e.g. a recording.** |
| `had known bugs (<description>)` | A `knownbugs.<app>` entry matched. It doesn't fail the run. Report it separately (texttest-design: "Known bugs"). |
| `had internal errors` | A known-bug entry marked `internal_error`, or a bug closed in the tracker that still triggers. It fails the run. |
| `killed`, `TIMEOUT` | Stopped by `kill_timeout` or by hand. Often a test rig waiting for something that never came (an HTTP rig recording, a service that didn't start). |
| `unrunnable` / `not compared` | TextTest couldn't run it, e.g. the executable or interpreter is missing. That's a problem with the environment, not a result. |

**Exit codes:** 0 when everything succeeded or had known bugs; 1 when any test failed; 2 when the
only failures are performance or memory figures (texttest-performance). A config error (`-d` that
doesn't exist, no `config.<app>`) exits 1 with the message on stderr. And, as above, "no tests
selected" exits 0.

## Reading the differences

Each run kept with `-keeptmp` has a folder for each test's sandbox:
`~/.texttest/tmp/<app>.<timestamp>/<app>/<suite path>/<test>/`. Your run is the newest folder for
the app; the `tmp` folder may also hold earlier runs, yours or the user's.

- **The new raw results** are `<stem>.<app>` in the sandbox. The approved ones are in the test's folder
  in the checkout.
- **The filtered text TextTest actually compared** is in the sandbox's `framework_tmp/`:
  `<stem>.<app>origcmp` (the approved file, filtered) and `<stem>.<app>cmp` (the new file, filtered).
  Diff these two to see exactly what failed: `diff framework_tmp/stdout.ytorigcmp framework_tmp/stdout.ytcmp`.
  For a file with no filters, diff the approved file against the new one directly.
- **Supporting evidence** the tests don't compare is also there: the rig's own logs (`fixture.log`
  in the microservices suite, a service's `_log`), a collate script's errors
  (`framework_tmp/<stem>.collate_errs`), the saved `.html` pages of a web test, and the database
  state.
- **The diff for many tests at once:** loop over the failed tests' sandboxes in a short script, and
  group identical diffs, the way the GUI's "Group 1, Group 2" view does. One shared cause then shows
  up as one group.
- **Don't delete the run folders.** They're the evidence for the failures you report, and the user
  may want to look at them, or reconnect to them, later.

## Interpreting failures

Start from the summary: **which** tests failed and **in which files**, before opening any one diff.
The pattern is usually the first clue. The table of common patterns is in texttest-design ("Reading a
set of failures"). In short:
- `new results in exitcode` with `differences in stderr` means a crash: read stderr first.
- Every test failing in the same file usually means one change touched all the output.
- Only the tests for one feature failing points to that feature.
- Fewer failures than the change should cause means the suite doesn't cover the change.

Then sort each failure, or each group of identical diffs, into one of these:
1. **Your change, and the new output is right:** the change was meant to do this, e.g. a new column
   you just added. A candidate for approval (see "Approving").
2. **Your change, and the new output is wrong:** a bug. Fix the code and run again. Don't approve.
3. **Not caused by the program:** the environment changed. Usual signs:
   - a path, port, timestamp or memory address that isn't filtered. Add a filter (texttest-design);
     don't approve a machine-specific value.
   - a tool version: a new `dotnet run` message on stderr, a changed ffmpeg warning, thumbnail cells
     one step apart.
   - a missing dependency: MongoDB, ffmpeg or `dotnet` not found, a Python that can't import
     CaptureMock. Fix the setup; don't approve the error.
   - a different platform: results approved on Windows that fail on macOS by a path separator.
4. **A change nobody cares about:** the program behaves differently in a way that doesn't matter.
   Some examples: a log line carries a count of retries or a duration, a debug message's wording
   changed, two independent lines swapped places, or an id or version number appears in passing.
   For example, VendingMachineService's GetCoins test once failed on one new stderr line from
   `dotnet run`, printed only when the tests' builds overlap:
   `MSBuild server unavailable: ... Falling back to an in-process build.`
   This is common with **new tests**, which haven't yet met all the ways their output varies. The
   fix is a scrubber, not an approval: approving would only make the test fail again the next time
   the value changes. **Ask the user whether to scrub it** (see "Scrubbing an insignificant change").
5. **Not yours to decide:** a changed label, wording, a new banner, behaviour the spec doesn't settle.
   Ask the user.
6. **Flaky:** the result changes between runs of the same code. Re-run the test with `-cp 5` to
   check. A web or service test that fails at random usually waits for time rather than for a result
   (texttest-webgui). Report it; don't approve whichever version happened last.

**A failure that was there before your change** is still worth reporting, but say so. To check, run
the same tests on the unchanged code (e.g. `git stash`, run, `git stash pop`), if the user is happy
for you to do that.

**A test that passes isn't proof by itself.** A partial run, a test that never reached the code
(BadUser in the newsletter suite), or a filter that hides too much can all pass. When a change
should have failed a test and didn't, say so: the suite may need a new test.

## Scrubbing an insignificant change

When a difference is something nobody cares about (kind 4 above), or an unfiltered path, port or
timestamp (kind 3), the fix is a new `[run_dependent_text]` filter (a scrubber), not new approved
results. How to write one is in texttest-commandline ("Filtering output that changes between runs")
and texttest-design ("Filtering run-dependent text").

1. **Ask the user first.** A scrubber stops the tests from checking that text, from now on, in every
   test it applies to. Show the lines that differ, the filter you'd add, and an example of what it
   turns them into, e.g.:
   ```
   +MSBuild server unavailable: could not connect to the server within the timeout window; ...
   stderr:^MSBuild server unavailable        (no {REPLACE}: drops the line)
   ```
   or
   ```
   -starting VendingMachine on url http://127.0.0.1:64419 attaching to db mongodb://localhost:64411
   +starting VendingMachine on url http://127.0.0.1:49557 attaching to db mongodb://localhost:49546
   stdout:(127\.0\.0\.1|localhost):\d+{REPLACE \1:<port>}
   ```
   Ask whether the value matters at all. If a line carries a retry count and a time, perhaps the
   count matters but the time doesn't, and then only the time should be scrubbed.
2. **Make it as narrow as the change.** Replace the value and keep the label, so the line still checks
   that the program reported it. Put the filter in the suite whose tests need it, or in the root
   config if it applies everywhere. Use the stem of the file that differs, and `*` only when the same
   text appears in several files. Add a comment with an example of what it hides.
3. **Recompute the status without running the tests again.** If the failing run was kept
   (`-keeptmp`), reconnect to it with `-reconnfull`. TextTest then reloads that run's raw results and
   compares them again with the **current** filters, without running the program:
   ```
   texttestc -d <root> -a <app> -con -reconnect ~/.texttest/tmp/<app>.<timestamp>.<pid> -reconnfull -keeptmp < /dev/null
   ```
   This is the console version of the GUI's "Recompute Status". It checks the filter against exactly
   the output that failed, and it's quick: about 1 second for the VendingMachineService suite, which
   takes about 28 seconds to run. It prints, for each test:
   ```
     Reconnecting to Vending Machine test-case GetCoins (recomputing)
     Comparing differences for Vending Machine test-case GetCoins - SUCCESS! (on httpmocks.machine,stderr.machine,stdout.machine)
   ```
   or the usual `... FAILED on <host> : differences in stdout` line. Exit codes are as for a normal
   run.
   - **Without `-reconnfull`,** TextTest only shows the saved result again (`Reconnecting to ...
     GetCoins (state failure)`), whatever the config now says.
   - **Give `-reconnect` the run folder** (`~/.texttest/tmp/machine.01Dec142630.2856`), not the
     test's folder.
   - **With `-keeptmp`, each recompute makes a new run folder** with the filtered files in it. Without
     it, you only get the verdicts. The original run folder isn't changed, so you can recompute
     against it again after each change to the filter.
4. **Check that the filter did what you meant.** The tests whose only difference was the scrubbed text
   should now report `succeeded`, and any other differences should still be there. Read
   `framework_tmp/<stem>.<app>cmp` and `...origcmp` in the new kept run: the value is replaced on
   both sides, and nothing else on the line or in the file has gone. A filter that matches too much
   also passes, so don't rely on the pass alone.
5. **No approval is needed** for a difference that is now filtered out. TextTest saves the raw output
   and filters both sides when it compares, so the approved file can keep its old value. Then run the
   whole suite once normally, to see the filter doesn't hide anything in other tests.
Recomputing also works the other way. To see what an existing scrubber hides, take it out and
recompute: with VendingMachineService's port filters removed, all four tests failed on
`differences in stdout`, showing the real port numbers, without running anything. **Without
editing the config**, add `-ignorefilters` to the recompute (`-reconnect <run> -reconnfull
-ignorefilters`): every filter is switched off for that comparison only (checked on macOS).

If the run wasn't kept (someone ran it without `-keeptmp`), run the failing tests again after adding
the filter, and check the filtered files the same way. If the difference doesn't come back, you
can't check the filter until it does.

## Approving

Approving copies the new results over the approved ones. From then on they are what the test checks,
so a wrong approval turns a bug into the specification.

- **Follow the user's policy.** Some users approve every change themselves, because these tests are
  their executable specification. Then show the diffs and ask them to approve, in the GUI or with
  `texttestc` themselves. A project's own agent instructions may say to stop and ask the user to approve, and never
  use `-o` or `-n` unless asked. **If there's no stated policy, ask the user before approving
  anything.** Show them what you would approve and why, and wait for them to agree.
- **When you may approve,** read every diff first, and only approve the kind 1 failures above. Kinds 3
  and 4 need a scrubber or a fix to the setup instead.
  Approve a batch of tests only when you have checked that they all have the same diff.
- **How, from the console:**
  - Approving one test by hand: run it with `-keeptmp < /dev/null`, then copy the files you've read from
    the sandbox into the test folder. This is the most controlled way: you choose each file.
  - Through the prompt: `printf 'a\n' | texttestc -d <root> -a <app> -con -keeptmp -t <test>` answers
    "approve" to the first failed test. Select exactly one test this way. With several tests
    failing, the answers go to the tests in the order they finish, which isn't fixed.
  - When recording or running a version, the prompt also offers `Approve Version <v>(1)`, one
    number per version. Plain `a` saves the default results, shared by every version and platform,
    even with `-v`. Pick the version only when the results really are specific to it. **In a suite
    with `home_operating_system`, a run on the other OS offers `Approve Version posix`/`nt`, and
    plain `a` overwrites the home platform's results** (texttest-versions).
  - `ReplaceText` changes the same text in the approved files of many tests at once, e.g. a renamed
    message, without running the program:
    `printf 'a\n' | texttestc -d <root> -a <app> -t <test> -s "default.scripts.ReplaceText old=<regex> new=<text> file=stdout"`.
    It writes edited copies to a sandbox and shows each as a difference to approve; nothing changes
    until it's approved (checked on macOS). Select the tests as for a run. Read the differences
    before approving, as for any approval. `-s default.scripts.CountTest` just counts the selected
    tests.
  - `a+` saves the exact new value of a performance figure; `a` saves the average of the old and new
    values (texttest-performance).
  - `-o` approves **every** failed test without asking, and `-n` also re-saves the tests that passed
    (to refresh the raw text behind the filters). Don't use them unless the user explicitly asks.
- **Don't approve** `missing results` without knowing why, a crash, an unfiltered machine-specific
  value, or anything you couldn't explain.
- **Run again after approving:** everything you approved should now pass. Then run the whole suite.
- **Show the user the approved changes:** run `git status --short` on the test folders as well as
  `git diff`. **New result files are untracked**, so `git diff` doesn't show them, and they are
  exactly the ones that get forgotten. List the files that aren't committed yet. Leave committing
  to the user unless they've asked you to do it.

## What to tell the user

Keep the report short. Lead with the outcome, then give enough detail for the user to agree or
disagree without re-running anything:

1. **The command and the scope:** what you ran (whole suite, or which selection and why), how many
   tests ran, how long it took, and the kept run folder for any failures. Say if you ran only part
   of the suite.
2. **The counts:** passed, failed, known bugs, and anything killed or unrunnable.
3. **Each failure, or each group with the same diff:** the test names, which files differ, what
   changed in a sentence ("every receipt now has a `BONUS:` line"), and your verdict: right, bug,
   environment, insignificant (with the scrubber you propose), flaky, or theirs to decide. Quote a few lines of the diff when the wording matters.
   Don't paste whole diffs.
4. **What you did about it:** fixed the code, added a filter, approved (which tests and files), or
   nothing yet.
5. **What needs the user:** decisions to make, tests to approve themselves (with the command, e.g.
   `texttest -d tests -a yt` for the GUI), setup they need to do.
6. **Anything suspicious about a pass:** a run that was too quick, or a selection that may have
   matched less than intended. Also mention a test with a `knownbugs` file that now reports
   `succeeded`: the bug may be fixed, and the entry can go.
7. **Anything still open:** results approved but not committed (the files, from `git status`), and
   any test or version you added whose results nobody has approved yet. Give the command that runs
   and approves it, e.g. `texttest -d src/test/texttest -a gui -v mariadb`. Repeat this at the end
   of every piece of work until it's done. If it's only mentioned once in the middle of a long
   session, it's easy to miss.

Say plainly when something wasn't run or wasn't checked, e.g. "the SQL Server version (`-v mssql`)
wasn't run: SQL Server isn't installed here".
