---
name: texttest-mock-http
description: Test a web service or HTTP API with TextTest by recording HTTP requests made against it once, through CaptureMock's HTTP proxy, and replaying them against the real service in every later run, comparing its responses. Use when the program under test is a server rather than a command line; when setting up  capturemockrc; when writing the test rig that starts the service, records through the proxy (e.g. from Swagger UI) and replays with capturemock.replay_for_server; when reading, hand-writing or editing httpmocks files to make new tests. For a webapp with server-side rendering of html use texttest-webgui. The general CaptureMock workflow is in texttest-setup-capturemock; a database behind the service is in texttest-database; several services calling each other are in texttest-microservices.
---

# Test an HTTP service by recording and replaying requests

For a command-line program, TextTest runs it and compares what came out. A web service has no
command line: a test is a **sequence of HTTP requests** and what the service answered. CaptureMock's
HTTP mode records that sequence once, from any HTTP client, through a proxy. Afterwards CaptureMock
**plays the client**: it sends the recorded requests to the real, freshly started service and records
the responses again, and TextTest compares them with the approved ones.

So, unlike the other CaptureMock skills, nothing is faked here: the service runs for real, and the
recording is the test's *input* (the requests) plus its *expected output* (the responses). The
service doesn't need to be written in Python, and its code doesn't change, apart from optional help
for recording (below).

The general CaptureMock workflow (installing, `-rectraffic`, approving) is in
**texttest-setup-capturemock**.

## Is this the right skill?

This skill is for a program whose **clients are other programs**: a REST or JSON API, a service
behind a JavaScript front end or a mobile app, a service other services call. Its requests and
responses are a contract, and the approved `httpmocks` reads as that contract: `GET /coins`
answered with `[5,25,10]`. Signs: answers in JSON, XML or plain text, an OpenAPI/Swagger
description (the examples here record from Swagger UI), status codes that mean something to the
client.

