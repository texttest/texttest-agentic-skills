---
name: texttest-design
description: How to design TextTest (texttest.org) approval tests of command-line programs - what one test is, what it compares, printers (collate scripts) that turn videos, images or other binary output into text, filtering run-dependent text, and keeping results passing on Windows, macOS and Linux and across tool versions. Use when planning, writing or reviewing TextTest tests, when writing or tuning a printer, when approved results fail on another machine, platform or tool version, or when deciding what to filter. For the files and commands use texttest-python-commandline; to install use texttest-install; for recording external programs use texttest-setup-capturemock.
---

# Designing TextTest approval tests

TextTest runs the program the way a user (or an agent) runs it, and compares **everything** that
came out with results a person has read and approved. The approved files are the assertions: what
you approve is what the test checks. Design so that a reader of the test folder can see what the
scenario is, and so that a real change fails the test while a run on another machine doesn't.

The mechanics (layout, config, sandbox, commands) are in **texttest-python-commandline**. This skill
is the reasoning behind them.

## One test is one act

- **A test runs the command once**, with its own data or options. Before adding a test, check its
  `options.<app>` and data differ from every existing test; if not, improve the existing test.
- **Check every aspect of that one run in the same test**, through its stdout, stderr, exit code and
  collated files. Several tests with identical options that only collate or check different things
  were rejected by the user: they repeat the same act.
- **Several runs are several tests.** Don't combine runs in one test with a driver script: tried and
  rejected as confusing (outputs run together, one exit code stands for several runs).
- **A command that works on another command's output gets it as checked-in test data**, not by running
  the earlier command first. Write down next to the data how it was made (exact commands, tool
  versions), so it can be re-made. Changes to the earlier step then can't break this step's tests.
- **Test the happy path and the failures that matter, not every option.** Keep a scenarios file listing
  what's tested, what's planned, and what's deliberately not tested, so nobody re-litigates it.

## Compare everything the run produces

- stdout, stderr and the exit code are compared automatically.
- **Files the program writes:** collate them, through a printer if they're binary (below).
- **Changes to a folder:** `create_catalogues:true` gives `catalogue.<app>`, TextTest's list of files
  created, edited or deleted in the sandbox. It shows the new file's name *and* that nothing else
  changed (*verified*). A collate script can't do this: TextTest collates files, not folders.
- **Keep stderr meaningful.** If a tool the program calls is chatty (banners, statistics), make the
  program quieter (e.g. ffmpeg `-loglevel warning`) rather than filtering all of stderr, so real
  warnings still show and fail the test. A known warning that stays gets approved and noted in the
  scenarios file.

## Printers for binary output

A printer is a collate script that prints a file (video, image, database...) as text a diff can show.

- **It prints the file and knows nothing about the test.** No options, expected values, reference
  files or verdicts. A script that checks particular things chosen for one test is a set of
  assertions: it misses what it wasn't told about. The user rejected exactly that. It should also run
  by hand on any file.
- **It never reads the approved results** (or any other expected output) to decide what to print.
  The printout must depend only on the file. A printer that kept the approved character when a value
  was "close enough" was rejected as backwards, even though it made the tests pass everywhere.
- **Render it so a person can read it and a diff can show changes.** For a video: the streams; a
  timeline, one character per 0.1 s, of how much the picture changes and how loud the sound is (cuts,
  fades, silences); a character thumbnail every second, each cell the nearest of a few named colours,
  with a legend.
- **The user approves the first printout after looking at the real file** (watching the video). From
  then on the printout is what notices a change.
- **Make missing data an error, not zero.** A comparison with an empty frame can look like a match.
- **Name buckets by what they measure.** Colours are colours: "tan", "brown", "sand", not "skin".
  Skin comes in many colours, and the printer can't tell what an object is anyway.

### Coarse on purpose

Any printer that turns a measurement into a character has boundaries: a value sitting right on one
flips with the slightest difference. Another ffmpeg version, platform or encoder setting changes
values by a few levels, so a fine printer fails on every other machine. The user prefers a coarser
printer, with slightly less sensitivity and the occasional re-approval, to anything clever.

