---
name: texttest-spreadsheet
description: Check Excel spreadsheets (.xlsx) that a program writes, in TextTest tests, by printing them as text with xlsx2ascii from the uitext package - every sheet as a grid of cell values, with each cell's style (font, bold, colour, fill, border) marked by asterisks and listed underneath, so a diff shows changed values, layout and formatting. Use when a program under TextTest produces .xlsx reports or exports (openpyxl, pandas to_excel, XlsxWriter, Apache POI, EPPlus, ClosedXML...), when setting up collate_file / collate_script for them, when an xlsx printout crashes, shows formulas instead of numbers, or changes star counts for no visible reason. CSV is text and needs no printer. The general collate mechanics are in texttest-commandline; what a printer should show is in texttest-design; spreadsheets downloaded from a web GUI are texttest-webgui.
---

# Check spreadsheets by printing them as text

A program that writes an `.xlsx` report produces a zip of XML that nobody can diff. **xlsx2ascii**,
from the `uitext` package (the same package as the web GUI printer html2ascii), prints a workbook
as text: each sheet as a grid of values, and the styles used, so a person can approve the first
printout after opening the file in Excel, and any later change shows as a readable diff.

The `[collate_file]` / `[collate_script]` mechanics are in **texttest-commandline**; the rules for
printers (show everything a user would notice, nothing that varies by run) are in **texttest-design**.

There is no worked example project yet. The behaviour below was checked with uitext 1.4.0 and
openpyxl 3.1.5 on workbooks written for the purpose; recheck it when either changes.

## Install

```
pip install uitext openpyxl selenium
```
- **uitext doesn't declare its dependencies.** xlsx2ascii needs `openpyxl`
  (`ModuleNotFoundError: No module named 'openpyxl'` without it), and *every* uitext tool needs
  `selenium`, because `uitext/__init__.py` imports its Selenium helpers
  (`ModuleNotFoundError: No module named 'selenium'`, even for xlsx2ascii).
- Put them in the test venv's requirements, next to the program's own.
- `xlsx2ascii` is a console script: `venv/Scripts/xlsx2ascii.exe` on Windows, `venv/bin/xlsx2ascii`
  elsewhere. Using the wrapper below instead avoids the difference: it runs with the venv's Python.

## Config

The program writes `out/garden_report.xlsx`:

```
# config.<app>
[collate_file]
garden_report:out/garden_report.xlsx

[collate_script]
garden_report:${TEXTTEST_HOME}/venv/Scripts/python.exe ${TEXTTEST_HOME}/tests/print_xlsx.py
```
```
# config.<app>.posix
[collate_script]
garden_report:${TEXTTEST_HOME}/venv/bin/python ${TEXTTEST_HOME}/tests/print_xlsx.py
```

TextTest adds the file's sandbox path as the last argument and stores the printout as
`garden_report.<app>`. Several reports with changing names: `*:out/*.xlsx`, one result file per
workbook. Only files created or changed by the run are collated.