**It's the wrong skill for a server-rendered web application**, where every answer is a full
HTML page for a browser and form posts are answered with redirects (Spring MVC with Thymeleaf,
Django or Flask templates, Rails, ASP.NET MVC with Razor). Its HTTP traffic is just what the browser
sends. Tests recorded from it are the browser tests in a less readable form (form-encoded POST
bodies, cookies and redirects), and the responses are markup: an attribute added to a template for
another reason fails every test, though no user sees it. Test it through its pages with
**texttest-webgui**, and its rules with a test rig (texttest-design, "Choose the interface each
suite tests through"). One JSON endpoint in such an application doesn't make it an API.

Before setting up a suite, look at a few real responses (a browser's developer tools, or curl). If
most of them are `text/html` pages, stop and use texttest-webgui.

## Worked example

[texttest/VendingMachineService](https://github.com/texttest/VendingMachineService): an ASP.NET Core
Web API on MongoDB. `IntegrationTests/` (app name `machine`) has four tests, `GetCoins`,
`InsertCoin`, `EmptyMachine` and `Display`, each one request recorded from Swagger UI. The database
part is in **texttest-database**.

[texttest/restful-booker](https://github.com/texttest/restful-booker/tree/with_texttests) (branch
`with_texttests`, folder `integration_tests/`, app name `rb`): a Node/Express booking API on MongoDB,
with the same kind of rig. It adds a few things the vending machine doesn't need: a random token in a
response body, endpoints behind authentication, a test made of two requests, and a service that reads
a file from its working folder. Both examples are referred to below.

## How it fits together

```
           record (-rectraffic 1)                          replay (default)
browser/curl ──> CaptureMock proxy ──> service     CaptureMock ──> service
                 (writes httpmocks)                (reads httpmocks requests,
                                                    writes responses afresh)
```

TextTest only sets environment variables (`TEXTTEST_CAPTUREMOCK_MODE`, `..._RECORD`, `..._REPLAY`,
`..._RCFILES`); the **test rig** starts the service and calls CaptureMock. The result file is
`httpmocks.<app>` (the stem can be changed with `capturemock_clientserver_mock_name`).

## Set up

`capturemockrc.<app>` in the suite's top folder:
```
[general]
server_protocol = http
record_for_client = true
ignore_http_headers = ETag,X-Powered-By,Origin,Accept-Encoding,Accept-Language
```
- `ignore_http_headers` leaves those request headers out of the recording. CaptureMock (2.11) already
  leaves out `Host`, `User-Agent`, `Content-Length`, `Date`, `Origin`, `Accept-Encoding`, `Referer`,
  cookies, `Sec-*`, `Proxy-*`, `X-Forwarded-*` and the other browser-controlled headers, so listing
  those is harmless but unnecessary. Add any header your service or client sends that changes
  between runs (`Accept-Language`, `ETag`, ids, dates, tracing ids).
- `server_protocol = http` switches TextTest and CaptureMock into client-server mode. With it there
  is no mixed mode: `-rectraffic 0` replays, `1` records, and `2` reaches the rig as
  `TEXTTEST_CAPTUREMOCK_MODE=3` ("disabled"). What "disabled" does is up to the rig; the vending
  machine rig doesn't look, and replays anyway.
- `record_for_client = true` records from the client's side, so the recording can be replayed *as
  the client*. This is what makes the service the thing under test.

`config.<app>`:
```
executable:${TEXTTEST_ROOT}/test_rig.py
interpreter:${TEXTTEST_ROOT}/venv/Scripts/python.exe
import_config_file:capturemock_config
```
CaptureMock needs to be in the rig's Python (here a venv made from `requirements.txt`), not in the
service.

## The test rig

The HTTP part of the vending machine's `test_rig.py`:

```python
port = find_available_port()                   # bind to port 0, read the port, close
url = f"http://127.0.0.1:{port}"
my_env = os.environ.copy()
my_env["ASPNETCORE_URLS"] = url                # tell the service where to listen
# ... plus the database connection, see texttest-database

record = capturemock.texttest_is_recording()
if record:
    capturemock_env = capturemock.start_server_from_texttest(url)   # the proxy, forwarding to url
    my_env.update(capturemock_env)             # gives the service CAPTUREMOCK_SERVER=<proxy url>

process = Popen(["dotnet", "run", "--project", f"{texttest_home}/VendingMachineService.csproj"],
                stdout=PIPE, env=my_env)
wait_for_message(process, "Content root path")  # read its stdout until it says it's ready
try:
    if record:
        webbrowser.open_new(url + "/swagger/index.html")
        wait_for_file(os.getenv("TEXTTEST_CAPTUREMOCK_RECORD"))     # until something is recorded
    else:
        capturemock.replay_for_server(serverAddress=url)
        time.sleep(1)
finally:
    process.terminate()
    capturemock.terminate()
```

Points that matter:
- **A free port for each run**, so tests can run in parallel and a leftover service doesn't answer.
  Filter it: `stdout:starting VendingMachine on url http://127.0.0.1:\d+{REPLACE port}`.
- **Use `127.0.0.1`, not `localhost`**, both for the service and for the replay. `localhost` can
  resolve to the IPv6 address `::1` (Node 17 and later prefer the order the OS gives), while the
  service may listen only on IPv4, or the other way round. restful-booker switched for this reason
  ("localhost is risky, doesn't always do the right thing"). It kept the filter wide enough to match
  results approved before the switch:
  `stdout:(url http://)(127.0.0.1|localhost):\d+{REPLACE \1<localhost_port>}`.
- **Wait until the service is ready** before replaying, by reading its output for a line it prints
  when listening. Log what you read (the rig prefixes it with `SUT:`), which helps when start-up
  fails, but it's full of build output and machine paths, so the vending machine filters it all out
  with `stdout:SUT\:`. Keep the rig's own lines ("VendingMachine is started", "stopping Vending
  Machine") so stdout still shows the run went as planned. Without this wait the replay can start
  too early; restful-booker's history notes it was "necessary on Linux which is too fast otherwise".
- **If the service prints no clear "ready" line on stdout, add one.** restful-booker's own start-up
  message goes to stderr (through the `debug` package), so `bin/www` also does
  `console.log("Listening and ready")` for the rig to wait on. It's a one-line change to the service
  and is easier than polling the port. Make the waiting loop give up after a while with a message on
  stderr: `readline()` on a service that never prints anything blocks forever.
- **Keep reading the service's stdout after start-up**, or send it somewhere other than an unread
  pipe. Request logs and error stack traces often go there (Express's `morgan` logger, a
  `console.log(err)` in the error handler). If nobody reads them, a replayed request that gets a 500
  has no visible reason. A pipe that is never read can also fill up and block a talkative service.
  Copy it to a file in the sandbox (not compared, but kept with `-keeptmp`), or into the rig's
  stdout behind a prefix that you filter.
- **`texttest_is_recording()` is also true when the test has no `httpmocks` yet.** A new test with no
  recording starts recording (here: opens a browser) even without `-rectraffic 1`.
- **`replay_for_server(serverAddress=url)`** reads the rc file and recording from the TextTest
  variables, sends each `<-CLI:` request to `url` in order, and writes the responses into the new
  recording.
- **Stop the service and CaptureMock in `finally`**, or a failed test leaves a server running.
- Start the service the way a developer would (`dotnet run` here: each test also builds it, a few
  seconds), or from a build made once before the run, to save time.

## Recording

Recording needs a person, or an agent that can drive a browser or HTTP client:
```
texttestc -d . -a machine -con -rectraffic 1 -t InsertCoin
```
Any client works if it sends its requests to the **proxy** (`CAPTUREMOCK_SERVER`) rather than to the
service: curl, Postman, a front end, another service. The rig above opens Swagger UI, which normally
sends requests straight to the service. So the service, when `CAPTUREMOCK_SERVER` is set, installs a
Swagger UI request interceptor that rewrites the URL to the proxy (in `Program.cs`, development
environment only):
```csharp
var captureMock = Environment.GetEnvironmentVariable("CAPTUREMOCK_SERVER");
app.UseSwaggerUI(options => {
    options.SwaggerEndpoint("/swagger/v1/swagger.json", "v1");
    if (!string.IsNullOrEmpty(captureMock))
        options.UseRequestInterceptor("(req) => { req.url = req.url.replace(/http:..(127.0.0.1|localhost):[0-9]+/, '"
                                      + captureMock + "'); return req; }");
});
```
This means Swagger UI must be served, so the service must run in its development environment (here
from `launchSettings.json`; `dotnet run --no-launch-profile` breaks recording).

The same thing in Node with `swagger-ui-express`, from restful-booker's `app.js`:
```javascript
let options = {};
const capturemock = process.env.CAPTUREMOCK_SERVER;
if (capturemock) {
    const requestInterceptorStr = "(req) => { req.url = req.url.replace(/http:..(127.0.0.1|localhost):[0-9]+/, '" + capturemock + "'); return req; }";
    options["swaggerOptions"] = {
        requestInterceptor: eval(requestInterceptorStr)
    };
}
app.use('/api-docs', swaggerUi.serve, swaggerUi.setup(swaggerDocument, options));
```
For other frameworks, look for the Swagger UI `requestInterceptor` option: it's part of Swagger UI
itself, so most wrappers pass it through.

The rig stops as soon as the recording file has something in it, so **one recording session is
usually one request**. For several requests, write them by hand (below), or change the rig to wait
for a signal instead.

Then read the recording, and approve it with the rest (texttest-setup-capturemock). Check it for
tokens, cookies or personal data before committing.

### Recording a test again: CaptureMock 2.11 answers from the old recording

With `-rectraffic 1` on a test that already has an `httpmocks` file, TextTest also passes the old
file in `TEXTTEST_CAPTUREMOCK_REPLAY`. `start_server_from_texttest` hands the mode on as the string
from the environment (`"1"`), and the proxy's start-up code (`server.py`: `if replayFile and mode !=
config.RECORD`) compares it with the number `1`. The string never equals the number, so the proxy is
given the old file to replay, and **answers requests from the old recording instead of passing them
to the service**. The new recording then looks right but holds the old answers, so a change in the
service never shows up. A test recorded for the first time isn't affected (there's no old file).

This is a CaptureMock bug, reported as [texttest/capturemock#14](https://github.com/texttest/capturemock/issues/14).
It affects every rig that calls `start_server_from_texttest`; rigs that pass a numeric mode to
`CaptureMockManager` themselves (like the microservices one) aren't affected. Until it's fixed,
have the rig remove the variable before starting the proxy, once
it has decided to record:
```python
if capturemock.texttest_is_recording():
    # CaptureMock 2.11 would otherwise answer from the approved recording (see above)
    os.environ.pop("TEXTTEST_CAPTUREMOCK_REPLAY", None)
    capturemock_env = capturemock.start_server_from_texttest(url)
```
(Found on Spring PetClinic's HTTP suite, whose [`petclinic_rig.py`](https://github.com/emilybache/spring-petclinic/blob/9309c757b1e260c4c623ea3d1cb6dcbf37d83436/src/test/texttest/web/petclinic_rig.py)
has the workaround, and confirmed in the 2.11 source. To check a rig, re-record
a test after changing something in a response, and look for the change in the new recording.)

## Reading `httpmocks.<app>`

```
<-CLI:GET /coins
--HEA:accept=application/json
->SRV:200 [5,25,10]
--HEA:Content-Type=application/json; charset=utf-8
--HEA:Server=Kestrel
--HEA:Transfer-Encoding=chunked
```
- `<-CLI:` is a request: method, path with query string, and the body (if any) after a space on the
  same line. `->SRV:` is the response: status, then the body.
- `--HEA:` lines are headers, sorted, without the ignored ones.
- A request with no body still ends in a space when it was recorded with an empty one
  (`<-CLI:PUT /coins?coin=25 `). Keep it when copying.
- Several requests simply follow each other, each with its response, in the order they were made.
- **`ignore_http_headers` only affects new recordings.** A replay copies each `<-CLI:` request and its
  headers into the new file unchanged. So headers recorded before you added them to the ignore list
  (the browser's `Accept-Language`, or headers an older CaptureMock recorded) stay in the file
  through every replay. They're harmless but confusing to a reader: delete them from the request by hand, run the
  test, and check that the response doesn't change.

## Making new tests without a browser

The requests are plain text, and on replay **only the `<-CLI:` lines and their headers are used**: the
responses are written afresh. So a new test can be written by hand with just the requests:
```
<-CLI:PUT /coins?coin=10 
--HEA:accept=*/*
<-CLI:PUT /coins?coin=25 
--HEA:accept=*/*
<-CLI:GET /display
--HEA:accept=text/plain
```
Add the test to `testsuite.<app>`, run it, and it fails with "differences in httpmocks" and "new
results" for the rest. The new `httpmocks` has a `->SRV:` after each request. Read every response
before approving: these are the expected results nobody has checked yet.

Copy a recorded request's format (headers, the trailing space) rather than inventing one, and keep
each test to one scenario (texttest-design): a few requests that set up a state and one that checks
it is fine.

Existing recordings can be combined the same way. restful-booker's `create_new_booking` is the
`POST /booking` that was recorded, followed by the `GET /booking?lastname=Brown` copied from the
`search_bookings` test, so the test shows both the act and how the result looks from outside:
```
->SRV:200 [{"bookingid":1},{"bookingid":4}]     # search_bookings alone finds only booking 1
```

## Values that change every run

The responses are compared like any other result file, so a body that holds a generated value (a
token, a fresh id, a timestamp) fails every run. Filter it in `[run_dependent_text]`, keyed on the
`httpmocks` file stem, as restful-booker does for the token `POST /auth` returns:
```
[run_dependent_text]
httpmocks:"token":"[\d\w]+"{REPLACE "token": "atoken"}
```
Match only the value, not the whole line, so the rest of the response is still checked. Prefer
making the value stable at the source where you can (a fixed clock or id seed for the test run,
texttest-design); a filter only hides it. Values the service stores in its database are a matter for
texttest-database, which already replaces generated ids in `db_*_created` files.

## Authentication

A replay sends the recorded requests **exactly as they were recorded**. So a request that carries a
token from an earlier response in the same test sends the *old* token, which the freshly started
service doesn't know. CaptureMock also leaves cookies out of recordings, so a token sent as a cookie
isn't there at all.

So, in tests that are about something else, authenticate with a **credential that is the same every
run**: Basic auth, a fixed API key, or a test user's fixed token set up in the starting data.
restful-booker accepts either a token cookie from `POST /auth` or a Basic auth header. Its update and
delete tests use the header:
```
<-CLI:DELETE /booking/2
--HEA:Authorization=Basic YWRtaW46cGFzc3dvcmQxMjM=
->SRV:201 Created
```
and the token endpoint has tests of its own (`get_auth_valid`, `get_auth_invalid`), with the token
filtered as above. If the service only supports session tokens, testing a protected endpoint by
replay needs something else (see "Known gaps"); ask the user before adding a test-only way in. A
recorded password or key that works on a real system must not be committed: check recordings before
committing them.

## Several requests in one test: wait for the server

A replay sends the requests one after another, in the recorded order. If the service answers
**before it has finished the work** (fire-and-forget), the next request sees stale data. The
hand-written test above, against the vending machine, gave:
```
->SRV:200 $0.40        # display after inserting 10 and 25 to the 40 cents already there
```
and the database ended with the coins as `..., 25, 10`, in the wrong order. The cause is in the
service: `InsertCoin` is `async void`, so the endpoint returns 200 before the MongoDB write completes.
That's a real bug the test found, not a test problem: report it rather than adding sleeps between
requests. (The rig's `time.sleep(1)` after the replay does the same job for the *last* request, so
the database dump sees its write.)

## Troubleshooting

- **`FileNotFoundError` at the `Popen` call**: the rig can't find the program that starts the service
  (`dotnet` from a per-user install that isn't on the saved PATH, for instance). TextTest started from
  an IDE terminal inherits that PATH; started from the desktop it may not.
- **The test hangs, then "Timed out waiting for action"**: the rig is recording (no `httpmocks` yet,
  or `-rectraffic 1`) and waiting for a request nobody made.
- **A new line in stderr after upgrading the service's toolchain** (e.g. `dotnet run` printing
  "Using launch settings from ..."): filter it in `[run_dependent_text]` if it's harmless, rather than
  approving a machine-specific path. restful-booker filters a deprecation warning that newer Node
  versions print about a dependency: `stderr:DeprecationWarning` and `stderr:trace-deprecation`.
- **Every request gets a 500, or the service won't start, after a change that worked outside
  TextTest**: the service may read a file relative to its working folder, which is the sandbox, not
  the project. restful-booker validates its responses against `./oas.yaml`, so the suite copies it in:
  `copy_test_path:${TEXTTEST_ROOT}/../oas.yaml`. Look in the service's own log output (see "The test
  rig") for the file it couldn't find.

## Known gaps

Not yet covered by these skills. Find out what happens before relying on one:
- The other direction: a program that is an HTTP *client* of some other service, with CaptureMock's
  HTTP proxy standing in for that service. For a Python client, intercept the library instead
  (texttest-mock-python). Where the other service is part of the same system, texttest-microservices
  puts a proxy on each connection and can replay either side.
- `file_edits` with HTTP mode, and CaptureMock's other server protocols (`classic`, XML-RPC, AMQP,
  FTP, binary TCP).
- The rc settings `check_repeated_calls`, `assume_all_can_modify` and `[default_http_headers]`.
- What a replay does when the service answers a request with a connection error or times out.
- Replaying a test where a later request must use a value (token, id) from an earlier response.