Ways to make it coarser (*verified* on a video printer):
- **Average more per character.** Thumbnail cells averaging 2x2 samples (24 across instead of 48)
  took the differences between a Windows and a macOS render from 21 cells to 0.
- **Few, far-apart buckets.** Drop palette colours that sit close to colours the content really has
  (greys and a sand next to a backdrop gradient and a brown jacket were 20-44 levels apart, and caused
  most flips). Keep far-away ones (red, blue): they cost nothing.
- **Coarsen only what flips.** The timelines never differed between platforms, so they kept their full
  detail, measured on the full-size samples; only the thumbnails got coarser.
- **Fewer cells overall is not enough on its own:** the palette change mattered more than the size, and
  at some sizes a cell just happens to land on a boundary. Measure, don't guess.

How to tune it: measure three things for each candidate, in a table, and pick:
1. **Cross-platform differences:** the same input rendered on each platform (or a checked-in output
   from the other platform, rendered there), printed here.
2. **False alarms:** variants that look the same (re-encoded with other quality settings).
3. **Sensitivity:** variants with small real changes (a 2% shift, a slightly different colour, a
   setting changed a little, a timing 0.1 s later). Each should still change some lines.

Write the numbers in the tests' README, so the next person knows how much a failing line means.

TextTest's own tolerance doesn't help here: `floating_point_tolerance` / `relative_float_tolerance`
only compare *numbers*, and apply to every number in that file stem (a length or frame rate too).
Regex filters can't express "close to".

## Filtering run-dependent text

`[run_dependent_text]` filters apply when comparing; the raw output is what's saved. Filter only
what genuinely varies, and comment each filter with an example of what it hides, from each platform.

- **Run to run:** sandbox paths, times, file modification times, temporary names.
- **Machine to machine:** path separators; memory addresses (`0000024431190880` on Windows,
  `0x7fc48ef06800` on macOS, so `(0x)?[0-9a-fA-F]+`); lines repeated once per CPU thread (drop them:
  a filter without `{REPLACE}` deletes the line).
- **Tool version to version:** a warning only some versions print (drop the line); a measured value
  that differs in its last digit.
- **Hide the value, keep what's derived from it.** When a measured colour differed by one step
  (`#39A146` vs `#39A145`), the filter replaced the hex value but kept the distance from the key
  colour that's computed from it, so the check still means something.
- If output varies because the program is genuinely non-deterministic, fix the program instead.

## Passing on several platforms

Results approved on one platform will fail somewhere else at first. Sort each difference:
- **Environment** (paths, addresses, CPU counts): filter.
- **Tool version** (ffmpeg 9.1 vs 9.0.2 printed different warnings and pixel values one or two levels
  apart): filter, or make the printer coarser. Note the versions the test data was made with.
- **A real difference in behaviour:** that's a bug, or something to discuss with the user.

**Find which side the difference comes from.** Print a checked-in output made on the other platform
here: differences there come from the printer's own tools, the rest from the program. Re-run that
comparison after changing the printer: the target is no difference at all.

Give the project **one build-and-test script** that works everywhere, e.g. Python with only the
standard library: sync the environment, run `texttestc` with stdin closed (or it can wait at a prompt
forever), fall back to `uvx --from texttest --with capturemock texttestc` when TextTest isn't
installed, and exit with TextTest's exit code (0 only when all passed). Then a new clone on any
platform is one command away from a test run.

## Approving

- **Check the user's policy** Some users will want to approve every change because human judgement is needed. Do not silently approve changes if they have this policy - ask the user to view the diff and do it themselves.
- **Read every new result before approving.** Approving without reading turns a bug into the expected
  result. If something is surprising, tell the user rather than approving it.
- **After changing a printer or filter, check the diff is only the intended change** before
  approving, e.g. with a short script that applies the expected rename and compares. A legend change
  or a renamed character should be the only difference.
- Expect to re-approve occasionally after a tool upgrade: check the diff is only single cells or
  version-specific lines, then approve.
