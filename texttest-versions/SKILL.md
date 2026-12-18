---
name: texttest-versions
description: Run one TextTest suite in several variants - versions (config.<app>.<version>, -v), base versions that inherit settings, versions TextTest adds by itself (the operating system via home_operating_system, rectraffic), results and test data specific to a version, approving into the right version, running several versions at once (extra_version, -v a,b), and checkouts (TEXTTEST_CHECKOUT, -c). Use when a suite has files with an extra suffix (stdout.<app>.posix, config.<app>.mssql, data.txt.fast), when a suite must pass on Windows, macOS and Linux, when the same tests should run against a second implementation, database or build configuration, when approving on one OS changed another OS's results, or when a .posix/.nt file seems to be ignored. Builds on texttest-commandline.
---

# Versions, platforms and checkouts in TextTest

A **version** is a name. Running with `-v <name>` makes TextTest look, for every file it reads, for
`<file>.<app>.<name>` as well as `<file>.<app>`. That's how one suite runs the same tests against a
second program, database, build or platform, and keeps only the differences.

A **checkout** is different: it's *where the program is*, and every checkout is expected to give the
same results (yours, a colleague's, last night's build). See "Checkouts" below.

Config files, filters and approving in general are in **texttest-commandline** and
**texttest-running-tests**. Unless marked otherwise, what follows was checked with TextTest 4.5 on
macOS, on a small suite made for the purpose.

## How version files are read

| File kind | With `-v fast` |
|---|---|
| `config.<app>.fast`, `environment.<app>.fast` (dictionaries) | read **as well as** `config.<app>`: its entries override or add to the general ones |
| `testsuite.<app>.fast` (a list) | used **instead of** `testsuite.<app>` |
| results (`stdout.<app>.fast`) and `stdin.<app>.fast` | used **instead of** the plain file, where one exists |
| `options.<app>.fast` | read **as well as** `options.<app>`, at every level, the version's last: a flag in both takes the version's value, the rest are kept. Start the file with `{CLEAR}` to replace the options instead (from the source) |
| test data (`copy_test_path:data.txt` finds `data.txt.fast`) | the version's copy instead of the plain one, copied into the sandbox under the plain name |

Files are ordered by version before level, and later ones win, so a suite-level
`environment.<app>.fast` beats a test-level `environment.<app>`.

**`base_version:slow`** in `config.<app>.fast` means `-v fast` also reads every `.slow` file (checked:
`environment.<app>.slow` was applied). Use it to share settings between related versions.

## Running versions

- `-v fast`: one version.
- `-v fast.mssql`: **both at once**, combined (aggregated). The order means nothing: `-v a.b` is the
  same as `-v b.a`. When their settings conflict, which wins is undefined unless
  `[version_priority]` gives numbers (lower wins; the default is 99).
- `-v ,fast`: the default **and** `fast`, one after the other (like `-a app1,app2`). The run prints a
  line per test per version: `VV test-case t1 ...` and `VV.fast test-case t1 ...`.
- `extra_version:fast` in `config.<app>` adds `fast` to every run, so a plain run does `-v ,fast`.
  `[batch_extra_version]` does the same only for a batch session (texttest-ci).
- `-cp 3` runs each test three times: it's shorthand for `-v ,copy_1,copy_2`.

The kept run folder is named after the versions given: `<app>.fast.<date><time>.<pid>`.

## Adding a version

Writing a version's `config.<app>.<version>` doesn't finish it. It has no approved results until
someone runs it and approves what only it produces. Until then, plain runs keep passing, so nothing
shows that the version was never checked. spring-petclinic's `mariadb` version was added without
any approved results, and nobody noticed until the user ran it. When you add a version:

1. **Run it**, the whole suite (`-v <version>`), and read what it produces. Files only the version
   writes (e.g. the rows a database version dumps) fail as `new results`. Everything it shares with
   the default should pass.
2. **Approve those files into the version** (`Approve Version <version>`), not with plain `a`.
   A file only the version writes, saved as the default, makes every run without the version fail
   with `missing results`. If the user approves results themselves (texttest-running-tests,
   "Approving"), give them the command and say which choice to pick in the prompt. Leave
   committing the files to them.
3. **If you can't run it here** (no server, wrong OS), say plainly that the version is untested.
4. **Until its results are approved and committed**, list the version under "Anything still open"
   in every report (texttest-running-tests, "What to tell the user").

To make it hard to forget, suggest `extra_version:<version>` in `config.<app>`, so that every plain
run includes it. Don't do this when the version needs something not everyone has, like a database
server.

## Versions TextTest adds by itself

Some versions are **implied**: TextTest adds them as base versions without a `-v`.

