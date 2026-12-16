---
name: texttest-ci
description: Run TextTest suites unattended - on a CI server (GitHub Actions, Azure DevOps, Jenkins, GitLab) or a nightly job - with batch mode (-b <session>), exit codes, JUnit/TRX results the CI server can show, keeping the sandboxes as build artifacts, choosing which tests a session runs (batch_filter_file, batch_timelimit, -bx), time limits for hanging tests, parallel runs, and the historical HTML report. Use when adding TextTest to a pipeline, when CI passes although nothing ran or fails with no readable reason, when tests pass locally but fail on CI, or when a config has batch_ settings. For running tests interactively as an agent, see texttest-running-tests.
---

# TextTest on CI and other unattended runs

On CI nobody answers prompts and nobody reads the console unless something fails, so the run must:
not wait for input, fail the build when a test fails (and when nothing ran), and leave enough behind
to see *why* it failed without running it again.

How to run and read results in general is in **texttest-running-tests**; the project's one
build-and-test command is in texttest-commandline ("One command to build and test"). Unless marked
otherwise, what follows was checked with TextTest 4.5 on macOS, using the tutorial's `minesweeper`
suite.

## The command

```
texttestc -d <root suite folder> -a <app> -b ci < /dev/null
```
(`< NUL` in `cmd`; in PowerShell, pipe `$null` or run through `cmd /c`.)

- **`-b <session>`** is batch mode: no prompts, and a summary at the end:
  ```
  Tests that did not succeed:
    Minesweeper test-case Sample FAILED on <host> : differences in stdout

  Tests Run: 4, Failures: 1
  ```
  `-con` with empty stdin also works on CI; batch mode adds the summary, the batch settings below,
  and keeps the run's sandboxes without `-keeptmp`, but deletes earlier ones ("Keep the sandboxes").
- **The session name** (`ci` here) is any word. Every `batch_...` setting is keyed by it, with a
  `default` key that applies to every session, so one config can serve `ci`, `nightly` and so on.
  Check `config.<app>` for existing `batch_` settings first: `batch_recipients` sends email.
- **Exit codes:** 0 when every test passed or failed only on a known bug; 1 when any test failed
  (checked); 2 when the only failures are performance or memory differences (texttest-performance;
  from the docs). A config error (missing executable) also exits 1. **Gate the build on this exit
  code**, not on the JUnit report: a test that fails only on a known bug exits 0 but still gets a
  `<failure>` element in the JUnit file (from the source), so a test-report step set to fail on
  failures would fail a build TextTest passed. Use the report for display.
- **"No tests" passes.** A selection matching nothing, or a `testsuite.<app>` naming only missing
  folders, prints `Rejected Application ... no tests matching the selection criteria found` and exits
  **0**. That line goes to **stderr**, so capture both streams (`2>&1`) and make the CI step also fail
  when the output contains `Rejected Application`. Or fail when the output has **no** `Tests Run:`
  line: when nothing runs there is no summary at all, so checking its count isn't enough.

## Results the CI server can show

```
batch_external_format:junit
batch_external_folder:/absolute/path/to/junit
```
(keyed by session like the other batch settings, e.g. `[batch_external_format]` `ci:junit`; the older
names `batch_junit_format` / `batch_junit_folder` still work.)

- Writes **one XML file per test**, named by the test's path from the root with dots:
  `<folder>/<app>/<suite>.<test>.xml` (just `<test>.xml` for a top-level test), and the `<app>` folder
  gets the version suffix when a version is run (`<app>.fast`; from the source). Without `batch_external_folder`
  it goes inside the run folder, `<TEXTTEST_TMP>/<app>.<date><time>.<pid>/junitreport/<app>/`, whose
  name changes every run, so set the folder.
- A failure carries the diff, which the CI server shows next to the test:
  ```xml
  <testsuite name="Minesweeper.Sample" failures="1" tests="1" time="0" errors="0">
    <testcase name="Sample" time="0" classname="Minesweeper">
      <failure type="differences" message="stdout different">
      <![CDATA[
  ---------- Differences in stdout ----------
  1c1
  < XField #1:
  ---
  > Field #1:
  ]]>
  ```
- **Give an absolute path.** A relative one is relative to the folder TextTest was started in, not the
  suite. Environment variables are expanded (`${GITHUB_WORKSPACE}/junit`), but TextTest's own
  `${TEXTTEST_ROOT}` is **not** (it crashed with `FileNotFoundError: ... '${TEXTTEST_ROOT}/junit_out'`).
- **The parent folder must exist**: TextTest creates the last folder level only, and a missing parent
  ends the run with `FileNotFoundError`. Create it in the CI step first.
- **TextTest never empties it.** On a persistent agent, XML from tests since removed or renamed stays
  there and is reported again. Empty it before the run, or use a fresh workspace.
- `time` is the test's `performance` figure if the suite collects one, else 0.
- Other formats: `trx` for Azure DevOps / Visual Studio, and `jetbrains` (TeamCity); from the source,
  not tried.

## Keep the sandboxes

The JUnit file has the diff of every file that differs, but each is cut at
`lines_of_text_difference` (30) lines, and it holds only diffs, not the files. To see the rest, keep
the sandboxes as a build artifact:
- Set **`TEXTTEST_TMP`** to a folder in the CI workspace (`TEXTTEST_TMP=$GITHUB_WORKSPACE/tt_tmp`), so
  the run folder is somewhere the CI can upload. Batch mode keeps the run it did.
- **Batch mode deletes earlier runs.** Without `-keeptmp`, a batch run also deletes every earlier run
  folder for the same application and version in `TEXTTEST_TMP`, including ones kept with `-keeptmp`
  from the console or the GUI (from the source). So on a persistent agent only the latest run
  survives: upload it in the same job, or pass `-keeptmp` and clean up yourself. And trying `-b`
  locally deletes the sandboxes you were reading.
