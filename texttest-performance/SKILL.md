---
name: texttest-performance
description: Measure and check performance and resource usage with TextTest - CPU time measured by TextTest itself, numbers the program reports (memory, load times, counts) extracted from its output into their own result files, tolerances and minimums so the tests pass reliably but still notice a real change, which machines measure, approving averages, and showing the figures over time in the batch HTML report. Use when a project wants TextTest to notice that a program got slower or used more memory, has config settings starting with performance_ or a performance.<app> / memory.<app> file, when performance results fail randomly, or when setting up batch runs and historical_report_resources. Builds on texttest-commandline (config, filters, running and approving).
---

# Performance and resource usage with TextTest

An approval test checks that the output stays the same. Timings and memory are never the same twice,
so TextTest handles them separately: each measured figure goes in its **own result file** (e.g.
`performance.<app>`, `memory.<app>`) holding a single number, and that file is compared **with a
tolerance in percent**, not as text. A test whose only differences are within tolerance passes; one
outside it is reported as e.g. `ran slower` or `used more memory`, a different kind of failure from
a changed output.

This skill is the performance-specific part. Config files, filters, running and approving are in
**texttest-commandline**; designing the tests themselves is in **texttest-design**.

## Worked example

The TextTest performance tutorial,
[texttest/tutorial_performance](https://github.com/texttest/tutorial_performance) (exercise
`cpu_and_memory`; the finished config is on the
[`sample_solution`](https://github.com/texttest/tutorial_performance/tree/sample_solution) branch),
has a small program that burns a varying amount of CPU and prints:

```
Starting a long and memory consuming process...
Wallclock time loading from the database: 16.04 seconds.
329.95 MB of RAM was the peak memory.
End
```

Its complete config, explained in the sections below:

```
executable:${TEXTTEST_ROOT}/cpu_and_memory.py
filename_convention_scheme:standard

# The varying numbers are filtered out of stdout: they are checked in their own files instead
[run_dependent_text]
stdout:Wallclock time{WORD -2}{REPLACE <time>}
stdout:peak memory{WORD 1}{REPLACE <memory>}
[end]

# Measure CPU time for all tests, on whatever machine we run on
performance_test_machine:any

# Ignore performance of tests that take less than 1 second (i.e. "Second")
[performance_test_minimum]
cputime:1

# How much each measurement may vary before the test fails
[performance_variation_%]
cputime:15
memory:10
dbload:20

# Extract the memory and database load figures from the program's output
[performance_logfile_extractor]
memory:(.*) MB of RAM was the peak memory
dbload:Wallclock time loading from the database:

# Batch mode: where to store results of runs with "-b continuous", and where to write the HTML report
[batch_result_repository]
continuous:$TEXTTEST_HOME/batch_results/repo

[historical_report_location]
continuous:$TEXTTEST_HOME/batch_results/html

# Show these performance measurements on extra rows in the HTML report
[historical_report_resources]
continuous:performance
continuous:memory
continuous:dbload
```

With it, each test gets three extra approved files:

```
performance.cpumem   CPU time   :       2.8 sec. on Emilys-MBP
                     Real time  :       2.8 sec.
memory.cpumem        Max Memory  :      329.95 MB
dbload.cpumem        Total Dbload  :      16.0 seconds on Emilys-MBP
```

Those tolerances passed 25 runs in a row on one machine.

## Documentation

The docs page is `measuring_system_resource_usage`:
https://texttest.sourceforge.net/index.php@page=documentation_4_5&n=measuring_system_resource_usage.html
. Batch runs and the HTML report are on `running_texttest_unattended`, and every setting is listed on
`configfile_default` (same URL pattern; see texttest-commandline).

## How the settings are keyed

Every `performance_*` setting is a dictionary keyed by **the measured figure**:
- `cputime` for TextTest's own CPU measurement (its file is `performance.<app>`),
- otherwise the file stem you chose: `memory`, `dbload`, ...
- `default` for all of them. A value written outside a `[section]`, like
  `performance_test_machine:any`, sets `default`.

**Any stem containing `mem` is treated as memory**: the largest value found is kept, the unit is
`MB`, and it is measured on every machine by default. Every other stem is treated as a time: all
values found are **added up**, the unit is `seconds`, and it is only measured on the machines in
`performance_test_machine`. So name a memory figure `memory` or `peak_mem`, and a time anything
without `mem` in it. Change the unit with `[performance_unit]` (e.g. `rows:rows` for a count).

## CPU time measured by TextTest

```
performance_test_machine:any
```

turns it on: TextTest runs the program under `time -p -o framework_tmp/unixperf` and writes
`performance.<app>` with the **user CPU time**, rounded to 0.1 s, plus the real (wall clock) time
on a second line. Only the first line's number is compared. What to know:
- **System time isn't counted** unless `cputime_include_system_time:1`. A program that mostly waits
  (disk, network, sleeping) uses little CPU, and its real time isn't checked at all. Have it report
  the wall-clock time of what matters and extract that instead (next section).
- **It measures the whole command**, interpreter included: a Python program that does nothing still
  measured 0.1-0.2 s. An `interpreter` like `uv run` adds its own start-up time too.
- **It needs a Unix `time`** that takes `-p -o`. macOS's `/usr/bin/time` works. On Windows there's
  none unless one is on PATH (not tried).
- The hostname in the file is for people. It isn't compared.

## Numbers the program reports

`[performance_logfile_extractor]` maps a stem to a regular expression searched for in each line of
stdout:

```
[performance_logfile_extractor]
memory:(.*) MB of RAM was the peak memory
dbload:Wallclock time loading from the database:
```

- **With a group** in the regex, the first group that parses as a number is the value. This is the
  clearer way: write the whole phrase with `(.*)` or `([\d.]+)` where the number is.
- **Without a group**, the value is the first word after the whitespace that follows the match. Values
  written as `h:mm:ss` are read as seconds too.
- **Every matching line counts:** times are added up (truncated to 0.1), memory takes the largest
  (truncated to 0.01). A program that prints a time per item gets its total checked.
- **No match, no file.** If a test never prints the line, it gets no `dbload.<app>`; if one is
  approved, the test fails with it missing.
- **Another file than stdout:** `[performance_logfile]` names the result file stem(s) to search, e.g.
  `dbload:applog` for a log file collated as `applog` with `[collate_file]` (see
  texttest-commandline).
- **The extractor reads the raw output**, before `[run_dependent_text]`. So filter the number out of
  stdout as well, as in the example: the text is then checked exactly and the number with a
  tolerance, and a varying number doesn't fail stdout.

Have the program print the figure if it doesn't. A line like `Peak memory: 330 MB` from the
program's own measurement (Python's `resource.getrusage`, or `tracemalloc` for Python objects) is
the usual way to check memory, as TextTest doesn't measure memory itself.

## Making the results reliable

Without settings, a figure fails at more than 10% change, for any size of value. Tune two things,
per figure:

**A minimum,** for figures too small to measure well:

```
[performance_test_minimum]
cputime:1
```

A figure is only compared when the approved or the new value is above the minimum (in the figure's
unit: seconds, MB). In the example the test `Second` takes 0.1-0.2 s: rounded to 0.1 s, a change from
0.1 to 0.2 is "100% slower". With the minimum it still writes and approves `performance.cpumem`, it
just never fails on it. Set the minimum per figure: here only `cputime` has one, so `Second`'s memory
and dbload are still checked.

**A tolerance,** `[performance_variation_%]`, as small as still passes reliably:
1. Run the suite many times (e.g. 10-25) and look at the spread of each figure. Measure, don't
   guess. Look at the worst test, not the typical one: the smallest values vary most in percent.
2. Approve values from the **middle** of the spread (approve the average, below). A value approved at
   one end of the range needs twice the tolerance. In the example the approved values are the middle
   of each range, and the largest change from there is about 7% for CPU time (2.8-3.0 s around
   2.9), 10% for memory (`Second`: 51-61 MB around 56) and 14% for load time (`First`: 14-18 s
   around 16), hence 15%, 10% and 20%.
3. Set each tolerance a little above the spread, then repeat runs until they pass every time
   (`for i in $(seq 25); do texttestc -a <app> -d . -con < /dev/null || echo FAIL; done`).
   1000% always passes and notices nothing.

**How change is counted:** by default the percentage is *normalised* (symmetric):
(larger - smaller) / smaller. So 2.0 s to 1.0 s is "100% faster", as 1.0 s to 2.0 s is "100%
slower". `use_normalised_percentage_change:false` gives the usual (new - old) / old.

Other settings (per figure): `performance_ignore_improvements:true` passes anything that got faster
or smaller; `performance_variation_serious_%` highlights big changes more strongly in the HTML report.

## Which machines measure

Timings only mean something on the machine they were approved on. `performance_test_machine` lists
the hosts (as `hostname` gives them) where figures are measured, or `any`:

```
[performance_test_machine]
cputime:buildserver01
dbload:buildserver01
```

On other machines those figures aren't measured, and a missing `performance.<app>` doesn't fail the
test (tried: with the list set to another host, the tests passed with no `performance.cpumem` or
`dbload.cpumem` written). Memory stems are measured everywhere unless you list machines for them
too. Use `any` when the numbers are steady across machines, or the suite only ever runs on one.

## Approving performance results

A performance difference is approved like any other, with one choice: store the **new value or the
average** of the approved and new values. The average moves the approved value toward the middle of
the spread each time.
- **GUI:** "Approve" stores the exact new value. "Approve As" has a "Store: Average performance /
  Exact performance" option.
- **Console** (`-con`): answering `a` stores the **average**; `a+` stores the exact new value. For
  example, approved 333.00 MB and new 335.09 MB, answered `a`, stored `334.04 MB`.
- Only the files that differed are approved: figures within tolerance keep their approved value.

Read why it changed before approving. A real slowdown is exactly what these tests are for; approve
only when the new figure is expected (a deliberate trade-off, a new machine, more test data).

## Exit codes

`texttestc` exits **2** when the only differences are in performance or memory files, and **1** if
any test failed properly (output differences), whichever is worse. A build script can treat 2 as a
warning, e.g. on shared CI machines where timings are noisy, and 1 as a failure.

## Running only quick or slow tests

`-r` selects tests by their **approved** `performance.<app>`. A plain number means **minutes**
(`-r 1` is up to 60 s); use `mm:ss` for seconds, with `<` / `>`: `-r ">0:01"` ran only the tests
approved above 1 s (`<` and `>` round to whole seconds), `-r "<5:00"` only those under 5 minutes.
Tests with no performance file are always selected.

## Figures over time: the batch HTML report

A batch session runs unattended and stores each run's results; the HTML report then shows a table
of runs by test. Configure it per session name (here `continuous`):

```
[batch_result_repository]
continuous:$TEXTTEST_HOME/batch_results/repo
[historical_report_location]
continuous:$TEXTTEST_HOME/batch_results/html
[historical_report_resources]
continuous:performance
continuous:memory
continuous:dbload
```

Then:

```
texttestc -a cpumem -d . -b continuous -name run1 < /dev/null    # each run, named; repeat
texttestc -a cpumem -d . -b continuous -coll web                 # build the report
```

- `-b <session>` picks the session, `-name` names the run (a column in the report; without it the
  run is named by date). The report goes to `historical_report_location`, starting at `index.html`.
- **`historical_report_resources`** lists the figures shown on extra rows under each test, with
  each run's percentage change, e.g.:
  ```
  First          0.3% larger Emilys-MBP    1% larger Emilys-MBP
   (performance)
   (memory)      0.3% larger               1% larger
   (dbload)      12% slower                11% slower
  ```
  The rows show every change, including those within tolerance or below the minimum (`Second`'s
  CPU row showed "100% faster" while the test passed), so trends are visible before they fail.
- The summary counts performance differences separately (`Tests Run: 3, Performance Differences:
  3`).
- **Add the batch folders to `.gitignore`** (`batch_results`): they're generated.

## Check it really works

- **Run with `-keeptmp`** and look in a test's sandbox: `performance.<app>`, `memory.<app>` etc. should
  be there with sensible numbers, and `framework_tmp/unixperf` holds the raw `time` output. No file
  means the extractor didn't match, or the stem isn't measured on this machine.
- **Prove the tolerance can fail:** temporarily set it to 1% (or 0.1% for memory) and check the
  tests fail with `ran slower` / `used more memory`. Then put it back.
- **Prove the minimum works:** with the tolerance at 1%, the short test should still pass on CPU
  time.
