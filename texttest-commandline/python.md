# TextTest with Python programs

Part of the **texttest-commandline** skill: read its SKILL.md first. Worked example:
[texttest/tutorial_part1_python](https://github.com/texttest/tutorial_part1_python/tree/with_tests) (`with_tests`
branch), where every program is a Python script.

## Starting the program

**A plain script needs no `interpreter`.** Point `executable` at the `.py` file and TextTest runs it
with `python` (`py -3` on Windows); the script doesn't need its executable bit:
```
executable:${TEXTTEST_ROOT}/minesweeper.py
```
Leaving it unset helps on Windows, where `py -3` is the launcher that's reliably there. It doesn't
help on macOS/Linux: the guess there is plain `python`, so it fails on a machine with only `python3`
on PATH, exactly as `interpreter:python` (the tutorial's `hello_world` and `log_dump`) does. For a
suite that must run everywhere, give a venv's interpreter, with the POSIX path in
`config.<app>.posix` (texttest-versions, "Versions TextTest adds by itself", on `home_operating_system`), or run through uv (below).

**A project with dependencies: run it through uv.**
```
executable:${TEXTTEST_ROOT}/../src/mypkg/cli.py
interpreter:uv run --quiet --project ${TEXTTEST_ROOT}/..
```
Running a module that ends in `if __name__ == "__main__": main()` through `uv run --project` works the
same on Windows, macOS and Linux. It doesn't depend on `.venv/Scripts` vs `.venv/bin`, and the virtual
environment doesn't need activating. TextTest itself can then run as `uvx --from texttest texttestc
...`, with nothing installed beforehand (see texttest-install).

Without uv, point `interpreter` at the venv's Python; that path differs between Windows
(`venv/Scripts/python.exe`) and macOS/Linux (`venv/bin/python`), so the suite needs a version or
per-platform config for it.

Python needs no build step, so the code TextTest runs is always the code in the checkout.

## Tests beside the source: the module path

When the suite is in `test/` and the code in `src/`, let the program or rig find the modules with an
`environment.<app>` in the root suite:
```
PYTHONPATH:${TEXTTEST_ROOT}/../src
```
With uv and an installed project (`uv sync` installs it in editable mode when `pyproject.toml` has a
build system), this isn't needed.

## Test rigs

A rig is a Python script that imports the code under test. From the tutorial's
[`supermarket_receipt/test/test_rig.py`](https://github.com/texttest/tutorial_part1_python/tree/with_tests/supermarket_receipt):
```python
def main(args):
    catalog = read_catalog(Path("catalog.csv"))       # each reader returns "empty" if the file is missing
    teller = Teller(catalog)
    read_offers(Path("offers.csv"), teller)
    basket = read_basket(Path("cart.csv"), catalog)
    receipt = teller.checks_out_articles_from(basket)
    print(ReceiptPrinter().print_receipt(receipt))

if __name__ == "__main__":
    main(sys.argv[1:])
```
with `executable:${TEXTTEST_ROOT}/test_rig.py` and the `PYTHONPATH` above. Paths are relative,
because the working folder is the sandbox.

A rig can also call a Python program **in-process** rather than as a separate command: import it and
call its entry point with arguments the rig chooses (texttest-database does this to hand the program
a private database). That also lets an expected exception become part of stdout:
```python
try:
    run(args)
except ConflictException as e:
    print(f"ConflictException: {e}")
```

## Printers (collate scripts)

A printer is a Python script given the collated file as its last argument. Name the interpreter in
the command; with project dependencies, run it through uv like the program:
```
[collate_script]
dump:python ${TEXTTEST_ROOT}/read_dump.py
# or, if it needs the project's packages:
dump:uv run --quiet --project ${TEXTTEST_ROOT}/.. python ${TEXTTEST_ROOT}/read_dump.py
[end]
```

## One script to build and test

A `build_and_test.py` at the repo root, using only Python's standard library so it works in a fresh
clone even with TextTest not installed:
1. check the tools the tests need are on PATH (`uv`, and e.g. `ffmpeg`), with a clear message if not;
2. `uv sync` (creates `.venv` in a new clone, installs dev dependencies such as CaptureMock);
3. run `texttestc -d <repo>/tests -a <app> -con` plus any arguments it was given, with
   `stdin=subprocess.DEVNULL`, using `shutil.which("texttestc")` or else `uvx --from texttest
   texttestc`;
4. exit with TextTest's exit code, except exit non-zero if the output says "Rejected Application"
   (on stderr, so capture both streams).

Build every path from the script's own location (`Path(__file__).resolve().parent`).

## Python-specific output to watch

- **Tracebacks** show file paths (filter with `{INTERNAL writedir}` and the `\\` filter when they're
  in the sandbox; paths into the checkout or site-packages differ per machine too) and line numbers,
  which change with unrelated edits. An expected error is better printed as a one-line message by the
  program than as a traceback.
- **`logging`** writes to stderr by default, with a timestamp if the format has `%(asctime)s`; see
  the timestamp filter in SKILL.md.
- **Text encoding on Windows**: printing non-ASCII characters to a pipe can fail with
  `UnicodeEncodeError` under an older Python or a legacy code page; `PYTHONIOENCODING:utf-8` (or
  `PYTHONUTF8:1`) in `environment.<app>` fixes it.
