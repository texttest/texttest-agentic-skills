---
name: texttest-microservices
description: Test a system of several HTTP services that call each other (microservices, in any language) with TextTest and CaptureMock - every test starts the whole system on free ports, with a CaptureMock proxy on each service-to-service connection that records the traffic between them, so each test shows what each service asked the others and what they answered. Any service can then be left out and replayed from those recordings, to test one service alone, faster, with failures pointing at the service that changed. Use when the program under test is several services rather than one; when writing the test rig that starts them in dependency order and wires them together through proxies; when choosing which services run for real; when reading <client>-<server>-mocks files; when tracing headers (OpenTelemetry traceparent, Jaeger uber-trace-id) make every recording differ; when a system so far tested only through its web GUI should get service-level tests. Testing a single HTTP service is texttest-mock-http; a service's database is texttest-database; driving the web front end is texttest-webgui.
---

# Test a microservices system by recording the traffic between services

**texttest-mock-http** tests one service: CaptureMock plays the client, sends recorded requests to
the real service, and TextTest compares the responses. A microservices system is the same thing
repeated: a public service that calls other services, which may call others. So put a CaptureMock
proxy **on every connection between two services**, not only in front of the public one. Then:

- every test records, as text, each request one service makes to another and the answer it got,
  and TextTest compares all of them. A change shows up on the connection it affects.
- any service can be **left out of a run**. Its proxies then replay its recorded answers to the
  services that call it, and replay its recorded requests to the services it calls. You can test
  one service alone against the recordings the whole system made, without starting the rest.

Read **texttest-mock-http** first: the rc file, the `<-CLI:`/`->SRV:` format, free ports,
waiting for start-up, recording from Swagger UI and hand-writing requests all work the same way here.
This skill covers what's different when there are several services.

## Worked example

[texttest/newsletter-microservices](https://github.com/texttest/newsletter-microservices): three
Python Flask (APIFlask) services. `newsletter` has the public endpoint `GET /sayHello/<name>`; it
calls `users` (`GET /getPerson/<name>`, backed by MySQL/MariaDB) and then `greeting`
(`GET /formatGreeting?name=...&title=...`). The tests are in `texttest/` (app name `news`), with
three tests: `AddUser` (new name, stored in the database), `KnownUser` (a name already in the
database gets a longer greeting) and `BadUser` (a blocked name gets a 400 and `greeting` is never
called). The rig is `texttest/fixture.py`. Run `start_texttest.bat` to make the venv and open the
GUI. The examples below come from it.

## How it fits together

```
         replay as client              proxy (record or replay)        real or replayed
client-newsletter-mocks ──> newsletter ──> newsletter-users-mocks ──> users ──> MySQL (dbtext)
                                       └─> newsletter-greeting-mocks ──> greeting
```

One recording file per connection, named `<client>-<server>-mocks.<app>`. The outside world is a
pretend service called `client`, so the public requests are `client-newsletter-mocks.news`. Each
file holds the requests the client service made and the server service's answers, in the
`httpmocks` format:

```
# KnownUser/newsletter-users-mocks.news
<-CLI:GET /getPerson/Charles%20Darwin
--HEA:Accept=*/*
->SRV:200 {"description":"On the origin of species","name":"Charles Darwin","title":"Dr."}

--HEA:Content-Type=application/json
```

All of them are both the test's input and its expected output. For each connection the rig decides:

| Client service | Server service | What the rig does with `<client>-<server>-mocks` |
|---|---|---|
| running | running | a proxy that **records**: forwards to the real server and writes what passed |
| running | left out | a proxy that **replays**: answers from the recorded file, writes what the client sent |
| left out | running | **replays as the client**: sends the recorded requests to the real server, writes its answers |
| left out | left out | nothing; the file isn't produced, and isn't compared |

`client` is never running, so `client-newsletter-mocks` is always replayed into `newsletter` when
it runs. So a full run looks exactly like a texttest-mock-http test of `newsletter`, plus a recording
of every call behind it.

## What each service must do

The rig only works if the services can be **pointed at each other from outside**. In the example
each service, unchanged otherwise, does three things:

1. **Reads each dependency's address from an environment variable**, `<SERVICE>_URL`, with the
   developer's default if it isn't set:
   ```python
   users_url = os.getenv("USERS_URL", 'http://localhost:5001')
   ```
   The rig sets `USERS_URL` to the *proxy's* address, so the service talks to CaptureMock without
   knowing it.
2. **Listens on a free port when asked**, and says where:
   ```python
   port = 0 if "DYNAMIC_PORTS" in os.environ else 5001
   app.run(port=port)              # Flask prints " * Running on http://127.0.0.1:59453"
   ```
   The rig reads the real port from that line. Each test gets fresh ports, so tests can run in
   parallel.
3. **Takes its database name from the environment**, if it has one:
   `db_name = os.getenv("USERS_DB_NAME", "users")`.

The example's rig also **finds the services and their dependencies by reading the source**: a service
is a folder with `src/<name>.py` that mentions `DYNAMIC_PORTS`, and its dependencies are the
`"..._URL"` strings in it. That's neat for a demo and fragile in general (a URL variable read
indirectly is missed). In your own system, list the services and what each calls in the rig or a
small file next to it.

