# TextTest Skills

Agentic skills for working with [TextTest](https://texttest.org) and related tools.

| Skill | For |
|---|---|
| `texttest-install` | Installing TextTest and CaptureMock on Windows, macOS or Linux, and checking they work |
| `texttest-running-tests` | Running existing tests as an agent: the right command without opening the GUI or hanging at a prompt, project scripts, selecting tests, reading results and diffs in the kept sandbox, sorting failures, approving within the user's policy, and what to report to the user |
| `texttest-design` | Designing the tests: which interface each suite tests through (and when an HTTP suite is the wrong level), one act per test, scenarios and test data, test rigs for code without a command line, isolating from the machine, printers for binary output, filtering, reading a set of failures, known bugs, passing on several platforms |
| `texttest-commandline` | The files, config and commands for testing command-line programs in any language: starting the program, building first, test rigs, options, stdin, environment, test data, filters, collating, running and approving. Shared concepts in `SKILL.md`, one file per language (Python, Java, C#, C++) |
| `texttest-setup-capturemock` | Mocking a program's dependencies with CaptureMock: whether it's worth it, what to intercept, recording, approving and replaying, mixed mode, editing recordings to make new scenarios, versions |
| `texttest-mock-commands` | Replacing external programs (git, curl, ffmpeg, ...): CaptureMock `[command line]` interception, `externalmocks`, files and folders the command changes, and hand-written fake programs on PATH |
| `texttest-mock-python` | Replacing Python modules, functions and classes (requests, smtplib, an API client) with CaptureMock `[python]` interception, and reading `pythonmocks` |
| `texttest-mock-http` | Testing an HTTP service with an API that other programs call (any language; not a server-rendered web application, which belongs in `texttest-webgui`): recording requests through CaptureMock's HTTP proxy (e.g. from Swagger UI), replaying them against the real service, the test rig, reading and hand-writing `httpmocks` |
| `texttest-microservices` | Testing several HTTP services that call each other: a CaptureMock proxy on every service-to-service connection, starting the system in dependency order on free ports, running only some services and replaying the rest, reading `<client>-<server>-mocks` |
| `texttest-webgui` | Testing a web application through its HTML GUI, including a server-rendered one (Spring MVC, Django, Rails) started by the rig for each test: a Selenium test rig, use cases built from step definitions, saving pages at checkpoints and printing them as ASCII art with html2ascii (uitext), what the printout does and doesn't show, watching a test in a visible browser |
| `texttest-spreadsheet` | Checking .xlsx files a program writes: printing them with xlsx2ascii (uitext), reading the grid and style legend, what it doesn't show (formula results, number formats, merged and hidden cells), a wrapper (`print_xlsx.py`) that works around its crashes |
| `texttest-database` | Testing a program that uses a database (MongoDB, MySQL/MariaDB, SQLite, SQL Server): a private database per test loaded from JSON files, per-test overrides, created/updated/deleted results, getting primary keys right, making new starting states (by hand, from an existing database, or with a database setup run), and running one suite on two databases. Shared concepts in `SKILL.md`, one file per database |
| `texttest-versions` | Running one suite in variants: versions and base versions, the OS version TextTest adds itself (`home_operating_system`, `.posix`/`.nt` files), approving into the right version, one suite on several platforms, checkouts |
| `texttest-ci` | Unattended runs on CI: batch mode, exit codes, JUnit/TRX results, keeping sandboxes as artifacts, choosing what a session runs, time limits, parallel runs, the historical HTML report |
| `texttest-performance` | Checking CPU time, memory and other figures the program reports, with tolerances: measuring, extracting from output, minimums, which machines measure, approving averages, and the batch HTML report over time |
| `texttest-video-editing` | Testing video and audio editing programs (ffmpeg-based): small test clips, keeping ffmpeg's stderr meaningful, and a printer that prints a rendered video as text, tuned to pass across platforms and ffmpeg versions |

The examples in the skills come from these public repositories:

| Repository | Examples of | Where the tests are |
|---|---|---|
| [texttest/tutorial_part1_python](https://github.com/texttest/tutorial_part1_python) | The TextTest tutorial: many of the general examples | [`with_tests` branch](https://github.com/texttest/tutorial_part1_python/tree/with_tests) |
| [texttest/tutorial_part1_java](https://github.com/texttest/tutorial_part1_java) | The same tutorial in Java, built with Gradle | [`with_tests` branch](https://github.com/texttest/tutorial_part1_java/tree/with_tests) |
| [texttest/tutorial_part1_csharp](https://github.com/texttest/tutorial_part1_csharp) | The same tutorial in C#, built with the `dotnet` CLI | [`with_tests` branch](https://github.com/texttest/tutorial_part1_csharp/tree/with_tests) |
| [texttest/tutorial_part1_cpp](https://github.com/texttest/tutorial_part1_cpp) | The same tutorial in C++, built with CMake | [`with_tests` branch](https://github.com/texttest/tutorial_part1_cpp/tree/with_tests) |
| [texttest/tutorial_mocking_dependencies](https://github.com/texttest/tutorial_mocking_dependencies) | Mocking with CaptureMock | [`with_tests` branch](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests) |
| [texttest/VendingMachineService](https://github.com/texttest/VendingMachineService) | HTTP services and databases | [`IntegrationTests/`](https://github.com/texttest/VendingMachineService/tree/main/IntegrationTests) |
| [texttest/restful-booker](https://github.com/texttest/restful-booker) | HTTP services and databases | [`integration_tests/` on the `with_texttests` branch](https://github.com/texttest/restful-booker/tree/with_texttests/integration_tests) |
| [texttest/newsletter-microservices](https://github.com/texttest/newsletter-microservices) | Microservices; MySQL/MariaDB | [`texttest/`](https://github.com/texttest/newsletter-microservices/tree/main/texttest) |
| [texttest/BeeFriendly](https://github.com/texttest/BeeFriendly) | Web GUI; a second microservices example | [`texttest/`](https://github.com/texttest/BeeFriendly/tree/master/texttest) |
| [texttest/tutorial_database](https://github.com/texttest/tutorial_database) | SQLite and SQL Server | [`with_tests` branch](https://github.com/texttest/tutorial_database/tree/with_tests) |
| [emilybache/spring-petclinic](https://github.com/emilybache/spring-petclinic) | A Spring Boot web application with Thymeleaf pages, built with Gradle: a Java test rig, browser tests that start the application for each test, MariaDB; and an HTTP-level suite that was dropped as the wrong level | [`src/test/texttest/`](https://github.com/emilybache/spring-petclinic/tree/main/src/test/texttest); the dropped suite [in history](https://github.com/emilybache/spring-petclinic/tree/9309c757b1e260c4c623ea3d1cb6dcbf37d83436/src/test/texttest/web) |
| [texttest/tutorial_performance](https://github.com/texttest/tutorial_performance) | Performance | Finished config on the [`sample_solution` branch](https://github.com/texttest/tutorial_performance/tree/sample_solution) |