**Use the wrapper, `print_xlsx.py`**, in this skill's folder: copy it into the test suite. It runs
xlsx2ascii with fixes for the problems below that make uitext 1.4.0 crash or print less than it
should. Use bare `xlsx2ascii` only if your workbooks never trigger them, and check again after
upgrading uitext: these are worth reporting to [texttest/uitext](https://github.com/texttest/uitext/issues).

| Problem in xlsx2ascii 1.4.0 | What happens | Wrapper |
|---|---|---|
| A font with no name or colour, a border with an unset side (openpyxl's `Font(bold=True)`, `Border(top=Side(style="thin"))`). A solid fill with no colour is fine | `AttributeError: 'NoneType' object has no attribute 'rgb'` / `'style'`, or `TypeError` on the font name, while printing the style legend | describes the style itself, with `None` checks |
| A gradient fill (`GradientFill`) | `AttributeError: 'GradientFill' object has no attribute 'start_color'` | `fill gradient linear (00FF0000 -> 000000FF)` |
| Theme and indexed colours (what Excel's palette and most templates use) | left out of the legend without a word: a cell changed from one theme colour to another prints the same | `theme 4`, `theme 4 tint -0.25`, `indexed 10`. `indexed 64` (Excel's "automatic", on most borders) is left out, and so is a font colour equal to the workbook's default font colour, even an RGB one bare xlsx2ascii prints |
| A sheet with nothing in it | `ValueError: max() iterable argument is empty` | prints `(empty)` |
| Characters outside the Windows code page (emoji, most non-European scripts) on Windows. `Bärbel` is fine: `ä` is in cp1252 | `UnicodeEncodeError: 'charmap' codec...`: stdout is the Windows code page when TextTest collects it | writes UTF-8 |
| Several files on its command line | prints only the one whose name sorts last | prints each |
| Number formats | not shown: `2.5` formatted `0.00` prints as `2.5`, and dates look unstyled | adds `format 0.00` to the style legend |

**Switching from bare xlsx2ascii to the wrapper means approving new results** for most real
workbooks: the style legend gains `format ...` for every style with a number or date format, and
theme and indexed colours, and loses a font colour equal to the default one (e.g. bare
`Calibri 14 (bold,FF000000)` becomes `Calibri 14 (bold)` when the default font is `FF000000`),
and a space appears before every RGB border colour (bare `top thinFF000000` becomes
`top thin FF000000`).
Check the changes are only these, then approve. The rest of the output, the grid itself, is
unchanged (checked on macOS with uitext 1.4.0 and openpyxl 3.1). Without the wrapper, a crash leaves the result
empty or cut short (see "Troubleshooting").

## What the printout looks like

A sheet with a title row, a table of flowers, a total row with formulas and a merged note, plus a
second sheet with a red tab:

```
Sheet 'Report' - 8 rows 4 columns
_____________________________________________________________________________
Garden report*
_____________________________________________________________________________
Flower**                   Count**      Price**      Planted**
Daisy                      3            0.3          2026-05-01 00:00:00***
Lilac                      12           2.5****      2026-04-02 13:05:00*****
A much longer flower name               1
Total******                =SUM(B3:B5)  =SUM(C3:C5)

Merged note
_____________________________________________________________________________

Sheet 'Notes' - 3 rows 2 columns, tab color 00FF0000
just    text
more    text
Bärbel  🐝

* Calibri 14 (bold,FF000000)

** (default font) (bold), fill solid (00FFFF00)

*** Calibri 11, format yyyy-mm-dd

**** Calibri 11, format 0.00

***** Calibri 11, format yyyy-mm-dd h:mm:ss

****** Calibri 11, border top thin
```

How to read it:
- **Each sheet** starts with its name, its used size (`max_row` x `max_column`, including empty rows
  inside it) and its tab colour.
- **Cells** are in columns padded to the longest value; an empty cell is blank.
- **Header and body**: the leading rows count as the header until a row's cell *types* differ from
  the row before; then a `___` line, and the rest is the body. For a plain table (a row of column
  names, then data) that's the column names. A title row above the table makes the *title* the
  header and puts the column names in the body, as above: harmless, but that's why the lines are
  where they are. A sheet whose rows all have the same types (all text) has no lines.
- **Styles**: a cell with any style other than the default gets one `*` per its style's number in
  the workbook's style table, and each style used is described once at the end: font name, size,
  bold/italic/underline, font colour, fill, borders (and, with the wrapper, the number format).
  Colours are ARGB hex; with the wrapper, theme and indexed colours print as `theme <n>` /
  `indexed <n>` (bare xlsx2ascii leaves them out).

## What it doesn't show

Know these before approving, and check the file in Excel the first time:
- **Formulas print as formulas, not results** (`=SUM(B3:B5)`). The workbook is read without
  computed values; files written by openpyxl have none anyway, since only Excel calculates them. To
  check results, test the program's own calculation (if it writes the number) or the formula text.
- **Values are printed raw**: numbers as stored, dates as `2026-05-01 00:00:00` whatever their
  format, booleans as `True`/`False`. Only the style legend says how they're displayed.
- **Merged cells** show their value in the top-left cell only, with no sign they're merged.
- **Hidden rows and columns are printed** like visible ones.
- **Not printed at all**: column widths and row heights, charts, images, comments, conditional
  formatting, data validation, freeze panes, print settings, named ranges, document properties.
  If one of these is the point of the feature, the printout won't show it changing; add to the
  wrapper (openpyxl exposes most of them) and print it.
- **Only `.xlsx`/`.xlsm`** (openpyxl). An old `.xls` or a `.csv` fails with
  `zipfile.BadZipFile: File is not a zip file`. A CSV is text: collate it without a script.

## Keeping it stable

- **Star counts are style-table positions**, not meanings. When the program starts using a new
  style, or uses styles in a different order, the numbers can shift and every starred cell changes in
  the diff, though nothing visible did. Read the legend: if the descriptions just moved to other
  star counts, approve. To make this calmer, have the program create its styles in a fixed order
  (named styles defined up front).
- **Values that change per run**: today's date in a title, a generated timestamp, a run id. Better
  to give the program a fixed date in the test (an option, or an environment variable it reads,
  see texttest-design); otherwise filter in `[run_dependent_text]` for the stem, e.g.
  `garden_report:Generated on {WORD 3}`.
- **Floating-point noise** in computed values differs between platforms and library versions. Round
  in the program where the user would see rounded numbers anyway, or filter the digits.
- **Libraries write styles differently.** Moving from one Excel library to another (or a major
  version) can change fonts, default formats and the style table, so expect one big, all-style diff:
  check it's only styling, then approve.

## Troubleshooting

- **The result file is missing**: the program didn't write (or change) the file, or the path in
  `[collate_file]` is wrong. Look in the kept sandbox.
- **The result is empty or stops partway**: the printer crashed; its traceback is in
  `framework_tmp/<stem>.collate_errs` in the kept sandbox (texttest-commandline). Most likely a
  problem in the table above, without the wrapper.
- **`ModuleNotFoundError`** for `openpyxl` or `selenium`: install them in the venv the collate script
  runs with (see Install).
- **Every starred cell differs**: style numbering moved (see "Keeping it stable").
- **A number shows as a formula**: expected, see "What it doesn't show".

## Known gaps

Not yet covered by these skills. Find out what happens before relying on one:
- A worked example project with approved results.
- Workbooks written by pandas, XlsxWriter, Apache POI or .NET libraries, and saved by Excel itself
  (their style tables and defaults differ from openpyxl's; the wrapper's `None` checks are meant to
  cover them, but this hasn't been tried).
- Checking formula *results*, e.g. by recalculating with LibreOffice in headless mode before printing.
- Very large sheets, where the printout gets too big to read and should be summarised instead.