## The test rig

Simplified from `fixture.py`:

```python
testenv = os.environ.copy()
testenv["DYNAMIC_PORTS"] = "1"
replayFile = os.getenv("TEXTTEST_CAPTUREMOCK_REPLAY")       # the public recording, when replaying
replayDir = os.path.dirname(replayFile) if replayFile else None
for service, source, dependencies, schema in services_to_run:   # dependencies first
    if schema:                                   # a private database, see texttest-database
        dbname = service + "db_" + str(os.getpid())
        testenv[service.upper() + "_DB_NAME"] = dbname
        db = MySQL_DBText(dbname)
        db.create(sqlfile=schema, tables_dir=os.path.join("mysqldata", service))
    for dep_var in dependencies:                 # e.g. "USERS_URL"
        start_capturemock(service, dep_var.lower()[:-4], dep_var, testenv, replayDir)
    process = subprocess.Popen([sys.executable, source], stdout=PIPE, stderr=STDOUT, env=testenv)
    pipeThread = PipeReaderThread(process, "Running on", filename=service + "_log.news")
    pipeThread.start()
    url = pipeThread.wait_for_text().split()[-1]
    testenv[service.upper() + "_URL"] = url      # services started later will call this
replay_for_servers(replayDir, testenv)           # the "left out client" rows of the table
db.dumpchanges(table_fn_pattern="db_users_{type}.news", tables_dir="mysqldata/users")
# finally: terminate pipe threads (and so the services), proxies, and drop the databases
```

One proxy per connection, with CaptureMock's lower-level `CaptureMockManager` rather than
`capturemock.start_server_from_texttest`, because there are several and each has its own file:

```python
def start_capturemock(client, server, dep_var, testenv, replayDir):
    manager = capturemock.CaptureMockManager()
    recordFile = client + "-" + server + "-mocks.news"
    recordFromUrl = testenv.get(dep_var)          # set only if the server is already running
    if recordFromUrl or not replayDir:
        mode, replayFile = capturemock.RECORD, None
    else:
        mode, replayFile = capturemock.REPLAY, os.path.join(replayDir, recordFile)
    environment = os.environ.copy()
    rcFiles = os.getenv("TEXTTEST_CAPTUREMOCK_RCFILES").split(",")
    if manager.startServer(mode, recordFile, replayFile=replayFile, rcFiles=rcFiles,
                           environment=environment, recordFromUrl=recordFromUrl):
        testenv[dep_var] = environment.get("CAPTUREMOCK_SERVER")   # client now calls the proxy
        return manager
```

and replaying as the client, for each recording whose server runs and whose client doesn't:

```python
for replayFile in glob(os.path.join(replayDir, "*mocks*")):
    client, server, _ = os.path.basename(replayFile).split("-")
    if server.upper() + "_URL" in testenv and client.upper() + "_URL" not in testenv:
        capturemock.replay_for_server(replayFile=replayFile, recordFile=os.path.basename(replayFile),
                                      serverAddress=testenv[server.upper() + "_URL"])
```

Points that matter:
- **Start dependencies before the services that call them.** A proxy records only if it knows the
  real server's address (`recordFromUrl`), so the server must already be up. The example sorts by
  *number* of dependencies, which is right for its two levels but not for a longer chain (A calls B
  calls C): use a proper topological order. Calls in a cycle can't be wired this way at start-up.
