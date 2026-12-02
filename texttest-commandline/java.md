# TextTest with Java programs

Part of the **texttest-commandline** skill: read its SKILL.md first. Worked example:
[texttest/tutorial_part1_java](https://github.com/texttest/tutorial_part1_java/tree/with_tests)

## Layout: the suite in `src/test/texttest`

Follow the Gradle/Maven layout, and put the suite next to the other test code:
```
credit_card_validator/            # a Gradle (sub)project
  build.gradle
  src/main/java/org/texttest/tutorial/creditcard/CreditCardValidator.java
  src/test/java/...               # unit tests and any TextTest rig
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
- **The `java` that runs the tests is the one on PATH**, not Gradle's toolchain JDK. Classes compiled
  for Java 17 run on any newer `java`; a `java` older than the toolchain version fails every test with
  `UnsupportedClassVersionError` on stderr.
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
- `./gradlew texttest` (`..\gradlew.bat texttest` on Windows; `../gradlew` from a subproject) then
  compiles and runs. **A failing test fails the build** ("Process 'command 'texttestc'' finished with
  non-zero exit value 1"), which is what CI needs.
- For the GUI, compile first: `./gradlew classes`, then `texttest -d src/test/texttest`. Compile
  again after every code change; TextTest runs whatever is in `build/`.
- It doesn't check the output for "Rejected Application" (see SKILL.md, "One command to build and
  test"); a broken config then shows up as no tests run, with the build still passing.
- To run the program by hand through Gradle with stdin (as a test does with `stdin.<app>`), the
  `application` plugin's `run` task needs `tasks.named('run') { standardInput = System.in }`; then
  `../gradlew -q run < sample_input.txt`.

## Dependencies and test rigs: one folder of jars

A program with library dependencies, or a test rig in `src/test/java` that calls code in
`src/main/java`, needs more than one classpath entry. The separator differs between platforms (`:`
on macOS/Linux, `;` on Windows), and TextTest has no way to choose it. Avoid it: have Gradle put
every jar the rig needs in one folder, and use Java's own classpath wildcard (`dir/*`, every jar in
`dir`), which is the same everywhere:
```groovy
// The test rig's classes as a jar of their own
tasks.register('testRigJar', Jar) {
    archiveClassifier = 'testrig'
    from sourceSets.test.output
}
// Everything the rig needs, as jars in one folder, so the TextTest config can use a classpath
// wildcard that works the same on Windows, macOS and Linux
tasks.register('texttestClasspath', Sync) {
    from jar, testRigJar, configurations.testRuntimeClasspath
    into layout.buildDirectory.dir('texttest-lib')
}
tasks.register('texttest', Exec) {
    dependsOn 'texttestClasspath'
    // ... as above
}
```
```
executable:org.example.rig.TestRig
interpreter:java -cp ${TEXTTEST_ROOT}/../../../build/texttest-lib/*
```
- TextTest passes the `*` to `java` unexpanded (there's no shell), and `java` expands it. Checked on
  macOS; on Windows the wildcard is also `java`'s own feature, but not checked here.
- `Sync`, not `Copy`, so a dependency removed from the build also leaves the folder.
- Before using the GUI, run `./gradlew texttestClasspath` instead of `classes`.
- The rig is a class with a `main` in `src/test/java`, reading data files from its working folder
  (the sandbox), as in SKILL.md, "A test rig for library code". E.g. `Path.of("cart.csv")`, with
  `Files.exists` to treat a missing file as empty.

## Printers (collate scripts)

A printer for an output file can stay in Python (`dump:python ${TEXTTEST_ROOT}/read_dump.py`) even
for a Java program, if Python is on every machine that runs the tests. A printer in Java is a class
with a `main` run like the rig:
`dump:java -cp ${TEXTTEST_ROOT}/../../../build/texttest-lib/* org.example.rig.PrintDump`. (Not
checked yet: that the `*` reaches `java` unexpanded here too.) The collate command is split on
whitespace, so the path can't contain spaces.

## Java-specific output to watch

- **Numbers follow the machine's region.** `String.format("%.2f", 1234.5)` printed `1234,50` on a Mac
  with English language and Swedish region (`en_SE`), and `1234.50` with `en_US`: results approved on
  one machine fail on another. Python has no such default. Either fix the program to format with
  `Locale.ROOT` or a fixed locale where the output is meant for machines (a change to the program: ask
  the user), or pin the locale for the tests in the interpreter:
  ```
  interpreter:java -Duser.language=en -Duser.country=US -cp ${TEXTTEST_ROOT}/../../../build/classes/java/main
  ```
  Dates, `NumberFormat` and upper/lower-casing (Turkish `i`) depend on it too.
- **Stack traces** carry line numbers (`at p.Fmt.main(Fmt.java:7)`), which change with unrelated
  edits. Better: the program catches expected errors and prints a one-line message. Otherwise filter
  the numbers:
  ```
  [run_dependent_text]
  stderr:(\.java:)\d+\){REPLACE \1<line>)}
  ```
  (checked: an approved `Fmt.java:7` then matches `Fmt.java:2`).
- **`JAVA_TOOL_OPTIONS`** set on a machine (some IDEs and CI images do) makes the JVM print `Picked
  up JAVA_TOOL_OPTIONS: ...` on stderr (checked), failing every test there. Filter the line (a filter
  without `{REPLACE}` deletes it): `stderr:^Picked up JAVA_TOOL_OPTIONS`.
- **Log files**: `java.util.logging` `FileHandler`s with a relative name (the tutorial's Minesweeper
  writes `minesweeper.log`) land in the sandbox, like any relative path. Logging to the console goes
  to stderr with a timestamp line: filter it, or log to a file in tests.
- **Exit codes**: an uncaught exception exits with 1; `System.exit(n)` with `n`.

## Known gaps

- Maven: the same approach should work (`target/classes`; `dependency:copy-dependencies` for the jar
  folder) but hasn't been tried.
- Windows: the classpath wildcard, the Gradle tasks and the console's character encoding for
  non-ASCII output (`System.out` follows the console code page; `-Dstdout.encoding=UTF-8` may be
  needed) are unchecked.
- Other JVM languages (Kotlin, Scala) should work the same way with their main class names; unchecked.
