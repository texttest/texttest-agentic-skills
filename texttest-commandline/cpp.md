# TextTest with C++ programs

Part of the **texttest-commandline** skill: read its SKILL.md first. Worked example:
[texttest/tutorial_part1_cpp](https://github.com/texttest/tutorial_part1_cpp/tree/with_tests), C++17
built with CMake (3.21+), one CMake project at the root with a subfolder per exercise (`main` has the
starting code, `with_tests` the finished suites). The places to copy from:

| Exercise | Shows |
|---|---|
| `credit_card_validator`, `minesweeper` | the basic config: a native binary in `build/bin`, no interpreter |
| `acme_startup` | filtering a hand-written timestamp and a process id on stdout |
| `search_replace` | stdin answers, collating the edited file, sandbox path filters |
| `log_dump` | an environment variable into the sandbox, and a **printer in C++** (`test/read_dump.cpp`, its own executable) |
| `supermarket_receipt` | a **test rig** executable in `test/` linked to the code as a static library, and buggy variants of the code to build in its place |

## Layout: `src/` and `test/texttest` per exercise, one build folder

```
CMakeLists.txt                  # the whole project: C++17, every program in build/bin, add_subdirectory per exercise
CMakePresets.json               # "default": Debug, binaryDir build/; build and test presets
cmake/TextTest.cmake            # add_texttest(<exercise> <app>): a CTest test per suite (below)
cmake/RunTextTest.cmake         # runs texttestc with stdin from the null device
build/bin/                      # every executable (git-ignored)
credit_card_validator/
  CMakeLists.txt                # add_executable(...) and add_texttest(credit_card_validator validator)
  src/credit_card_validator.cpp
  test/texttest/                # TEXTTEST_ROOT
    config.validator
    testsuite.validator
    ValidCard/options.validator ...
supermarket_receipt/
  src/*.h *.cpp                 # the library under test
  test/test_rig.cpp ...         # the test rig and its printer
  test/texttest/
```
Configure once with `cmake --preset default` at the root, then build with `cmake --build ../build`
and start TextTest with `texttest -d test/texttest`, both from the exercise folder. The repo root is
then `${TEXTTEST_ROOT}/../../..`. In an existing project, put the suite wherever its tests live
(often `test/` or `tests/`) and adjust the `..`s.

## Starting the program: the built binary, no interpreter

```
# The System Under Test: the program CMake built, in build/bin at the top of the tutorial.
# Build it first: 'cmake --build ../build' in the credit_card_validator folder
# On Windows, add .exe to the end: .../build/bin/credit_card_validator.exe
executable:${TEXTTEST_ROOT}/../../../build/bin/credit_card_validator
```
- **No `interpreter`**: a native binary runs directly.
- **Fix where the binaries go**, so the path is the same in every clone, from every IDE and with every
  generator. Where CMake puts them by default depends on the build folder (`build/`, CLion's
  `cmake-build-debug/`, Visual Studio's `out/build/...`) and, with a multi-config generator (Visual
  Studio, Xcode, Ninja Multi-Config), adds a `Debug/` or `Release/` folder. The tutorial's root
  `CMakeLists.txt` sends all of them to `build/bin` **in the source tree**:
  ```cmake
  set(TUTORIAL_BIN_DIR ${CMAKE_CURRENT_SOURCE_DIR}/build/bin)
  set(CMAKE_RUNTIME_OUTPUT_DIRECTORY ${TUTORIAL_BIN_DIR})
  foreach(config IN ITEMS Debug Release RelWithDebInfo MinSizeRel)
      string(TOUPPER ${config} config)
      set(CMAKE_RUNTIME_OUTPUT_DIRECTORY_${config} ${TUTORIAL_BIN_DIR})
  endforeach()
  ```
  The per-config settings are what stop `bin/Debug/` (checked with Ninja Multi-Config). It's the source
  folder rather than `CMAKE_BINARY_DIR` so that an IDE's own build folder still puts the programs
  where TextTest looks. The catch: whichever configuration was built last is the one tested. To test
  Debug and Release separately, give each its own folder and a version per configuration (SKILL.md,
  "Versions").
- **Windows needs `.exe` in the path.** TextTest checks an absolute `executable` with
  `os.path.isfile`, so `.../build/bin/hello_world` is reported missing there. The tutorial's configs
  say so in a comment and the README tells Windows users to add `.exe`. For a suite that must run on
  both without editing, set `home_operating_system:posix` and put the `.exe` path in
  `config.<app>.nt`: TextTest loads it automatically on Windows, no `-v` needed (SKILL.md,
  "Filtering output that changes between runs"). Not tried on Windows.
- **Not built yet** (or `build` deleted): no tests run at all, and the output says
  ```
  Rejected Application Hello World - The executable program '…/build/bin/hello_world' does not exist.
  ```
  Build and run again.

## Building and running: a CTest test per suite

TextTest doesn't build, and CMake has no "build, then run this" target that suits it, so the tutorial
registers each suite as a CTest test. In `cmake/TextTest.cmake`:
```cmake
# add_texttest(<exercise> <application>)
function(add_texttest exercise application)
    add_test(NAME ${exercise}
             COMMAND ${CMAKE_COMMAND}
                     -DSUITE=${CMAKE_CURRENT_SOURCE_DIR}/test/texttest
                     -DAPPLICATION=${application}
                     -P ${PROJECT_SOURCE_DIR}/cmake/RunTextTest.cmake)
endfunction()
```
and `cmake/RunTextTest.cmake`, which it runs:
```cmake
# texttestc asks "Approve?" after each failed test. CTest would leave it waiting for an answer, so
# its standard input is the null device instead: that answers "continue".
if(CMAKE_HOST_WIN32)
    set(null_device NUL)
else()
    set(null_device /dev/null)
endif()

execute_process(COMMAND texttestc -d ${SUITE} -a ${APPLICATION} -con
                INPUT_FILE ${null_device}
                RESULT_VARIABLE result)
if(NOT result EQUAL 0)
    message(FATAL_ERROR "TextTest: some tests in ${SUITE} failed (${result})")
endif()
```
The root `CMakeLists.txt` has `enable_testing()` and `include(cmake/TextTest.cmake)`, and each
exercise's `CMakeLists.txt` ends with e.g. `add_texttest(hello_world hello)`.
- **Don't run `texttestc` directly from `add_test`.** CTest passes its own stdin through, so the
  first failing test waits at "Approve?" for ever. Hence the script with `INPUT_FILE`.
- **CTest doesn't build first.** Build, then test:
  ```
  cmake --build ../build
  ctest --test-dir ../build -R hello_world --output-on-failure
  ```
  or at the root, `cmake --build --preset default && ctest --preset default` for every suite (all
  seven take about 9 s). The test preset sets `outputOnFailure`, so the TextTest output shows when a
  suite fails. **A failing test fails `ctest`**, which is what CI needs.
- **A missing binary fails it too**: texttestc printed the "Rejected Application" line above and
  exited 1 (checked on macOS), so the CTest test failed rather than passing with no tests run.
- For the GUI: `cmake --build ../build`, then `texttest -d test/texttest`. Build again after every
  code change; TextTest runs whatever is in `build/bin`. Building in an IDE writes to the same place.
- `cmake ../build` (an existing build folder) reconfigures from anywhere; `cmake -B ../build` from an
  exercise folder would take that folder as the source.
- To run the program by hand: `../build/bin/credit_card_validator 79927398713`, or
  `../build/bin/minesweeper < sample_input.txt`. Files it writes land in the current folder, not a
  sandbox: the tutorial's `.gitignore` lists `minesweeper.log` and `logs.zip` for that reason.

## Test rigs: an executable linked to the code as a library

Build the code under test as a library target, and the rig as an executable that links it:
```cmake
add_library(supermarket STATIC ${supermarket_sources})
target_include_directories(supermarket PUBLIC src)

# The test rig that TextTest runs, with the other code it needs to test the production code
add_executable(supermarket_test_rig
    test/test_rig.cpp
    test/csv_file.cpp test/csv_file.h
    test/fake_catalog.cpp test/fake_catalog.h
    test/receipt_printer.cpp test/receipt_printer.h)
target_link_libraries(supermarket_test_rig PRIVATE supermarket)

add_texttest(supermarket_receipt sr)
```
```
# The System Under Test: the test rig, which drives the production code
executable:${TEXTTEST_ROOT}/../../../build/bin/supermarket_test_rig
```
- **Link statically** (as here) and the rig is one self-contained file: no library search path to set
  for the tests. With a shared library, the rig needs to find it at run time (`RPATH`, which CMake
  sets for the build tree by default on macOS/Linux; on Windows the `.dll` must be next to the
  `.exe`, which the shared `RUNTIME_OUTPUT_DIRECTORY` above does). Shared libraries not tried.
- **The rig is a `main`** in `test/test_rig.cpp`: it reads its data files from its working folder
  (the sandbox) by relative name, treats a missing file as empty, calls the real code, and prints the
  result to `std::cout`. It makes no assertions. See SKILL.md, "A test rig for library code". Test
  doubles (`FakeCatalog`), the csv reader and the printer (`ReceiptPrinter`) are in the rig target
  too, not the library.
- **A project already split into a library and a thin `main`** needs only the extra executable. If
  everything is in one executable target, splitting off a library is a change to the build: ask the
  user first.

## Printers (collate scripts)

A printer only the tests need is its own small executable, built with the rest. `log_dump` writes
`logs.zip`, and `read_dump` (`test/read_dump.cpp`, linking the same zip library, miniz, fetched with
`FetchContent`) lists it:
```cmake
add_executable(read_dump test/read_dump.cpp)
target_link_libraries(read_dump PRIVATE miniz)
```
```
# Check what's in the archive the program made, using read_dump, from test/read_dump.cpp
[collate_file]
dump:logs.zip
[end]

[collate_script]
dump:${TEXTTEST_ROOT}/../../../build/bin/read_dump
[end]

[run_dependent_text]
dump:{INTERNAL writedir}
[end]
```
- **A native printer runs directly**: no interpreter word in the command. On Windows it needs `.exe`
  as well, like the `executable` line.
- `read_dump` prints `found dump: <path>` and then `<name> <size>` per entry. The path is the
  sandbox's, so the `{INTERNAL writedir}` filter (no `{REPLACE}`) deletes that line when comparing.
- The collate command is split on whitespace, so the path can't contain spaces.
- C++ has no zip, JSON or image reading in its standard library, so a printer often needs a
  dependency. A Python printer (`dump:python ${TEXTTEST_ROOT}/read_dump.py`) avoids that, if Python
  is on every machine that runs the tests; the C++ tutorial uses miniz because the program itself
  needs it anyway.
- Third-party code built in the project (here miniz) can add compiler warnings of its own; the
  tutorial clears its target's `COMPILE_OPTIONS` so only the project's own warnings show.

## Checking what the tests catch: variants of the code

`supermarket_receipt` has buggy copies of a few `.cpp` files in `src/exercise1` … `src/exercise6`
(each holds only the files that variant changes, and never headers, so includes don't need to
change), and a cache variable swaps them in:
```cmake
set(EXERCISE "" CACHE STRING "Supermarket Receipt: the number of the variant of the code to build, from src/exercise<N>. Empty for the normal code")
if(NOT EXERCISE STREQUAL "")
    set(exercise_dir ${CMAKE_CURRENT_SOURCE_DIR}/src/exercise${EXERCISE})
    if(NOT IS_DIRECTORY ${exercise_dir})
        message(FATAL_ERROR "No such exercise: there is no folder ${exercise_dir}")
    endif()
    file(GLOB replaced_files RELATIVE ${exercise_dir} ${exercise_dir}/*)
    foreach(file IN LISTS replaced_files)
        list(TRANSFORM supermarket_sources REPLACE "^src/${file}$" "src/exercise${EXERCISE}/${file}")
    endforeach()
endif()
```
`cmake ../build -DEXERCISE=3`, then `cmake --build ../build`. **A cache variable stays set** in the
build folder until cleared (`cmake ../build -DEXERCISE=`), unlike a Gradle or MSBuild property given
for one build; forget it and every later run tests the buggy code. An IDE with its own build folder
builds the normal code there but writes to the same `build/bin`, so whichever built last is tested.
The same trick checks that a suite catches a deliberate bug (SKILL.md, "Check it really works").

## C++-specific output to watch

- **Crashes aren't portable.** An uncaught exception calls `std::terminate`: the message on stderr
  depends on the standard library (`libc++abi: terminating due to uncaught exception of type
  std::invalid_argument: Not a credit card number: 'abc'` with Apple clang; something else with
  libstdc++; nothing with MSVC), and the process is killed by SIGABRT: TextTest records **exit code
  `-6`** on macOS (a shell shows 134), Windows gives 3. So an approved crash fails on another compiler
  or OS. Better: the program catches expected errors, prints a one-line message and returns an exit
  code from `main`. The tutorial leaves its crashes raw and approves none of them.
- **Undefined behaviour differs by platform.** Integer division by zero traps (SIGFPE) on x86 but
  returns 0 on arm64; an out-of-range index or uninitialised variable can print anything. An approved
  result that depends on it may pass on one machine and fail on another, or change with the
  optimisation level. Treat a test whose output changes between Debug and Release as a bug in the
  program, not a filter to write. (The tutorial's `exercise1` variant throws `std::domain_error("/ by
  zero")` instead of dividing by zero, so it crashes the same way everywhere.)
- **Numbers**: `std::fixed << std::setprecision(2)` on a stream gives `1234.50` on every machine, as
  long as the program stays in the "C" locale (the default). A program that calls
  `std::locale::global(std::locale(""))` or `setlocale(LC_ALL, "")` formats as the user's region
  instead (`1234,50`), and results approved on one machine fail on another: pin `LC_ALL` in
  `environment.<app>` (macOS/Linux only), or have the program use the classic locale for output
  meant for machines (a change to the program: ask the user). Not tried in the tutorial.
- **Default float formatting** prints the shortest form: `10` for `10.0`, `0.99` for 0.99, where Java
  prints `10.0`. `std::to_string(10.0)` gives `10.000000`. Pick one on purpose in a printer.
  `0.5 * 1.99` rounds to `0.99` with `setprecision(2)`, as in C# and Python (Java gives `1.00`). Only
  matters when porting a suite between languages: approve each language's own results.
- **Unordered containers**: `std::unordered_map`/`unordered_set` iteration order differs between
  standard libraries and can change with the number of elements. Print from `std::map`/`std::set`,
  or sort first. The tutorial's supermarket keys its discounts by `Product` in a `std::map` for that
  reason.
- **Interleaving with child processes**: `std::cout` is buffered. A program that runs another
  command (`std::system("diff ...")`, as `search_replace` does) must flush first, or the child's
  output comes out before text the program printed earlier. With `std::endl` or an explicit
  `std::cout.flush()` before the call, the order is stable.
- **Logging**: no standard logger. The tutorial's ACME writes a hand-made timestamped line to
  `std::cout` with `std::endl` after each message (so lines appear in order, even if it's killed), and
  its config filters the timestamp and process id:
  ```
  [run_dependent_text]
  stdout:^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3}{REPLACE timestamp}
  stdout:(process_id)=\d+{REPLACE \1=1234}
  ```
  A logging library (spdlog, glog) writing asynchronously or from another thread can reorder or lose
  lines: log to a file and collate it, or make it synchronous in the tests.
- **Build-time paths**: `__FILE__`, `std::source_location` and `assert` messages contain the path
  the code was compiled from (absolute with most CMake setups). Filter them like sandbox paths, or
  don't print them.
- **Compiler warnings** go to the build's output, not the program's, so they never reach a test. But
  a build that fails leaves the old binary in place, and TextTest then tests that. Check the build
  succeeded before reading results.
- **Exit codes**: the value returned from `main`, or `std::exit(n)`.
- **Line endings**: on Windows, `std::cout` in text mode turns `\n` into `\r\n`. Not checked how
  that compares with results approved on macOS/Linux. Files the program reads or rewrites should be
  opened in binary mode if their own line endings must be kept (`search_replace` does).

## Known gaps

- Windows/MSVC and Linux/GCC: the tutorial has only been run on macOS (arm64, Apple clang 16, CMake
  4.x). The `.exe` instruction, the `NUL` stdin for CTest, the crash message and exit code, and the
  Xcode generator haven't been checked.
- Debug and Release side by side (a version per configuration with separate output folders) hasn't
  been tried; the tutorial builds Debug only.
- Other build systems (Make without CMake, Meson, Bazel): the same ideas apply (a fixed output path,
  a target that builds then runs `texttestc` with empty stdin); unchecked.
- Running the suite from an IDE's test runner: CLion and VS Code list CTest tests, so the
  `add_texttest` tests should show up there; not tried.
- C and other native languages (Rust, Go) should work the same way: a built binary as the
  `executable`, no interpreter; unchecked.