- **`startServer` returns false when there's nothing to replay** (the test has no recording for that
  connection, as `BadUser` has no `newsletter-greeting-mocks` because `greeting` is never reached).
  Then no proxy starts and `GREETING_URL` isn't set, so if the service *does* make that call it goes
  to its built-in default, `localhost:5002`, which may be a developer's running copy. Consider making
  services refuse to fall back to defaults when `DYNAMIC_PORTS` is set.
- **One proxy per connection, not per server.** Two services calling the same third one get two
  proxies and two files, so each file is one client's view and each can be replayed separately.
- **`TEXTTEST_CAPTUREMOCK_REPLAY` is only used for its folder.** The config sets
  `capturemock_clientserver_mock_name:client-newsletter-mocks`, so it points at the public recording;
  the rig finds the other files beside it.
- **Every service's output goes to `<service>_log.<app>`** through dbtext's `PipeReaderThread`, which
  also waits for the "ready" text (here Flask's `Running on`). These logs are compared, so they show
  which service received which request and with what status, and they keep the pipe from filling up.
  Filter the ports and request timestamps:
  ```
  [run_dependent_text]
  stderr:service on url{WORD -1}
  *_log:Running on{WORD -1}
  *_log:\[[0-9]{2}/[A-Za-z]{3}/20[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}\]
  ```
- **The rig's own debug log, `fixture.log`, isn't compared** but is kept with `-keeptmp`. It says
  which services started, on which ports, and which files were replayed: the first place to look.

## Config

`config.news`, in the suite folder `texttest/` (TextTest finds it one level under `TEXTTEST_HOME`,
which `start_texttest.bat` sets to the repository root):
```
home_operating_system:nt
executable:${TEXTTEST_HOME}/texttest/fixture.py
interpreter:${TEXTTEST_HOME}/venv/Scripts/python.exe
config_module:newsletter_config
discard_file:stdout
dbtext_database_path:mysqldata/users
import_config_file:capturemock_config
capturemock_clientserver_mock_name:client-newsletter-mocks

[definition_file_stems]
regenerate:*mocks
```
- `regenerate:*mocks` makes every `...-mocks` file both an input copied into the sandbox and a result
  that's compared and approved.
- `discard_file:stdout`: the rig prints nothing worth checking; the service logs carry it.
- `config.news.posix` overrides only `interpreter:${TEXTTEST_HOME}/venv/bin/python`. It's loaded
  on macOS and Linux because of `home_operating_system:nt`; leave that line out and it never is.

`capturemockrc.news`, as in texttest-mock-http, with more headers to ignore because Flask, CORS and
tracing add them on the internal calls:
```
[general]
server_protocol = http
record_for_client = true
ignore_http_headers = ETag,X-Powered-By,Origin,Accept-Encoding,Accept-Language,Server,uber-trace-id,Access-Control-Allow-Origin,Vary
```

### Tracing headers and exporters

Distributed tracing puts a new trace id on **every** internal call, so its headers must be ignored or
every connection file differs on every run. Which header depends on the library:
- the old Jaeger client (as in newsletter-microservices): `uber-trace-id`, plus `uberctx-*` for
  baggage;
- **OpenTelemetry** (as in BeeFriendly, below), whose `requests` instrumentation sends the W3C
  headers: `traceparent`, and `tracestate` and `baggage` when they're set. Add
  `traceparent,tracestate,baggage` to `ignore_http_headers`.

Also decide where the services send their spans during a test. An OpenTelemetry service exports to
`http://localhost:4318` by default; with no collector there it logs export errors into its
`<service>_log`, at times that vary. Set `OTEL_TRACES_EXPORTER=none` in the rig's `testenv` (or point
`OTEL_EXPORTER_OTLP_ENDPOINT` at a collector you mean to use). Check how your services read these
variables: BeeFriendly's `tracing.py` accepts `otlp`, `console` and `none`.

## Choosing which services run

