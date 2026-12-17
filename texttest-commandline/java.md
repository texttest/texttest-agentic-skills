# TextTest with Java programs

Part of the **texttest-commandline** skill: read its SKILL.md first. Worked example:
[texttest/tutorial_part1_java](https://github.com/texttest/tutorial_part1_java/tree/with_tests), a
Gradle build with one subproject per exercise (`main` has the starting code, `with_tests` the
finished suites). The places to copy from:

| Exercise | Shows |
|---|---|
| `credit_card_validator`, `minesweeper` | the basic config: a main class run with `java -cp build/classes/java/main` |
| `acme_startup` | filtering `java.util.logging` timestamps and a process id on stdout |
| `search_replace` | stdin answers, collating the edited file, sandbox path filters |
| `log_dump` | an environment variable into the sandbox, and a **printer in Java** (`ReadDump`, in `src/test/java`) |
| `supermarket_receipt` | a **test rig** in `src/test/java` on a classpath Gradle writes to a file, and buggy variants of the code to run the tests against |

A second example, a real application rather than an exercise:
[emilybache/spring-petclinic](https://github.com/emilybache/spring-petclinic/tree/main/src/test/texttest), a Spring Boot web application built with Gradle. Its `pets`
suite is a **test rig for code inside a web application**: `PetFormTestRig` (in `src/test/java`)
submits the "Add New Pet" form to the real `PetController` without starting Spring, and prints
the result, so the form's rules are tested in seconds. It runs as
`java -Duser.language=en -Duser.country=US @build/test-rig.args`, on a classpath file written by a
Gradle `testRig` task, and `./gradlew texttest` builds and runs everything. Its `gui` suite tests
the same application in a browser (texttest-webgui).

## Layout: the suite in `src/test/texttest`

Follow the Gradle/Maven layout, and put the suite next to the other test code:
```
credit_card_validator/            # a Gradle (sub)project
  build.gradle
  src/main/java/org/texttest/tutorial/creditcard/CreditCardValidator.java
  src/test/java/...               # unit tests, and any TextTest rig or printer
  src/test/texttest/              # TEXTTEST_ROOT
    config.validator
    testsuite.validator
    ValidCard/options.validator ...
```
Start TextTest from the project folder with `texttest -d src/test/texttest`. The project folder is
then `${TEXTTEST_ROOT}/../../..`, and Gradle's output is under `${TEXTTEST_ROOT}/../../../build`.

## Starting the program: a main class and `java -cp`

```
# The System Under Test: a Java main class, run with the 'java' interpreter below
executable:org.texttest.tutorial.creditcard.CreditCardValidator

# Runs the classes Gradle compiled. Compile them first: '../gradlew classes'
interpreter:java -cp ${TEXTTEST_ROOT}/../../../build/classes/java/main
```
- **The executable is the fully qualified class name**, not a file. TextTest doesn't check that it
  exists because the interpreter contains `java` (see "Starting the program" in SKILL.md).
- **Gradle's `classes` task compiles to `build/classes/java/main`.** That's enough for a program
  with no dependencies and no test rig. Maven's equivalent is `target/classes`.
- **The `java` that runs the tests is the one on PATH**, not Gradle's toolchain JDK. The tutorial
  compiles for Java 17 (a `toolchain` block, plus the `foojay-resolver-convention` plugin in
  `settings.gradle` so Gradle downloads JDK 17 if it isn't installed) and the tests ran on Java 25.
  A `java` older than the toolchain version fails every test with `UnsupportedClassVersionError` on
  stderr.
- **A runnable jar** works as well: `executable:${TEXTTEST_ROOT}/../../../build/libs/app.jar` with no
  interpreter runs `java -jar app.jar` (TextTest's default for `.jar`). It needs a `Main-Class` in the
  manifest and a `jar` task run before testing, which is slower than `classes`.

**Not compiled yet** (or `build` cleaned): every test fails with new results
```
Error: Could not find or load main class org.texttest.tutorial.creditcard.CreditCardValidator
Caused by: java.lang.ClassNotFoundException: ...
```
on stderr and exit code 1. Compile and run again; don't approve it.

## Compiling and running: a Gradle `texttest` task

TextTest doesn't compile, so the tutorial gives each project a task that does both, in
`build.gradle`:
```groovy
// Runs the TextTest suite in src/test/texttest in the console. Needs 'texttestc' on the PATH.
// To view and approve differences, use the GUI instead: texttest -d src/test/texttest
tasks.register('texttest', Exec) {
    group = 'verification'
    description = 'Compiles the program and runs the TextTest tests in src/test/texttest.'
    dependsOn 'classes'
    commandLine 'texttestc', '-d', file('src/test/texttest'), '-a', 'validator', '-con'
    // An empty stdin answers "continue" to TextTest's "Approve?" prompt for each failed test
    standardInput = InputStream.nullInputStream()
}
```
- **`dependsOn` is whatever the suite needs compiled:** `'classes'` for the program alone;
  `'classes', 'testClasses'` when a printer lives in `src/test/java` (`log_dump`); the rig's own task
  for a test rig (`'testRig'` in `supermarket_receipt`, below).
- `./gradlew texttest` (`..\gradlew.bat texttest` on Windows; `../gradlew` from a subproject) then
  compiles and runs. **A failing test fails the build** ("Process 'command 'texttestc'' finished with
  non-zero exit value 1"), which is what CI needs.
- For the GUI, run the same compile task first (`../gradlew classes`, `testClasses` or `testRig`),
  then `texttest -d src/test/texttest`. Compile again after every code change; TextTest runs whatever
  is in `build/`. Say which task in the config's comment and the README, as the tutorial does.
- It doesn't check whether anything ran (SKILL.md, "One command to build and test", step 4), so a
  selection that matches no tests passes the build. A broken config or missing program still fails
  it (texttestc exits 1).
- To run the program by hand through Gradle with stdin (as a test does with `stdin.<app>`), the
  `application` plugin's `run` task needs `tasks.named('run') { standardInput = System.in }`; then
  `../gradlew -q run < sample_input.txt`. Files it writes then land in the project folder, not a
  sandbox: the tutorial's `.gitignore` lists `minesweeper.log` and `logs.zip` for that reason.

## Test rigs and dependencies: a classpath file written by Gradle

A program with library dependencies, or a test rig in `src/test/java` that calls code in
`src/main/java`, needs more than one classpath entry. The separator differs between platforms (`:`
on macOS/Linux, `;` on Windows), and TextTest can't choose it. Let Gradle write the classpath into a
**`java` argument file**, and give `java` the file with `@`:

```groovy
// TextTest runs the test rig with 'java @build/test-rig.args': this task compiles the code and
// writes that file. It holds the classpath, the program's classes and the test rig's, with the
// right separator for this computer.
def testRigClasspath = sourceSets.test.runtimeClasspath
def testRigArgs = layout.buildDirectory.file('test-rig.args')
tasks.register('testRig') {
    group = 'build'
    description = 'Compiles the program and the test rig, and writes build/test-rig.args for TextTest.'
    dependsOn 'testClasses'
    inputs.files(testRigClasspath)
    outputs.file(testRigArgs)
    doLast {
        def classpath = testRigClasspath.files.collect { it.absolutePath.replace('\\', '/') }.join(File.pathSeparator)
        testRigArgs.get().asFile.text = "-cp \"${classpath}\"\n"
    }
}

tasks.register('texttest', Exec) {
    dependsOn 'testRig'
    // ... as above
}
```
```
# The System Under Test: the test rig, which drives the production code
executable:org.texttest.tutorial.supermarket.TestRig

# Runs it with 'java', on the classpath Gradle writes in build/test-rig.args.
# Build it first: '../gradlew testRig'
interpreter:java @${TEXTTEST_ROOT}/../../../build/test-rig.args
```
- The file holds one line, e.g. `-cp "/…/build/classes/java/test:/…/build/resources/test:/…/build/classes/java/main:/…/build/resources/main"`,
  plus any dependency jars, since it's `sourceSets.test.runtimeClasspath`. Checked on macOS: all 15
  supermarket tests pass with it.
- **Argument files are a `java` feature** (Java 9+), so TextTest passes `@…` through untouched; only
  `${TEXTTEST_ROOT}` in it is expanded.
- **Inside the file a backslash is an escape character**, hence `replace('\\', '/')` (Windows `java`
  accepts forward slashes), and the quotes keep paths with spaces in one argument. The separator
  comes from `File.pathSeparator`, so the same task should work on Windows; not run there yet.
- The task's `inputs`/`outputs` let Gradle skip it when nothing changed.
- **The rig** is a class with a `main` in `src/test/java`, in the same package root as the code
  (`org.texttest.tutorial.supermarket.TestRig`). It reads its data files from its working folder
  (the sandbox) with `Path.of("cart.csv")`, uses `Files.exists` to treat a missing file as empty,
  and prints the result; it makes no assertions. See SKILL.md, "A test rig for library code". A
  test double the rig needs (here `FakeCatalog`) goes in `src/test/java` too.

An alternative, not used by the tutorial: `Sync` every jar the rig needs into one folder and use
`java`'s own classpath wildcard, `-cp ${TEXTTEST_ROOT}/../../../build/texttest-lib/*`, which `java`
expands the same way everywhere (TextTest passes the `*` unexpanded; checked on macOS). It needs the
rig's classes jarred too, so the argument file is simpler.

## Printers (collate scripts)

A printer that is only there for the tests belongs in `src/test/java`, compiled by `testClasses`
into `build/classes/java/test`. `log_dump` writes `logs.zip`, and `ReadDump` lists it:
```
# Check what's in the archive the program made, using ReadDump in src/test/java
[collate_file]
dump:logs.zip
[end]

[collate_script]
dump:java -cp ${TEXTTEST_ROOT}/../../../build/classes/java/test org.texttest.tutorial.logdump.ReadDump
[end]

[run_dependent_text]
dump:{INTERNAL writedir}
[end]
```
- **Write `java -cp …` into the command:** the `interpreter` setting doesn't apply to collate scripts.
  A printer that needs the program's classes too can use the rig's `java @…/test-rig.args <class>`.
- `ReadDump` prints `found dump: <path>` and then `<name> <size>` per entry. The path is the
  sandbox's, so the `{INTERNAL writedir}` filter (no `{REPLACE}`) deletes that line when comparing.
- The collate command is split on whitespace, so the path can't contain spaces.
- A Python printer works too (`dump:python ${TEXTTEST_ROOT}/read_dump.py`), if Python is on every
  machine that runs the tests. Java's built-in `java.util.zip` is why the Java tutorial writes a
  `.zip` where the Python one writes `.tar.gz`.

## Checking what the tests catch: variants of the code

`supermarket_receipt` on `with_tests` has buggy copies of a few classes in `src/exercise1/java` …
`src/exercise6/java` (each folder holds only the classes that variant changes), and
`../gradlew testRig -Pexercise=3` compiles them in place of the ones in `src/main/java`:
```groovy
def exercise = providers.gradleProperty('exercise').orNull
if (exercise != null) {
    def exerciseDir = file("src/exercise${exercise}/java")
    if (!exerciseDir.isDirectory()) {
        throw new GradleException("No such exercise: there is no folder ${exerciseDir}")
    }
    def replacedFiles = fileTree(exerciseDir).collect { exerciseDir.toPath().relativize(it.toPath()).toString().replace('\\', '/') } as Set
    def mainDir = file('src/main/java').toPath()
    sourceSets.main.java {
        srcDir exerciseDir
        exclude { element -> element.file.toPath().startsWith(mainDir) && replacedFiles.contains(element.relativePath.pathString) }
    }
}
```
It's a tutorial exercise in reading test results, but the same trick checks that a suite catches a
deliberate bug (SKILL.md, "Check it really works"). Run `../gradlew testRig` without the property
afterwards, or the next run tests the buggy code.

## Java-specific output to watch

- **Numbers follow the machine's region.** `String.format("%.2f", 1234.5)` printed `1234,50` on a Mac
  with English language and Swedish region (`en_SE`), and `1234.50` with `en_US`: results approved on
  one machine fail on another. Python has no such default. The tutorial's `ReceiptPrinter` formats
  prices with `String.format(Locale.UK, "%.2f", price)`. Either fix the program to use a fixed locale
  where the output is meant for machines (a change to the program: ask the user), or pin the locale
  for the tests in the interpreter:
  ```
  interpreter:java -Duser.language=en -Duser.country=US -cp ${TEXTTEST_ROOT}/../../../build/classes/java/main
  ```
  Dates, `NumberFormat` and upper/lower-casing (Turkish `i`) depend on it too.
- **Stack traces** carry line numbers, both the program's (`ShoppingCart.java:65`), which change with
  unrelated edits, and the JDK's own (`at java.base/java.lang.Math.floorDiv(Math.java:1476)`), which
  change with the JDK version. The tutorial's `exercise1` variant crashes like that, with exit code 1.
  Better: the program catches expected errors and prints a one-line message. Otherwise filter the
  numbers:
  ```
  [run_dependent_text]
  stderr:(\.java:)\d+\){REPLACE \1<line>)}
  ```
  (checked: an approved `Fmt.java:7` then matches `Fmt.java:2`). JDK frames can still differ in
  number between JDK versions; for an unexpected crash, a failing test is the right outcome anyway.
- **`JAVA_TOOL_OPTIONS`** set on a machine (some IDEs and CI images do) makes the JVM print `Picked
  up JAVA_TOOL_OPTIONS: ...` on stderr (checked), failing every test there. Filter the line (a filter
  without `{REPLACE}` deletes it): `stderr:^Picked up JAVA_TOOL_OPTIONS`.
- **`java.util.logging`**: a `FileHandler` with a relative name (Minesweeper's
  `new FileHandler("minesweeper.log", true)`) writes into the sandbox, like any relative path, and
  appending doesn't matter as each sandbox starts empty. The default console handler writes to
  stderr with a two-line format including a timestamp; `acme_startup` instead logs to stdout with
  its own one-line format, and its config filters the timestamp and process id:
  ```
  [run_dependent_text]
  stdout:^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}{REPLACE timestamp}
  stdout:(process_id)=\d+{REPLACE \1=1234}
  ```
- **Exit codes**: an uncaught exception exits with 1; `System.exit(n)` with `n`.

## Known gaps

- Maven: the same approach should work (`target/classes`; `dependency:build-classpath` with
  `-Dmdep.outputFile` for the classpath) but hasn't been tried.
- Windows: the argument-file task, the Gradle tasks and the console's character encoding for
  non-ASCII output (`System.out` follows the console code page; `-Dstdout.encoding=UTF-8` may be
  needed) haven't been run there.
- Other JVM languages (Kotlin, Scala) should work the same way with their main class names; unchecked.
