---
name: texttest-config-module
description: Change what TextTest itself does for one suite by writing a config module - a Python file named by config_module in the config file, whose getConfig returns a subclass of TextTest's own configuration. Use when the config file, the test rig, filters and collate scripts can't do what's needed - adding options or GUI fields to the Running tab, putting variables into each test's environment depending on those options, changing which result files count as missing or different, running each test differently - and when reading, fixing or extending a suite's existing config module (a texttest_config_modules folder, or config_module in the config). Not for ordinary settings (texttest-commandline) or for the rig that runs the program (texttest-design).
---

# Write a config module

TextTest has two parts: a core that reads the suite's folders and files, and a **configuration** that
does the work: runs each test, filters and compares the results, builds the GUI's options. The
configuration is a Python class, chosen by the config file entry `config_module`. A suite can name
a module of its own whose class extends TextTest's, to change one thing and keep the rest.

## Try everything else first

A config module ties the suite to TextTest's internals. Its API isn't documented (the 4.5 docs stop
at "To be continued"), it can break between TextTest versions, and anyone running the suite needs
to know it's there. Most needs have a simpler answer:

| Need | Simpler answer |
|---|---|
| A setting per environment or machine | versions, `.posix`/`.nt` config files (texttest-versions) |
| Starting servers, databases, browsers before the program | the test rig (texttest-design) |
| Ignoring text that changes every run | `[run_dependent_text]` (texttest-commandline) |
| Turning a binary or HTML file into text | `[collate_script]` (texttest-commandline) |
| Choosing tests per CI job | batch sessions and filters (texttest-ci) |
| A variable in every test's environment | an `environment.<app>` file in the suite folder (texttest-commandline) |

