---
name: texttest-mock-python
description: Record and replay calls a Python program under TextTest makes into a module, function or class - a library such as requests or smtplib, a web API client, a database or catalogue class - with CaptureMock's [python] interception. Use when a Python program's tests depend on a web service, an email server, an API needing credentials or anything else reached through Python code rather than a separate command; when choosing between intercepting a whole library and your own client function or class; when reading or editing pythonmocks files (<-PYT:, ->RET:, Instance(...)); or when replay fails or reports missing pythonmocks. The general CaptureMock workflow (record, approve, replay, mixed mode, editing recordings) is in texttest-setup-capturemock; for external programs use texttest-mock-commands.
---

# Record and replay Python calls with CaptureMock

For a program written in Python, CaptureMock can replace a module, a function or a class with a
stand-in that records each call and what it returned, and replays the returns later. Use it for
anything reached through Python code rather than a separate command: HTTPS APIs (`requests`, `urllib`),
email (`smtplib`), cloud SDKs, a database. Command-line interception can't see these.

The general workflow (setting up, recording, approving, replaying, mixed mode, making scenarios by
editing recordings) is in **texttest-setup-capturemock**. Worked examples, from
[texttest/tutorial_mocking_dependencies](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests):
[`petstore`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/petstore)
(`requests`, with failure scenarios made by editing the recording) and
[`ci_script`](https://github.com/texttest/tutorial_mocking_dependencies/tree/with_tests/ci_script)
(`smtplib`, added in mixed mode).

## CaptureMock must load inside the program

Command-line interception happens outside the program; Python interception happens inside it. So:
- **CaptureMock must be importable by the program's own Python**, e.g. a dev dependency of the
  project (`uv add --dev capturemock`), as well as by TextTest.
- **The program must run in that Python.** With uv, the tutorial configs use
  ```
  interpreter:uv run --quiet --project ${TEXTTEST_ROOT}
  ```
  (point `--project` at the folder with `pyproject.toml`). A build-and-test script can check it before
  starting TextTest: `uv run python -c "import capturemock"`.
- TextTest puts a `sitecustomize.py` on `PYTHONPATH` that calls `capturemock.process_startup()` when
  Python starts; you don't need to write one. That works through `uv run` too.

**Symptom when it doesn't load:** replay reports "missing results for pythonmocks", and the real
service was called. Don't approve that: it deletes the recording (see texttest-setup-capturemock).

## Choose what to intercept

The `intercepts` line in the `[python]` section can name a whole module (`requests`), one function
(`mypackage.api_client.fetch_record`) or one class
(`mypackage.catalogue.airtable_catalogue.AirtableCatalogue`). The choice decides what the recording
looks like and what it ties the tests to:

| Intercept | Good for | Cost |
|---|---|---|
| **A whole library module** (`requests`, `smtplib`) | Code you can't or won't change; a quick start, as in the tutorial | The recording follows the library's internals (`CaseInsensitiveDict.__getitem__`, every attribute read), and holds everything that came back: the petstore recording is 126 lines, almost all of them one JSON document |
| **Your own function** (`fetch_record`) | A program with a small client function at the boundary | Needs such a function; values passed in and out must have a usable `repr` |
| **Your own class** (`AirtableCatalogue`) | A boundary with several operations behind one interface | Same, plus the class rules below |

Prefer intercepting your own small boundary when the program has one (or adding one is a small,
agreed change): the recording then says what the program asked for in its own terms, and doesn't
change when the library is upgraded. Intercept the library when the code mustn't change, or as a
first step.

## A whole module

```
[python]
intercepts = smtplib
```

It catches every way the program reaches the module, including `from smtplib import SMTP` (recorded
as `smtplib.SMTP()`). The recording, from the CI tutorial's failing-build test:

```
<-PYT:import smtplib
<-PYT:smtplib.__name__
->RET:'smtplib'
<-PYT:smtplib.__path__
->RET:raise AttributeError("module 'smtplib' has no attribute '__path__'")
<-PYT:smtplib.SMTP()
->RET:Instance('SMTP', 'smtp1')
<-PYT:smtp1.connect('localhost', 8025)
->RET:(220, b'localhost Python SMTP 1.4.6')
<-PYT:smtp1.sendmail('ci_user@localhost', 'ci_user', ('From: ci_user@localhost\n'
 'To: ci_user\n'
 'Subject: The build is broken - please check!\n'
 ...))
->RET:{}
<-PYT:smtp1.quit()
->RET:(221, b'Bye')
```

- `<-PYT:` is a call or attribute read the program made, `->RET:` what came back, as a Python
  expression.
- `Instance('SMTP', 'smtp1')` is an object CaptureMock fakes for you; later lines use its name
  (`smtp1.connect(...)`). A second object is `smtp2`, and so on.
- `->RET:raise ...` records an exception, which is raised again on replay.
- Long values are split over several lines, like Python's `pprint`.
- The first lines (`import`, `__name__`, `__path__`) come from importing the module. **Every test
  recorded after the intercept was added gets them**, even one that never sends an email (the CI
  tutorial's `BuildWorks/pythonmocks.ci` holds only these lines). A test that was never re-recorded
  has no `pythonmocks` file and is unaffected.
- The recording checks the arguments too: here, the full text of each email. That's often the most
  useful part of the test.

## One function

```
[python]
intercepts = mypackage.api_client.fetch_record
```

- **It replaces the module with a stand-in when it's imported**, so it intercepts calls from *other*
  modules (`from mypackage.api_client import fetch_record`), not calls within the same module. Pick a
  function that the code you're testing calls from outside its module.
- The call is recorded with its arguments' `repr`, e.g.
  `<-PYT:mypackage.api_client.fetch_record(VideoId(prefix='AD', ...), whole_table=True)`, and the
  return value as `->RET:` (a Python literal).
- Tests that don't call the function are unaffected, so the rc file can stay in the suite's top folder.

## One class

```
[python]
intercepts = mypackage.catalogue.airtable_catalogue.AirtableCatalogue
```

records each call to the object's methods, e.g. `find(...)`, and what came back. Give the program a
small interface (e.g. a `VideoCatalogue` protocol) with that class as the one real implementation, so
the boundary CaptureMock replaces is clear. Points that mattered:
- **Values that cross the boundary need a `repr` that evaluates back to the object, with full module
  names** (e.g. `mypackage.catalogue.VideoRecord(...)`): on replay CaptureMock evaluates the recorded
  text. A dataclass's default `repr` lacks the module, so override it.
- **Constructing the class takes no secrets**, and it loads the token inside each call (see below).
- **Don't make the class subclass a `typing.Protocol`:** CaptureMock then tries to build its replay
  class with the protocol as a base, and fails. Structural typing doesn't need the subclass.

## Keep secrets out of the recording

Every argument is recorded. **Pick a function or class whose arguments contain no secrets**: if it
loads the API token itself, the token never reaches the recording, and on replay the function isn't
run, so no token is needed. Prove it: replay with an invalid token set, which a real call would reject.
With a whole library intercepted, headers you pass (e.g. `Authorization`) *are* recorded; check the
recording before committing it.

Read the recording before approving for other private data too: whatever the API returned (private
links, names), and values the program took from the environment, such as `$USER` in email addresses
(see texttest-setup-capturemock for fixing those).

## Editing a recording to make a scenario

Change a `->RET:` value in a copy of a recorded test to get an outcome the real service won't give
(see texttest-setup-capturemock). In Python recordings, also delete the calls the program will no
longer make: in the petstore `not_json` test, `Content-Type` became `'text/html'`, so the program
never reads the body, and the `<-PYT:response1.text` line and its long `->RET:` were deleted. The
recording then ends at:
```
<-PYT:caseinsensitivedict1.__getitem__('Content-Type')
->RET:'text/html'
```

## Across platforms

A recording made on Windows replays on macOS with no change. Values in it that came from the machine
(paths in error messages, compiler output, user names) still need filtering or fixing like any other
result: `pythonmocks:{INTERNAL writedir}{REPLACE <sandbox>}`, or a `*:` filter for every file.
