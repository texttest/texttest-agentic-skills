# TextTest Skills

Agentic skills for working with [TextTest](https://texttest.org) and related tools.

| Skill | For |
|---|---|
| `texttest-install` | Installing TextTest and CaptureMock on Windows, macOS or Linux, and checking they work |
| `texttest-design` | Designing the tests: one act per test, scenarios and test data, test rigs for code without a command line, isolating from the machine, printers for binary output, filtering, reading a set of failures, known bugs, passing on several platforms |
| `texttest-commandline` | The files, config and commands for testing command-line scripts (Python-focused, but mostly language-agnostic): options, stdin, environment, test data, filters, collating, running and approving |
| `texttest-setup-capturemock` | Mocking a program's dependencies with CaptureMock: whether it's worth it, what to intercept, recording, approving and replaying, mixed mode, editing recordings to make new scenarios, versions |
| `texttest-mock-commands` | Replacing external programs (git, curl, ffmpeg, ...): CaptureMock `[command line]` interception, `externalmocks`, files and folders the command changes, and hand-written fake programs on PATH |
| `texttest-mock-python` | Replacing Python modules, functions and classes (requests, smtplib, an API client) with CaptureMock `[python]` interception, and reading `pythonmocks` |
| `texttest-mock-http` | Testing an HTTP service (any language): recording requests through CaptureMock's HTTP proxy (e.g. from Swagger UI), replaying them against the real service, the test rig, reading and hand-writing `httpmocks` |
| `texttest-microservices` | Testing several HTTP services that call each other: a CaptureMock proxy on every service-to-service connection, starting the system in dependency order on free ports, running only some services and replaying the rest, reading `<client>-<server>-mocks` |
| `texttest-dbtext` | Testing a program that uses a database (MongoDB, MySQL/MariaDB): a private database per test loaded from JSON files, per-test overrides, `db_*_updated` results, and making new starting states with a database setup run |
| `texttest-performance` | Checking CPU time, memory and other figures the program reports, with tolerances: measuring, extracting from output, minimums, which machines measure, approving averages, and the batch HTML report over time |
| `texttest-video-editing` | Testing video and audio editing programs (ffmpeg-based): small test clips, keeping ffmpeg's stderr meaningful, and a printer that prints a rendered video as text, tuned to pass across platforms and ffmpeg versions |

Many of the examples in the skills come from the TextTest tutorial, [texttest/tutorial_part1](https://github.com/texttest/tutorial_part1) (finished tests on the `with_tests` branch). The mocking examples come from [texttest/tutorial_mocking_dependencies](https://github.com/texttest/tutorial_mocking_dependencies) (finished tests on the `with_tests` branch). The HTTP and database examples come from [texttest/VendingMachineService](https://github.com/texttest/VendingMachineService) (tests in `IntegrationTests/`) and [texttest/restful-booker](https://github.com/texttest/restful-booker) (tests in `integration_tests/` on the `with_texttests` branch). The microservices examples come from [texttest/newsletter-microservices](https://github.com/texttest/newsletter-microservices) (tests in `texttest/`), which is also the MySQL/MariaDB example. The performance examples come from [texttest/tutorial_performance](https://github.com/texttest/tutorial_performance) (finished config on the `sample_solution` branch).
