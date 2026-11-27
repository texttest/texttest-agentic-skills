# TextTest Skills

Agentic skills for working with [TextTest](https://texttest.org) and related tools.

| Skill | For |
|---|---|
| `texttest-install` | Installing TextTest and CaptureMock on Windows, macOS or Linux, and checking they work |
| `texttest-design` | Designing the tests: one act per test, scenarios and test data, test rigs for code without a command line, isolating from the machine, printers for binary output, filtering, reading a set of failures, passing on several platforms |
| `texttest-commandline` | The files, config and commands for testing command-line scripts (Python-focused, but mostly language-agnostic): options, stdin, environment, test data, filters, collating, running and approving |
| `texttest-setup-capturemock` | Mocking a program's dependencies with CaptureMock: whether it's worth it, what to intercept, recording, approving and replaying, mixed mode, editing recordings to make new scenarios, versions |
| `texttest-mock-commands` | Replacing external programs (git, curl, ffmpeg, ...): CaptureMock `[command line]` interception, `externalmocks`, files and folders the command changes, and hand-written fake programs on PATH |
| `texttest-mock-python` | Replacing Python modules, functions and classes (requests, smtplib, an API client) with CaptureMock `[python]` interception, and reading `pythonmocks` |
| `texttest-performance` | Checking CPU time, memory and other figures the program reports, with tolerances: measuring, extracting from output, minimums, which machines measure, approving averages, and the batch HTML report over time |
| `texttest-video-editing` | Testing video and audio editing programs (ffmpeg-based): small test clips, keeping ffmpeg's stderr meaningful, and a printer that prints a rendered video as text, tuned to pass across platforms and ffmpeg versions |

Many of the examples in the skills come from the TextTest tutorial, [texttest/tutorial_part1](https://github.com/texttest/tutorial_part1) (finished tests on the `with_tests` branch). The mocking examples come from [texttest/tutorial_mocking_dependencies](https://github.com/texttest/tutorial_mocking_dependencies) (finished tests on the `with_tests` branch). The performance examples come from [texttest/tutorial_performance](https://github.com/texttest/tutorial_performance) (finished config on the `sample_solution` branch).
