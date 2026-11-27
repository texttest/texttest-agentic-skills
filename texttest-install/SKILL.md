---
name: texttest-install
description: Install TextTest (texttest.org) and CaptureMock on a machine - Windows, macOS or Linux - and check that both work, before any tests exist. Use when setting up a new machine or collaborator for TextTest, when `texttest`/`texttestc` isn't found, or when a test fails with "Test requires CaptureMock to be installed, but the capturemock module could not be found". For writing tests once it's installed, use another texttest skill.
---

# Install TextTest and CaptureMock

**TextTest** (https://texttest.org) runs a program and compares its output with approved versions.
**CaptureMock** works with it to record what the program does with the outside world (other commands,
HTTP, Python modules) and replay it, so tests run fast and offline. Both are installed once per
machine, outside any project, and then work for every project on that machine.

TextTest has to be able to `import capturemock`. That's the part that's easy to get wrong, and how it's
done depends on how TextTest was installed:

| How TextTest is installed | How it finds CaptureMock |
|---|---|
| Windows installer (a frozen build with its own Python) | The `capturemock_path` setting in your personal config, pointing at a folder that holds the `capturemock` package |
| `pip` / `pipx` (any platform) | Install `capturemock` into the **same** Python environment as `texttest` |

Your personal config is the file `config` in the `.texttest` folder in your home folder
(`~/.texttest/config`, on Windows `%USERPROFILE%\.texttest\config`). It holds `key:value` lines and
applies to every TextTest project. Create it if it doesn't exist.

Before changing anything, check what's already there: `where texttest texttestc` (Windows) or
`which texttest texttestc`, `python -m pip show capturemock`, and the personal config file. A machine
may already have an older setup, such as a CaptureMock git checkout. Ask before replacing it.

## Windows

1. **TextTest:** download the Windows installer (`.msi`) from
   https://sourceforge.net/projects/texttest/files/ and run it. It installs TextTest with everything it
   needs (its own Python, GTK for the GUI, the Meld diff tool), e.g. in `C:\TextTest`, and adds that
   folder to PATH. It doesn't touch any Python you already have. In a **new** terminal, check:
   ```
   where texttest texttestc
   ```
   `texttest` is the GUI, `texttestc` the console version (for scripts and agents).

2. **CaptureMock:** the installer doesn't include it. Install it into an ordinary Python 3.9 or later
   (e.g. from https://www.python.org/downloads/), the one `python` runs in a new terminal:
   ```
   python -m pip install --user --upgrade capturemock
   python -m pip show capturemock
   ```
   Note the folder on the `Location:` line, e.g.
   `C:\Users\<you>\AppData\Roaming\Python\Python314\site-packages`.

3. **Tell TextTest where it is:** add a line to your personal config with that folder, using forward
   slashes:
   ```
   capturemock_path:C:/Users/<you>/AppData/Roaming/Python/Python314/site-packages
   ```
   It's the folder that *contains* the `capturemock` package, not the package itself. A git checkout of
   CaptureMock also works: point it at the checkout's top folder.

To upgrade later, rerun the `pip install --upgrade` command. The path only changes when you move to a
new Python version (e.g. `Python314` to `Python315`). Then update `capturemock_path`.

## macOS and Linux

Install both into one Python environment. With uv (*verified* on macOS), which keeps them
separate from everything else and puts the commands in `~/.local/bin`:
```
uv tool install texttest --with capturemock
```
or with pipx:
```
pipx install texttest
pipx inject texttest capturemock
```
or with plain pip, in your user site or a virtual environment:
```
python3 -m pip install --user texttest capturemock
```
This gives the `texttest` and `texttestc` commands (`python3 -m texttestlib` also works). Don't set
`capturemock_path`: TextTest imports CaptureMock from its own environment.

**The GUI** needs GTK 3 and PyGObject, which pip can't install by itself. Get them from the system's
package manager (e.g. `python3-gi` and the GTK 3 / GtkSourceView introspection packages on
Debian/Ubuntu, `pygobject3` and `gtk+3` from Homebrew on macOS). With pipx, use
`pipx install --system-site-packages texttest` so it can see them. The console version, `texttestc`,
needs none of this, and is all an agent uses. For viewing differences, install a diff tool such as
Meld, or set `diff_program` / `view_program` in your personal config.

**Without installing:** `uvx --from texttest --with capturemock texttestc -d tests -a <app> -con`
downloads and runs the console version in a cached environment (*verified* on macOS). Handy in a
project's build-and-test script, as a fallback when `texttestc` isn't found.

**The personal config applies in console mode too:** with `diff_program:meld` set, answering `v` at a
`texttestc -con` prompt opens Meld in a window as well as printing the diff (*verified*). A stale
`capturemock_path` there, pointing at a folder that no longer exists, did no harm with a pip-style
install (*verified*), but remove it to avoid confusion.

The pip route is also possible on Windows (`python -m texttestlib`), but the GUI's GTK dependencies are
much harder to get there. Use the installer instead.

## Check it works

This needs no project. It makes a tiny test suite in a temporary folder that runs a Python script.
One test prints a greeting. The other runs `git --version` through CaptureMock. (If the machine has no
git, use any other command that's on PATH. On Windows, read the warning under Problems first.)

1. **Make the suite** in an empty temporary folder, e.g. `texttest-check`, with these files. In
   `config.check`, use `python3` instead of `python` if that's what runs Python on the machine.

   `config.check`:
   ```
   full_name:TextTest install check
   filename_convention_scheme:standard
   import_config_file:capturemock_config
   interpreter:python
   executable:${TEXTTEST_ROOT}/hello.py
   ```
   `testsuite.check` (one test name per line):
   ```
   hello
   mocked
   ```
   `capturemockrc.check` (keep it in the suite's top folder: in a test folder it was ignored):
   ```
   [command line]
   intercepts = git
   ```
   `mocked/options.check`:
   ```
   --git
   ```
   An empty `hello/` folder, and `hello.py`:
   ```python
   import subprocess
   import sys

   if len(sys.argv) > 1 and sys.argv[1] == "--git":
       version = subprocess.run(["git", "--version"], capture_output=True, text=True, check=True).stdout.strip()
       print("Found", version)
   else:
       print("Hello from TextTest")
   ```

2. **Record and approve.** Run this from outside the folder, and always pass `-d`:
   ```
   texttestc -d texttest-check -a check -con -rectraffic 1
   ```
   Both tests report `FAILED ... new results`, because there's nothing approved yet. Answer `a` to
   approve each one. (When recording, the prompt also offers `Approve Version rectraffic(1)`. That's
   not the plain approve: use `a`.) Then check:
   - `hello/stdout.check` says `Hello from TextTest`. This means **TextTest works**.
   - `mocked/externalmocks.check` exists and holds the call and its answer, as below. This means
     **CaptureMock works**:
     ```
     <-CMD:git --version
     ->OUT:git version 2.53.0
     ```
     If it's missing, CaptureMock didn't intercept the command (see Problems).

3. **Prove the replay is real.** In `mocked/externalmocks.check`, change the `->OUT:` line to
   `->OUT:git version FROM-THE-RECORDING`, and run without `-rectraffic`:
   ```
   texttestc -d texttest-check -a check -con
   ```
   `mocked` should fail, with stdout now saying `Found git version FROM-THE-RECORDING`: the answer came
   from the recording, not from git. Answer `q` (don't approve), put the line back, run again, and both
   tests succeed. Then delete the folder.

## Problems

- **"Test requires CaptureMock to be installed, but the capturemock module could not be found"**:
  with the Windows installer, `capturemock_path` is missing or wrong. Check that
  `<capturemock_path>/capturemock/__init__.py` exists. With pip/pipx, capturemock went into a different
  Python from texttest: run `pipx inject texttest capturemock`, or pip-install it with the same
  `python` that `texttest` runs.
- **No `externalmocks.<app>` file is written:** check that `capturemockrc.<app>` is in the suite's top
  folder and that the config has `import_config_file:capturemock_config`. **On Windows, CaptureMock
  can't intercept programs in `C:\Windows\System32`** (e.g. `hostname`, `where`, `curl`). It
  intercepts by putting a stand-in `<command>.exe` first on PATH, but Windows looks in System32 before
  PATH when it starts a program. Programs installed elsewhere (git, ffmpeg, ...) are fine.
- **`pip show capturemock` lists it, but `python -I -c "import capturemock"` fails:** `--user` installs
  go into the user site-packages, which `-I` (isolated mode) ignores. That's normal and doesn't affect
  TextTest.
- **Warnings like `Could not parse config line ... (see .../config.py)`:** you left out `-d`. Without
  it, TextTest treats every `config.*` file nearby (`config.py`, `config.toml`, ...) as an application.
- **`texttest` isn't found** after running the Windows installer: open a new terminal so it picks up the
  new PATH.

## Verified so far

- **Windows** (Windows Server 2025, TextTest installer, CaptureMock 2.11.0 from pip into Python 3.14):
  every step above, including the System32 limitation (intercepting `hostname` recorded nothing).
  Replay also works with a project's `.venv` activated, and with the intercepted program removed from
  PATH.
- **macOS** (Apple Silicon, macOS 14, no pipx but uv installed): `uv tool install texttest --with
  capturemock` installed TextTest 4.5.0 and CaptureMock 2.11.0 together and put `texttest`/`texttestc`
  in `~/.local/bin`. `texttestc` needed no GTK, and the `uvx` form worked too. A project's tests
  approved on Windows ran, including CaptureMock replays of Python calls recorded on Windows. The
  install check above wasn't run step by step. Results that differed between the platforms (memory
  addresses, ffmpeg versions) are covered in the texttest-design skill.
- **Linux:** written from the TextTest and CaptureMock documentation, not tried yet. Whoever first
  sets one up, update this section with what worked.