Write a config module only when the answer needs TextTest to behave differently: new command-line
options or GUI fields, environment variables that depend on them, or a different rule for which
result files count. The worked example is the one real module these skills know of,
[`newsletter_config.py`](https://github.com/texttest/newsletter-microservices/blob/main/texttest/texttest_config_modules/newsletter_config.py)
in newsletter-microservices (texttest-microservices, "Choosing which services run").

## Where it goes and how TextTest finds it

```
config_module:newsletter_config
```
- Put the module in a folder **`texttest_config_modules`** next to the config file (any folder
  TextTest reads config from). TextTest adds that folder to `sys.path` itself. A module anywhere on
  `PYTHONPATH` works too, but then it isn't checked in with the suite.
- The module must have a function **`getConfig(optionMap)`** that returns the configuration object.
- Errors (`testmodel.py`, TextTest 4.5):
  - `could not find config_module 'x'`: no such module on the path; check the folder name.
  - `module 'x' is not intended for use as a config_module`: it has no `getConfig`.
  - `config_module 'x' contained errors and could not be imported`: an exception in the module,
    printed above the message.
- `texttestc -a <app> -help` prints the configuration's description (`printHelpDescription`): override
  it to say what the module changes.
- The GUI looks for `<config_module>_gui` with an `InteractiveActionConfig` for extra GUI actions
  (`interactive_action_module`). It's optional: if it's missing, TextTest uses the default actions.

## Extend `QueueSystemConfig`, not `default.Config`

The default `config_module` is **`queuesystem`** on any machine with more than one CPU, and
`default` only on a single-CPU machine (`getDefaultConfigModule`). `queuesystem` is what runs tests
in parallel, in separate processes. A module extending `default.Config` therefore turns parallel
runs off without saying so. Extend `queuesystem.QueueSystemConfig`, as newsletter does:
```python
from texttestlib.queuesystem import QueueSystemConfig
from texttestlib.default import comparetest, sandbox

def getConfig(optionMap):
    return NewsletterConfig(optionMap)

class NewsletterConfig(QueueSystemConfig):
    ...
```
Call the parent's method in every override, and change only what you need.

## The hooks

All from the TextTest 4.5 source; newsletter uses the first four.

### Adding options: `addToOptionGroups`

```python
def addToOptionGroups(self, apps, groups):
    QueueSystemConfig.addToOptionGroups(self, apps, groups)
    for group in groups:
        if group.name.startswith("Basic"):     # the GUI's Running tab, "Basic" section
            group.addOption("users", "Users Service", "/path/to/users",
                            possibleValues=["/path/to/users", ""],
                            description="...")
```
- The key (`"users"`) is also the command-line option: `-users <value>`.
- Read it with `self.optionValue("users")` in the configuration, or `test.app.optionValue("users")`
  from a test.
- **The default only fills in the GUI field.** On the command line an option not given is `""`
  (`optionValue`). So a suite run from the command line with no options gets none of the defaults.
  Either handle `""` as "use the default" in the module, or make the rig fail loudly when it gets
  nothing. Newsletter does neither, so `texttestc -a news -con` starts no services and passes every
  test in a second (texttest-running-tests, "Options a suite adds").
- To hide options the suite doesn't use, remove them from the group (`group.options.pop("c")`).

### Passing options to parallel runs: `getSlaveSwitches`

Tests run in other processes, which get only the options listed here. **Add every option you
added**, or the field is set in the GUI but empty where the tests run:
```python
def getSlaveSwitches(self):
    return ["users", "newsletter", "greeting"] + QueueSystemConfig.getSlaveSwitches(self)
```

### The test's environment: `getEnvironmentCreator`

Return a subclass of `sandbox.TestEnvironmentCreator` and override `getVariables(allVars)`, which
returns `(variables, properties)`. Add variables before calling the parent, so later ones can refer
to them, and return yours as well:
```python
class TestEnvironmentCreator(sandbox.TestEnvironmentCreator):
    def getVariables(self, allVars):
        extra = []
        if self.topLevel():                       # once, on the root suite, inherited below
            value = self.test.app.optionValue("users")
            if value:
                extra.append(("SVC_USERS", value))
        parentVars, props = sandbox.TestEnvironmentCreator.getVariables(self, extra + allVars)
        return parentVars + extra, props
```
The rig then reads `SVC_USERS` like any other variable.

### Which files count: `getTestComparator`

Return `comparetest.MakeComparisons` with your own `TestComparison` class. Its
`createFileComparison(test, stem, standardFile, tmpFile)` is called for every result file;
returning `None` leaves the file out of the comparison altogether. Newsletter uses it to hide
missing files from services that weren't run:
```python
def getTestComparator(self):
    return comparetest.MakeComparisons(testComparisonClass=MyComparison,
                                       enableColor="zen" in self.optionMap)

class MyComparison(comparetest.TestComparison):
    def createFileComparison(self, test, stem, standardFile, tmpFile):
        if tmpFile is not None or self.expected(test, stem):
            return comparetest.TestComparison.createFileComparison(self, test, stem, standardFile, tmpFile)
```
- **Hiding a missing file hides a real failure too.** Hide only what the options say can't be there,
  and treat "no options given" as "nothing can be hidden", not as "everything can".
- A hidden file isn't changed on approval: the approved file stays as it was.

### Running each test differently: `getTestRunner`

Returns the action that runs one test (default: `default.RunTest()`). Override to wrap it. It's the
deepest hook here: prefer the rig, which can do anything before and after the program.

### New config entries: `setApplicationDefaults`

To let the config file set something the module reads, declare it with a default, so that TextTest
accepts the key:
```python
def setApplicationDefaults(self, app):
    QueueSystemConfig.setApplicationDefaults(self, app)
    app.setConfigDefault("services_dir", "", "Folder holding the services")
```
Read it with `app.getConfigValue("services_dir")`. (From the source, not tried.)

## Checking a config module

- `texttestc -a <app> -help`: the module loads, and its description prints.
- Run the whole suite with and without the new options from the command line, and check how long
  it takes: a suite that suddenly passes in a second has lost its options (see above).
- Run it in the GUI, and with tests in parallel: an option missing from `getSlaveSwitches` shows up
  only there.
- For a comparator change, make one test fail on purpose in a file the module might hide, and check
  it still fails.
- Pin or note the TextTest version the module was written against, and re-check it after
  upgrading TextTest.

## Not yet checked

`setApplicationDefaults`, `getTestRunner`, `printHelpDescription` and the `_gui` module are from the
TextTest 4.5 source only. Everything else is as newsletter-microservices uses it.