- Upload it **when the job fails**. It holds each test's raw output, `framework_tmp/` with the
  filtered files compared, collate errors, mocks and databases (texttest-running-tests, "Reading the
  differences").
- Someone can then download it and reconnect: `texttestc -d <root> -a <app> -con -reconnect
  <run folder> -reconnfull` recomputes with their current filters, without running anything.

## Example: GitHub Actions

Not run as written; adapt the build step and the suite path.
```yaml
jobs:
  texttest:
    strategy:
      matrix:
        os: [ubuntu-latest, windows-latest]
    runs-on: ${{ matrix.os }}
    env:
      TEXTTEST_TMP: ${{ github.workspace }}/tt_tmp
      JUNIT_DIR: ${{ github.workspace }}/junit
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12" }
      - run: pip install texttest capturemock
      - run: mkdir -p tt_tmp junit
        shell: bash
      # build the program here
      - name: Run TextTest
        shell: bash
        run: |
          python -m texttestlib -d tests -a myapp -b ci < /dev/null 2>&1 | tee tt_out.txt
          status=${PIPESTATUS[0]}
          if grep -q "Rejected Application" tt_out.txt; then exit 1; fi
          exit $status
      - uses: actions/upload-artifact@v4
        if: failure()
        with: { name: texttest-sandboxes-${{ matrix.os }}, path: tt_tmp }
```
with `[batch_external_format]` `ci:junit` and `[batch_external_folder]` `ci:${JUNIT_DIR}` in the
config, and a test-report action pointed at `junit/**/*.xml`, set only to display the results
(the build's pass or fail comes from the step above; see "Exit codes"). The `2>&1` matters: the
`Rejected Application` line is on stderr, and without it the `grep` never matches (checked on
Windows). If the config sets `batch_result_repository`, also pass `-name ${{ github.run_number }}`
("The historical HTML report"). On Windows runners `python -m
texttestlib` avoids needing the MSI. A suite approved on one OS needs `home_operating_system` and
filters to pass on the other (texttest-versions).

## Choosing what a session runs

All keyed by session (from the 4.5 docs; not tried here):
- `[batch_filter_file]` `nightly:slow_tests`: run only the tests in a filter file (saved from the GUI's
  "Save Selection", in `filter_files/`). Several sessions can each run a slice of the suite.
- `[batch_timelimit]` `ci:2`: only tests whose approved run time is at most 2 minutes (needs
  `performance.<app>` files; texttest-performance). Tests with no `performance` file still run.
- `[batch_extra_version]` `nightly:mssql`: also run a version, e.g. the slower database
  (texttest-versions).
- **`-bx <session>`** applies a session's selection without batch mode, e.g. `texttestc -con -bx
  nightly` to reproduce locally what the nightly job ran.

## Hangs, parallel runs and flaky tests

- **`kill_timeout:<seconds>`** kills a test after that much wall-clock time. It's reported as
  `... were terminated before completion (TIMEOUT)`, counted as `Incomplete` in the summary, exits 1,
  and the JUnit failure says `Test exceeded wallclock time limit of 2.0 seconds` (checked).
  The default, 0, never kills, so one hung test holds the job until the CI's own timeout, which then
  loses the results. Set it a few times longer than the slowest test.
- **Tests run in parallel** by default on a multi-core machine (one per core, on "local queues"). Tests
  that share a fixed port, file or database can clash on any machine; a different core count or
  speed only changes which tests happen to overlap, which is why it often shows first on CI. Fix the
  sharing (free ports, files in the sandbox), or limit the parallelism: `queue_system_max_capacity:<n>`
  in the config runs at most n tests at once (from the source), and `-l` runs one at a time.
- **`-stop`** only works together with `-l` (texttest-running-tests).
- A known-flaky test can be rerun automatically with a known bug and `rerun_count` (texttest-design,
  "Known bugs"). Don't use it to hide a test you haven't diagnosed.

## The historical HTML report

For a nightly job, TextTest can keep every run's results and build a page with a row per test and a
column per run (an example: texttest.org's own self-tests). In the config, keyed by session:
```
[batch_result_repository]
nightly:/shared/texttest/repository
[historical_report_location]
nightly:/shared/texttest/html
```
then, after the test runs, `texttestc -a <app> -d <root> -b nightly -coll web` rebuilds the pages from
the repository. Runs are named by date (one per day, the day starting at 08:00) unless given
`-name <run>`; TextTest appends a build number by itself only on Jenkins, Azure DevOps and GitLab.
**Reusing a name stops the run** ("Cannot run batch tests with run name ..., name has already been
used for a different run"), so on GitHub Actions, or for any job that can run twice a day, pass
`-name` with the CI's run number (from the source). Performance and
memory figures can be added as rows with `historical_report_resources` (texttest-performance). Old
results are deleted automatically unless `-manualarchive` is given. From the 4.5 docs; the
`-coll web` step is described in texttest-performance, the rest not tried here.

## What to check when CI differs from your machine

- **Nothing ran**: `Rejected Application` in the log (above).
- **Missing tools**: the CI image lacks something the tests call (ffmpeg, a database, a browser). The
  build-and-test command should check and say so (texttest-commandline).
- **Paths, separators, line endings** on another OS: texttest-versions, "One suite on several
  platforms".
- **Timing**: a slower machine exposes waits that were too short (services starting, files being
  written). Wait for a condition, not a fixed time.
- **The personal config isn't there**: CI has no `~/.texttest/config`, so a setting that only lives
  there (`capturemock_path`, `diff_program`) doesn't apply. Put what the tests need in the suite's
  config.