- **The operating system.** With `home_operating_system:nt` in `config.<app>` (the results were
  approved on Windows), a run on macOS or Linux adds `posix`; with `home_operating_system:posix`, a
  run on Windows adds `nt` (the names are Python's `os.name`). So `config.<app>.posix`,
  `environment.<app>.posix`, `stdout.<app>.posix` and any `.posix` test data are used on
  macOS/Linux, and nothing changes on Windows. This is not in the 4.5 docs (it's in
  `default/__init__.py`), and it's the only way `.posix`/`.nt` files are read without `-v`.
  - **A `.posix` file that seems ignored** almost always means `home_operating_system` is missing or
    set to the OS you're on. And **don't remove the setting from a suite that has `.posix` or `.nt`
    files**: they stop loading.
  - **It doesn't change path separators** in the output: results approved on Windows that print
    `<sandbox>\fish.txt` still fail on macOS with it set. That needs a filter (texttest-commandline,
    "Filtering output that changes between runs").
  - On the other OS it also passes files with no `run_dependent_text` through an empty filter,
    presumably to normalise line endings (from the source).
- **`-rectraffic 1`** adds `rectraffic` (texttest-setup-capturemock); `-rectraffic 2` and `3` don't.
  Recording a GUI use case adds `recusecase`.

Implied versions don't appear in the run folder name or in the `VV test-case` lines, but they do
appear in the approval prompt (below).

## Approving into the right version

When a version is in play, the console prompt offers every combination:
```
View details(v), Approve Version fast.posix.slow(1), Approve Version fast.posix(2), ...,
Approve Version fast(4), ..., Approve(a) or continue(any other key)?
```
- **`a` saves the results as the default**, shared by every version, **even when you ran with `-v`**.
- **The number** saves them for that version only (`4` saved `stdout.<app>.fast`). Only the files
  that differ from what that version would otherwise use are saved.
- Pick the **narrowest version the difference really belongs to**: `fast` for a difference caused
  by `-v fast`, `posix` for one caused by the platform.

**The platform trap.** In a suite with `home_operating_system:nt`, a test that fails on macOS offers
`Approve Version posix(1), Approve(a)`. Plain `a` **overwrites the Windows-approved results with the
macOS output** (checked: the shared `stdout` got the macOS text). Then it fails on Windows. Before
approving on a non-home OS:
1. If the difference is the environment (paths, line endings), filter it (texttest-design, "Passing on
   several platforms"); don't approve at all.
2. If the program really behaves differently on this OS, approve the `posix` (or `nt`) version.
3. Approve the default only when the change is real on every platform, and say that you did.

A file one version doesn't produce at all is approved as a placeholder ("Auto-generated by TextTest
to simulate missing file for this version...").

## One suite on several platforms

1. Approve on one platform (the one the team uses most) and set `home_operating_system` to it.
2. Run on the other. Sort each difference (texttest-design, "Passing on several platforms"): filters
   for paths and separators, `floating_point_tolerance` for numbers that differ in the last digits.
3. Put platform-specific **settings** in `config.<app>.posix` / `.nt`: interpreter and tool paths
   (`venv/Scripts/python.exe` vs `venv/bin/python`), `.exe` suffixes. BeeFriendly and
   newsletter-microservices do this (texttest-webgui, texttest-microservices).
4. Approve platform-specific **results** only for real differences in behaviour, as above.
5. Run on both platforms before calling it done. On CI, a job per OS (texttest-ci).

## Keeping versioned results tidy

Versioned results are easy to create and hard to notice afterwards: a `stdout.<app>.fast` identical
to `stdout.<app>` does nothing but has to be maintained. Compare each versioned file with the file
it overrides, and delete the ones that are identical (then rerun the version to check). The 4.5
script for this, `-s comparetest.PrintObsoleteVersions`, crashed with a `FileNotFoundError` on a
small suite here. That's a TextTest bug: it expects a filtered copy of every versioned result file,
but one is written only when the file has filters (or the OS isn't `home_operating_system`). So
don't rely on it until that's fixed.

## Checkouts

`TEXTTEST_CHECKOUT` is the folder the program under test comes from, so a config can say
`executable:${TEXTTEST_CHECKOUT}/build/bin/app` and work for anyone's clone. It's set from:
- `-c <path>` on the command line (an absolute path is used as is; a relative one is a short name
  looked up in `checkout_location`; several, comma-separated, run the tests against each, like
  versions);
- otherwise `default_checkout` and `[checkout_location]` in the config (`checkout_location` maps short
  names to candidate paths, and the first that exists wins);
- otherwise the current folder.

Most small projects don't need this: `${TEXTTEST_ROOT}/../...` paths relative to the suite work
for every clone. Use checkouts when the suite lives apart from the code, or to run the same tests
against two builds (`-c ~/src/main,~/src/feature`). From the 4.5 docs; not tried here.