The suite's config module, `texttest/texttest_config_modules/newsletter_config.py`, adds a field to
the GUI's **Running** tab for each service folder (a folder under `TEXTTEST_HOME` with a `src`
folder). Each defaults to the service's folder; set it to blank to leave the service out. It does
three things:
- `addToOptionGroups` adds the fields (and removes options the suite doesn't use);
  `getSlaveSwitches` passes them on to the processes that run tests in parallel.
- Its `TestEnvironmentCreator` turns each chosen service into `SVC_<NAME>=<folder>` in the test's
  environment. The rig starts only the services with an `SVC_` variable.
- Its comparator **hides missing result files that belong to services that didn't run**
  (`users_log`, `db_users_*`, and any `*-mocks` naming a service not run), so a partial run passes
  instead of failing on every file it didn't make. Approving after a partial run leaves those files
  as they were.

From the command line the fields are options named after the service folders, given the folder:
```
texttestc -a news -con -greeting "%TEXTTEST_HOME%/greeting"
texttestc -a news -con -users "%TEXTTEST_HOME%/users" -newsletter "%TEXTTEST_HOME%/newsletter" -greeting "%TEXTTEST_HOME%/greeting"
```
**Give every service you want explicitly.** The GUI fills in the defaults, the command line doesn't:
`texttestc -a news -con` with no service options starts no services, produces no files, hides every
missing one, and reports all three tests as passing in about a second. Check that a run took as long
as starting the system should, or make the rig write to stderr when no `SVC_` variable is set.

What a partial run checks, from the example:
- **Only `greeting`**: `newsletter-greeting-mocks` is replayed into it as the client, and its
  answers compared. Changing its greeting from "Hello" to "Hi" fails `AddUser` and `KnownUser` with
  "differences in newsletter-greeting-mocks" only, and `BadUser` still passes, since it never reaches
  `greeting`. In a full run the same change also fails `client-newsletter-mocks`.
- **Only `users`**: the same for `newsletter-users-mocks`, plus its database changes (`db_users_created`)
  and its log.
- **Only `newsletter`**: `client-newsletter-mocks` is replayed into it, and the proxies for `users` and
  `greeting` answer from their recordings and record what `newsletter` sent them. So a change to the
  requests it makes shows up in those files, without the other services or a database.

So a failure in a partial run is in the services that ran; a failure in a connection file says
which side changed its part of the contract. Run everything before approving a change that alters a
connection, so both sides are checked against it.

## Recording

With all services chosen, `-rectraffic 1` (or a test with no recordings yet) makes every connection
proxy record, and the rig also puts a recording proxy in front of the public service (the one with
most dependencies, started last), then opens Swagger UI (`<url>/docs`) on it. The public service
sends Swagger UI's requests to that proxy with a request interceptor when `CAPTUREMOCK_SERVER` is set
(texttest-mock-http has the pattern). In the example's `newsletter.py`:
```python
cpmock_server = os.getenv("CAPTUREMOCK_SERVER")
if cpmock_server:
    interceptor = "(req) => { req.url = req.url.replace(/http:..127.0.0.1:[0-9]+/, '" + cpmock_server + "'); return req; }"
    app.config['SWAGGER_UI_CONFIG'] = {'requestInterceptor': interceptor}
```
APIFlask passes that string through as a string rather than a function
([apiflask#381](https://github.com/apiflask/apiflask/issues/381)), so `start_texttest.bat` runs
`texttest/patch_apiflask_bug.py`, which edits the installed APIFlask in the venv to `eval` it. A
fresh venv needs the patch again before recording works. The proxy has to start *before* the public
service, so that `CAPTUREMOCK_SERVER` is in its environment, but the service's port isn't known
until it has started. So the rig starts that proxy with no server address and tells it afterwards
with `manager.sendServerLocation(url)`.

The rig stops when the public recording has something in it, so one session is one public request.
Record with all services running: the recording rig expects every proxy to have a real server behind
it. Read every new `*-mocks` file before approving, as in texttest-mock-http.

## Making new tests

Write only `client-newsletter-mocks.news` with the public request, add the test to the
`testsuite`, and run it **with all services**:
```
<-CLI:GET /sayHello/Dave%20Goulson
--HEA:accept=application/json
```
It fails with "differences in client-newsletter-mocks" and "new results in" every log and connection
file: the internal calls were recorded as the system made them. Read them all, then approve. From
then on the test can run with any subset of services. A test written this way while a service is
left out has no recording for it to replay, so its calls get no proxy (see above).

## Services with databases

A service with a database gets a private one per test from dbtext, set up and dumped by the rig as in
**texttest-database** (the example's `users` service uses MySQL/MariaDB, covered there). What matters
for several services:
- **Only a service that runs gets a database.** Leaving `users` out and replaying it from recordings
  needs no database server at all, which is another reason partial runs are faster.
- **Put the service's name in the database result files**, `db_<service>_{type}.<app>`, and the data
  folder, `mysqldata/<service>/`, so the comparator can tell which service a file belongs to and hide
  it when that service didn't run.
- **Give each service its database name from the rig** (`USERS_DB_NAME`), unique per test, as with
  the ports.

## Starting from the GUI: a system with no service-level tests yet

[texttest/BeeFriendly](https://github.com/texttest/BeeFriendly) is a second example, at an earlier
stage. A Vue.js front end calls two chains of Python Flask services:

```
browser ──> newsletter ──> users ──> MariaDB          (newsletter sign-up)
                       └─> greeting
browser ──> garden_scorer ──> flowers ──> MariaDB     (garden quiz)
```

(`quizz` also calls `garden_scorer` but the front end doesn't use it.) The services are traced with
OpenTelemetry and Jaeger. Its TextTest suite, `texttest/` (app `bee`), drives the **front end** with
Selenium and compares the pages as text (see **texttest-webgui**). All the services, the front end
and the databases are started by hand first, on their fixed ports; the tests start nothing and there
are no proxies.

That is a sensible **first step** for a microservices system with no tests: one GUI test per user
journey pins down what the whole system does, without changing any service. What it doesn't give:
- **A failure doesn't say which service changed.** The page says "We're sorry, we're not able to ...",
  and you go looking in each service's console.
- **The tests share the running services and their databases.** A test that creates data (a name the
  `users` service hasn't seen is saved) passes the first time and differs after. Keep GUI tests to
  data that's already there, or give the services a private database per test (texttest-database),
  which needs the rig to start them.
- **Nothing runs without everything running.**

Moving it towards the approach in this skill, in order:
1. **Give every service the three abilities** in "What each service must do". In BeeFriendly,
   `newsletter`, `users` and `greeting` already have `DYNAMIC_PORTS` and `<SERVICE>_URL` variables
   (they are the newsletter-microservices services); `garden_scorer` calls
   `http://localhost:3005` hard-coded, and `garden_scorer` and `flowers` always listen on fixed ports
   with a fixed database name.
2. **Make the front end's service addresses configurable.** The browser is the outside client, and it
   calls `http://localhost:3010` and `http://localhost:3004`, compiled into the Vue components. To
   put proxies (or free ports) behind the GUI, the front end has to read its API base URLs from its
   build configuration (for Vite, `import.meta.env.VITE_...` variables), and the rig has to start
   the dev server with them.
3. **Write a rig that starts the services**, as above, and add **service-level tests** that replay
   recorded requests (`client-<service>-mocks`) for each public service the browser calls. These run
   without a browser, so they are fast and say which service failed. Keep a few GUI tests for the
   journeys.

Steps 2 and 3 for the GUI tests themselves (starting the front end from the rig, recording the
browser's traffic through proxies) haven't been done in an example yet: see "Known gaps".

## Troubleshooting

- **Everything passes instantly**: no services were chosen (see "Choosing which services run").
- **A test hangs, then "Timed out waiting for action after 1 minute!"**: the rig is recording (a test
  with no `client-...-mocks`, or `-rectraffic 1`) and waiting for a request from the browser.
- **A service never prints its "ready" line**: `wait_for_text` waits for it. Look at the service's
  `_log` file in the sandbox (`-keeptmp`) for the start-up error: often a missing package in the
  venv, or the service's database server not running (texttest-database).
- **Connection refused, or answers from the wrong place, in one connection only**: check `fixture.log`
  for the order the services started in and the URL each got. A service started before one it calls
  was given no address for it.
- **A connection file differs only in headers**: a header that changes between runs or machines;
  add it to `ignore_http_headers` and edit it out of existing recordings (texttest-mock-http).

## Known gaps

Not yet covered by these skills. Find out what happens before relying on one:
- Services that call each other in a cycle, or that must be started in an order other than their
  call dependencies.
- Messaging between services (queues, AMQP, Kafka) rather than HTTP, and services that call each
  other asynchronously, where the order of calls varies between runs.
- Recording with only some services running.
- Services in other languages or in containers (the approach needs only the `_URL` variables and a
  free port, but the example is all Python started from source).
- Two calls to the same connection made in parallel: the order in the recording may vary.
- A web front end in front of the services: starting it from the rig with the services' addresses,
  and recording the browser's calls through proxies while a Selenium test drives it (BeeFriendly's
  GUI tests use services started by hand; see "Starting from the GUI").
