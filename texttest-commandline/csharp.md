# TextTest with C# / .NET programs

Part of the **texttest-commandline** skill: read its SKILL.md first. Worked example:
[texttest/tutorial_part1_csharp](https://github.com/texttest/tutorial_part1_csharp/tree/with_tests),
built with the `dotnet` CLI (SDK 10), one folder per exercise with its own `.slnx`, plus a
`TextTestTutorial.slnx` at the root for the IDE (`main` has the starting code, `with_tests` the
finished suites). The places to copy from:

| Exercise | Shows |
|---|---|
| `credit_card_validator`, `minesweeper` | the basic config: a built `.dll` run with `interpreter:dotnet` |
| `acme_startup` | filtering a hand-written timestamp and a process id on stdout |
| `search_replace` | stdin answers, collating the edited file, sandbox path filters |
| `log_dump` | an environment variable into the sandbox, and a **printer in C#** (`test/ReadDump`, its own project) |
| `supermarket_receipt` | a **test rig** project in `test/` that references the library, and buggy variants of the code to build in its place |

## Layout: `src/<Project>` and `test/texttest`

```
TextTestTutorial.slnx               # every project, for Rider / Visual Studio / VS Code
Directory.Build.props               # shared settings (below), including UseArtifactsOutput
Directory.Build.targets             # the 'TextTest' target (below)
artifacts/bin/<Project>/debug/      # all build output (git-ignored)
credit_card_validator/
  CreditCardValidator.slnx          # so a bare 'dotnet build' works in this folder
  src/CreditCardValidator/{CreditCardValidator.csproj, Program.cs}
  test/texttest/                    # TEXTTEST_ROOT
    config.validator
    testsuite.validator
    ValidCard/options.validator ...
supermarket_receipt/
  src/SupermarketReceipt/           # the library under test
  test/SupermarketReceipt.TextTests/ # the test rig: an Exe project referencing the library
  test/texttest/
```
Build with `dotnet build` and start TextTest with `texttest -d test/texttest`, both from the
exercise folder. The repo root is then `${TEXTTEST_ROOT}/../../..`. In an existing solution, put the
suite wherever its tests live (often `tests/`) and adjust the `..`s.

## Starting the program: the built `.dll` with `interpreter:dotnet`

```
# The System Under Test: the program dotnet built, in the artifacts folder at the top of the repo.
# Build it first: 'dotnet build'
executable:${TEXTTEST_ROOT}/../../../artifacts/bin/CreditCardValidator/debug/CreditCardValidator.dll

# Runs it with the 'dotnet' command
interpreter:dotnet
```
- **The same config works on every platform.** The alternative, the app host next to the dll
  (`CreditCardValidator` on macOS/Linux, `CreditCardValidator.exe` on Windows), needs a config per
  OS. TextTest has no default interpreter for `.dll`, so `interpreter:dotnet` is required.
- **Not `dotnet run`:** it does an incremental build on every test (seconds per test), can print
  build messages into the output, and builds the same project from many tests at once. .NET 10
  file-based apps (`dotnet run app.cs`, no csproj) have the same problem, and their output goes to a
  hashed per-user folder.
- **`<UseArtifactsOutput>true</UseArtifactsOutput>`** in `Directory.Build.props` puts every project's
  output in `<repo>/artifacts/bin/<Project>/<configuration>/`: one predictable path, the same in every
  clone and from the IDE, with no target framework in it. Without it the path is
  `src/<Project>/bin/Debug/net10.0/<Project>.dll`, which changes when the TargetFramework does.
- **`debug` is the configuration**, lower case under `artifacts`. `dotnet build -c Release` writes to
  `.../release/` instead; to test both, use a version per configuration (SKILL.md, "Versions").
- The executable path is absolute, so TextTest checks it exists. **Not built yet** (or `artifacts`
  deleted): no tests run at all, and the output says
  ```
  Rejected Application Credit Card Validator - The executable program '…/CreditCardValidator.dll' does not exist.
  ```
  Build and run again.
- **`RollForward=Major`** lets a `net10.0` program run on a newer runtime when .NET 10 itself isn't
  installed. Without it, a machine with only a newer runtime fails every test with the `dotnet`
  host's "install .NET" error on stderr; read that as "wrong runtime", not a behaviour change.

The tutorial's shared settings, in `Directory.Build.props` at the root:
```xml
<Project>
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <UseArtifactsOutput>true</UseArtifactsOutput>
    <!-- Format numbers and dates the same way on every computer, whatever its language settings -->
    <InvariantGlobalization>true</InvariantGlobalization>
    <RollForward>Major</RollForward>
  </PropertyGroup>
</Project>
```
`InvariantGlobalization` is a change to how the program behaves, not just to the tests: see
"C#-specific output to watch". In someone else's project, ask before adding it.

## Building and running: a `TextTest` MSBuild target

TextTest doesn't build, so the tutorial adds a target to every project that names a suite, in
`Directory.Build.targets`:
```xml
<Project>
  <!-- 'dotnet build -t:TextTest': builds, then runs the suite in test/texttest. Needs 'texttestc' on PATH.
       To view and approve differences, use the GUI instead: texttest -d test/texttest -->
  <Target Name="TextTest" DependsOnTargets="Build" Condition="'$(TextTestApp)' != ''">
    <PropertyGroup>
      <TextTestSuite Condition="'$(TextTestSuite)' == ''">$([MSBuild]::NormalizeDirectory($(MSBuildProjectDirectory), '..', '..', 'test', 'texttest'))</TextTestSuite>
    </PropertyGroup>
    <Exec Command="texttestc -d &quot;$(TextTestSuite.TrimEnd('\/'))&quot; -a $(TextTestApp) -con" />
  </Target>

  <!-- Shows the suite's files in the IDE, under the project that runs it. They aren't built or copied. -->
  <ItemGroup Condition="'$(TextTestApp)' != ''">
    <None Include="$(MSBuildProjectDirectory)/../../test/texttest/**" LinkBase="texttest" />
  </ItemGroup>
</Project>
```
and in the project the suite runs:
```xml
<PropertyGroup>
  <OutputType>Exe</OutputType>
  <!-- For 'dotnet build -t:TextTest': the suite in test/texttest, with config.validator -->
  <TextTestApp>validator</TextTestApp>
</PropertyGroup>
```
- `dotnet build -t:TextTest` in an exercise folder builds its solution and runs its suite; at the
  root it runs every suite (in parallel, so their output interleaves). **A failing test fails the
  build** (texttestc exits 1, and `Exec` reports it), which is what CI needs. Under `Exec` the
  "Approve?" prompt doesn't wait for input (checked on macOS).
- **Put `TextTestApp` on the project whose build means "everything the suite needs is built".** For
  `log_dump` that's the printer project `ReadDump`, which has a `ProjectReference` to `LogDump` with
  `ReferenceOutputAssembly="false"`: build order only, no code shared. For `supermarket_receipt` it's
  the rig project, which references the library anyway.
- The `-d` path has its trailing slash trimmed: `NormalizeDirectory` adds one, and on Windows `"…\"`
  would escape the closing quote.
- It doesn't check the output (stderr) for "Rejected Application" (see SKILL.md, "One command to
  build and test"). A broken config or missing program still fails the build (texttestc exits 1), but a
  selection that matches no tests passes it with nothing run.
- For the GUI: `dotnet build`, then `texttest -d test/texttest`. Build again after every code change;
  TextTest runs whatever is in `artifacts`. Building in the IDE writes to the same `artifacts` folder,
  so that works too.
- To run the program by hand: `dotnet run --project src/CreditCardValidator -- 79927398713`, or
  `dotnet run --project src/Minesweeper < sample_input.txt`. Files it writes land in the current
  folder, not a sandbox: the tutorial's `.gitignore` lists `minesweeper.log` and `logs.zip` for that
  reason.

## Test rigs: an Exe project that references the library

No classpath to assemble: building a project copies the dlls of everything it references into its
own output folder, so the rig's folder in `artifacts` already holds the library. The rig is a
separate console project in `test/`:
```xml
<!-- test/SupermarketReceipt.TextTests/SupermarketReceipt.TextTests.csproj -->
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <RootNamespace>TextTest.Tutorial.Supermarket</RootNamespace>
    <TextTestApp>sr</TextTestApp>
  </PropertyGroup>
  <ItemGroup>
    <ProjectReference Include="../../src/SupermarketReceipt/SupermarketReceipt.csproj" />
  </ItemGroup>
</Project>
```
```
# The System Under Test: the test rig, which drives the production code
executable:${TEXTTEST_ROOT}/../../../artifacts/bin/SupermarketReceipt.TextTests/debug/SupermarketReceipt.TextTests.dll
interpreter:dotnet
```
- **Name it `<Library>.TextTests`**, not `.Tests`, which by convention is a unit-test project that
  `dotnet test` would try to run.
- **The rig is top-level statements in `Program.cs`**: it reads its data files from its working
  folder (the sandbox) by relative name, treats a missing file as empty (`File.Exists`), calls the
  real code, and prints the result with `Console.Write`. It makes no assertions. See SKILL.md, "A
  test rig for library code". Test doubles (`FakeCatalog`) and the printer (`ReceiptPrinter`) go
  in the rig project too.
- **A library with `internal` types** the rig needs: add `<InternalsVisibleTo
  Include="SupermarketReceipt.TextTests" />` to the library's csproj rather than making them public.
  (The tutorial's types are public; not tried there.)
- NuGet dependencies of the library are copied into the rig's output folder as well, so the config
  doesn't change when the library gains one.

## Printers (collate scripts)

A printer only the tests need is its own small Exe project in `test/`, built with the rest of the
solution. `log_dump` writes `logs.zip`, and `ReadDump` lists it:
```
# Check what's in the archive the program made, using ReadDump in test/ReadDump
[collate_file]
dump:logs.zip
[end]

[collate_script]
dump:dotnet ${TEXTTEST_ROOT}/../../../artifacts/bin/ReadDump/debug/ReadDump.dll
[end]

[run_dependent_text]
dump:{INTERNAL writedir}
[end]
```
- **Write `dotnet` into the command:** the `interpreter` setting doesn't apply to collate scripts.
- `ReadDump` prints `found dump: <path>` and then `<name> <size>` per entry. The path is the
  sandbox's, so the `{INTERNAL writedir}` filter (no `{REPLACE}`) deletes that line when comparing.
- The collate command is split on whitespace, so the path can't contain spaces.
- The base library has what a printer usually needs (`System.IO.Compression`, `System.Text.Json`),
  so the tutorial's printer has no NuGet dependencies. A Python printer works too, if Python is on
  every machine that runs the tests.

## Checking what the tests catch: variants of the code

`supermarket_receipt` has buggy copies of a few classes in `src/exercise1` … `src/exercise6`, outside
the project folder (each holds only the files that variant changes), and
`dotnet build -p:Exercise=3` compiles them in place of the files with the same names:
```xml
<PropertyGroup Condition="'$(Exercise)' != ''">
  <ExerciseFolder>$([MSBuild]::NormalizeDirectory($(MSBuildProjectDirectory), '..', 'exercise$(Exercise)'))</ExerciseFolder>
</PropertyGroup>
<ItemGroup Condition="'$(Exercise)' != ''">
  <ExerciseSource Include="$(ExerciseFolder)**/*.cs" />
  <Compile Remove="@(ExerciseSource->'%(RecursiveDir)%(Filename)%(Extension)')" />
  <Compile Include="@(ExerciseSource)" />
</ItemGroup>
<Target Name="CheckExercise" BeforeTargets="CoreCompile" Condition="'$(Exercise)' != ''">
  <Error Condition="!Exists('$(ExerciseFolder)')" Text="No such exercise: there is no folder $(ExerciseFolder)" />
</Target>
```
Switching the property back and forth rebuilds correctly (checked). Build without `-p:Exercise`
afterwards, or the next run tests the buggy code; an IDE always builds the normal code. The same
trick checks that a suite catches a deliberate bug (SKILL.md, "Check it really works").

## C#-specific output to watch

- **Numbers and dates follow the machine's culture.** On macOS with `LANG` unset, .NET takes the
  culture from the system settings: on a Mac with English language and Swedish region,
  `1234.5.ToString("F2")` printed `1234,50` (`en-SE`), `"N2"` printed `1 234,50` (a non-ASCII space), and `DateTime.ToString("d")` `2026-12-02`; `LC_ALL=de_DE.UTF-8` gave `1.234,50` and
  `02.12.2026`. Results approved on one machine then fail on another. Options:
  - **Fix the program** to format output meant for machines with `CultureInfo.InvariantCulture`, as
    the tutorial's `ReceiptPrinter` does: `price.ToString("F2", CultureInfo.InvariantCulture)`. A
    change to the program: ask the user.
  - **`<InvariantGlobalization>true</InvariantGlobalization>`** in the csproj (the tutorial sets it
    for every project): culture is invariant everywhere (`1234.50`, `1,234.50`, `12/02/2026`). It
    also changes the program for its users, and `new CultureInfo("en-GB")` and similar then don't
    format as that culture, so it doesn't suit a program that should follow the user's settings.
  - **Pin it for the tests only**, in `environment.<app>`:
    `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT:1` (checked from the shell: same output as the csproj
    setting). Setting
    `LANG`/`LC_ALL` works on macOS/Linux but not on Windows.

  Upper/lower-casing (Turkish `i`), `string.Compare` and sorting depend on culture too.
- **Unhandled exceptions** print `Unhandled exception. System.DivideByZeroException: …` and a stack
  trace with the **absolute path of the source file** and a line number
  (`in /Users/…/Program.cs:line 3`), then abort: TextTest records **exit code `-6`** on macOS (SIGABRT;
  a shell shows 134), and Windows gives a different code. So an approved crash fails on another
  clone, another OS, and after unrelated edits. Better: the program catches expected errors, prints a
  one-line message and returns an exit code (`int Main`, or `return 1;` from top-level statements).
  The tutorial leaves its crashes raw and approves none of them. If you must approve one, filter the
  frames (`stderr:^\s+at {REPLACE   at <frame>}`), and expect the exit code still to differ per OS.
- **Build-time paths**: `CallerFilePath`, exception traces and `Assembly.Location` show paths from
  the machine that built the program. Filter them like sandbox paths, or don't print them.
- **Logging**: `Microsoft.Extensions.Logging`'s console logger writes asynchronously on a background
  thread, so its lines can interleave with `Console.WriteLine` output in a different order on each
  run, or be lost if the program exits first. The tutorial's ACME and Minesweeper log with a
  hand-written timestamped `Console.WriteLine` / `StreamWriter` instead; ACME's config filters the
  timestamp and process id:
  ```
  [run_dependent_text]
  stdout:^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}{REPLACE timestamp}
  stdout:(process_id)=\d+{REPLACE \1=1234}
  ```
  For a program that uses ILogger, log to a file (collate it) or use a synchronous provider in the
  tests.
- **Floating-point rounding differs from Java.** `0.5 * 1.99` (0.99499… as a double) formats as
  `0.99` with `"F2"`, as in Python; Java's `%.2f` gives `1.00`. And `$"{10.0}"` prints `10`, where
  Java prints `10.0`. Only matters when porting a suite between languages: approve each language's
  own results.
- **Dictionary order**: `Dictionary<K,V>` enumeration order is insertion order in practice but not
  guaranteed; print from a sorted collection when the order matters to the output.
- **Exit codes**: `return n;` from `Main` or top-level statements, or `Environment.Exit(n)`.
- **Line endings**: `Console.WriteLine` writes `\r\n` on Windows. Not checked how that compares
  with results approved on macOS/Linux.

## Known gaps

- Windows and Linux: the tutorial has only been run on macOS (arm64, SDK 10.0.201). The `Exec`
  quoting, the crash exit code and console encoding of non-ASCII output (`Console.OutputEncoding`
  follows the console code page on Windows) haven't been checked there.
- `dotnet test`-style integration (running the suite from the IDE's test runner) hasn't been tried;
  the `TextTest` target runs it from the command line and the IDE shows the suite's files.
- Self-contained or Native AOT builds: the executable is then a native binary (per OS) with no
  interpreter; the path differs per runtime identifier. Not tried.
- F# and VB.NET should work the same way (they build `.dll`s run with `dotnet`); unchecked.
