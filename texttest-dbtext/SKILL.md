---
name: texttest-dbtext
description: Test a program that uses a database (MongoDB especially) with TextTest and dbtext - each test starts a private, throwaway database loaded from JSON files checked in with the tests, and afterwards writes what changed (db_<name>_created / _updated / _deleted files) for TextTest to compare. Use when a program under TextTest reads or writes MongoDB, when setting up dbtext_database_path and a test rig that starts the database, when writing or sharing starting data, when making a new starting state with a "database setup run", when reading db_*_updated results. For HTTP services driven by recorded requests see texttest-mock-http; for the general rig and files see texttest-commandline and texttest-design.
---

# Test a program's database with dbtext

[dbtext](https://pypi.org/project/dbtext/) gives each TextTest test its **own database, started from
text files**, and **writes the changes as text** at the end. So:
- the starting data is a folder of JSON files in the test suite, shared by all tests, with per-test
  overrides;
- each test runs against a fresh private database server on a free port, so tests can run in
  parallel and never touch a real or shared database;
- what the program did to the database becomes a result file (`db_<database>_updated.<app>` and
  friends) that TextTest compares and a person approves, like stdout.

The database stays real: the program's own queries and driver run. Only its *contents* come from text.

This skill is verified for MongoDB with `dbtext.LocalMongo_DBText`. dbtext also has classes for
SQLite, MySQL, PostgreSQL and SQL Server (see "Known gaps").

## Worked example

[texttest/VendingMachineService](https://github.com/texttest/VendingMachineService): an ASP.NET Core
Web API with MongoDB. Its `IntegrationTests/` folder (app name `machine`) has a Python test rig that
starts MongoDB through dbtext, starts the service, and drives it with recorded HTTP requests (see
**texttest-mock-http** for that part). The examples below come from it.

[texttest/restful-booker](https://github.com/texttest/restful-booker/tree/with_texttests)
(`integration_tests/`, app name `rb`) is a second example: a Node/Express booking API with one
`booker` database and a `bookings` collection, and tests that create, update and delete documents,
so it has all three kinds of result file. Before dbtext, the service itself had test code: it loaded
starting data from a file when `LOAD_DB=true`, and had a `/dumpdb` endpoint the rig called at the
end. The commit that moved to dbtext removed both ("Use dbtext instead of hacks in the SUT"). That's
the point: the program under test needs no test code, only a way to be given a connection string.

## What's needed

- **The database server installed locally**, but not running as a service the tests use: dbtext
  starts its own. For MongoDB, `LocalMongo_DBText` looks for `mongod.exe` under
  `C:\Program Files\MongoDB` (or `Program Files (x86)`, newest version first) on Windows, and runs
  `mongod` from PATH elsewhere. Otherwise it fails with
  `RuntimeError: Could not find MongoDB, have you installed it?`. Check with
  `ls "C:/Program Files/MongoDB/Server/"*/bin/mongod.exe` or `which mongod`.
- **`dbtext` and `pymongo` in the Python that runs the test rig.** Put them in a `requirements.txt`
  next to the suite, make a venv, and point the config's `interpreter:` at it:
  ```
  # requirements.txt
  capturemock
  dbtext
  pymongo

  # config.machine
  executable:${TEXTTEST_ROOT}/test_rig.py
  interpreter:${TEXTTEST_ROOT}/venv/Scripts/python.exe
  ```
  The program itself needn't be Python: the rig is, and it starts the program.

## Layout

```
IntegrationTests/
  config.machine
  test_rig.py
  mongodata/                      # shared starting data
    VendingMachine/               # one folder per database
      Bank.json                   # one file per collection: a JSON list of documents
  InsertCoin/
    httpmocks.machine             # (or options/stdin: whatever drives the program)
    db_VendingMachine_updated.machine
    stdout.machine
  SomeOtherTest/
    mongodata/VendingMachine/Bank.json   # this test's own Bank collection
```

A collection file is a plain JSON list:
```json
[
  { "_id": "65cf8470e00b5fc13a7fcbdc", "Name": "Coins", "Coins": [5, 25, 10] },
  { "_id": "65cf8470e00b5fc13a7fcbdd", "Name": "Bank",  "Coins": [] }
]
```
- An `_id` that is a valid ObjectId string is inserted as an `ObjectId`; any other `_id` stays a
  string. Give every document an `_id`: the changes are worked out by matching `_id`s (below).
- A collection file with invalid JSON is skipped with a warning on stderr
  (`WARNING: DbText found invalid json in MongoDB data file at ...`), so the test fails on stderr
  rather than silently running with less data.

## Config

```
dbtext_database_path:mongodata
```

This does two things:
1. It makes TextTest **merge-copy `mongodata` into each sandbox**: the test's own `mongodata` folder is
   copied first, then the suite's, *without overwriting*. So the override unit is **one collection
   file**: a test's `mongodata/VendingMachine/Bank.json` replaces the shared `Bank.json`, and every
   other collection still comes from the shared folder. A test can't add or remove single documents
   from the shared file; it copies the whole collection and edits it.
2. It adds the **"Database setup run"** option (below).

The name is a key: `dbtext_database_path:mongodata` sets the entry `default`. Several databases can
have their own folders under different keys (`[dbtext_database_path]` section); see "Known gaps".

## The test rig

The part of `test_rig.py` that deals with the database:

```python
import os, sys, logging
import dbtext

testdbname = "ttdb_" + str(os.getpid())   # folder for mongod's files, unique per run
with dbtext.LocalMongo_DBText(data_dirname="mongodata", db_dirname=testdbname) as db:
    db.create(transactions=False)
    if not db.setup_succeeded():
        logging.error("Failed to start mongodb")
        sys.exit(1)
    db_conn_string = "mongodb://localhost:" + str(db.port)

    # ... start the program with db_conn_string, drive it, stop it ...

    if "TEXTTEST_DB_SETUP" in os.environ:
        db.dump_data_directory("mongodata")
    db.dump_changes("machine")             # the app name: writes db_*_*.machine
```

- **`create()`** starts `mongod --port 0 --dbpath <db_dirname> --quiet`, reads the port it picked from
  its log, loads every `mongodata/<db>/<coll>.json` and inserts it. The paths are relative to the
  working folder, which is the sandbox, so it gets the merged data and the database files stay in the
  sandbox. Leaving the `with` block stops `mongod`.
- **`transactions=False`** starts a plain server. `True` (the default) starts a one-member replica set
  so the program can use transactions; only ask for it if the program does.
- **Pass the connection to the program**, don't let it read its normal config. The service reads
  ASP.NET configuration, so the rig sets an environment variable that overrides `appsettings.json`:
  `my_env["VendingMachineDatabase:ConnectionString"] = db_conn_string`. Find the equivalent for your
  program (environment variable, option, config file in the sandbox). If the program has no way to
  be pointed at another database, adding one is the change that makes it testable; ask the user.
  Keep the database *name* the same as in production, since the data folder names it.
- **Print the connection string** if it helps a reader, but filter the port, which changes every run:
  ```
  [run_dependent_text]
  stdout:attaching to db mongodb://localhost:\d+{REPLACE port}
  ```
- **Let the program finish writing before dumping.** Stop it (or wait for its last request to
  complete) before `dump_changes`; the vending machine rig sleeps a second after replaying its requests
  and then terminates the service.

## Reading the results

`db.dump_changes("machine")` compares the database at the end with the data it loaded at the start,
document by document, matched on `_id`, and writes up to three files per database:

| File | Holds |
|---|---|
| `db_<database>_created.<app>` | documents whose `_id` wasn't there at the start |
| `db_<database>_updated.<app>` | documents that are there at both ends but differ: the **whole new document** |
| `db_<database>_deleted.<app>` | documents gone at the end: the old document |

A file appears only when there's something in it. From the `InsertCoin` test, which puts a 25 into
the machine:
```
Bank: [
  {
    "Coins": [
      5,
      25,
      10,
      25
    ],
    "Name": "Coins",
    "_id": "65cf8470e00b5fc13a7fcbdc"
  }
]
```
Each file lists the changed collections by name, with keys sorted. Points to know:
- **No result file is a result.** A test that only reads (`GetCoins`, `Display`) gets no `db_*` file,
  so if a later change makes it write, a new file appears and the test fails.
- **Updates show the whole document, not the field that changed.** Keep documents small in test data
  so a reader can spot the change; compare with the starting JSON.
- **Generated ids are replaced** in `created` files: an ObjectId (or a non-numeric string, or a very
  large number) becomes `<COLLECTION>_ID_<n>`, e.g. `ORDERS_ID_1`, and other fields in those created
  documents that held the same id are replaced too. So a newly inserted document gives the same
  result every run. Ids in `updated` and `deleted` files come from your data, so they're stable anyway.
  An id the *program* numbers itself is left alone when it's a small number. From restful-booker's
  `create_new_booking`:
  ```
  bookings: [
    {
      "_id": "BOOKINGS_ID_1",
      ...
      "bookingid": 4,
  ```
  `bookingid` is the service's own counter, so it's the same every run and is worth checking.
- **Timestamps the program writes** (`created_at: now`) are not replaced. Filter them with
  `[run_dependent_text]` on `db_*`, or better, give the program a fixed clock (see texttest-design).
- Databases named `admin`, `config` and `local` are ignored.

## A new starting state: the "Database setup run"

To get a test whose starting data is the *end* state of some program actions (for instance, a machine
that already has coins in it), let the program make the data rather than writing JSON by hand:

1. Copy a test that does those actions (or make one), under the new test's name, and add it to
   `testsuite.<app>`.
2. Run it with the setup option:
   ```
   texttestc -d . -a machine -con -t NewTest -dbtext-setup-default < /dev/null
   ```
   (In the GUI: "Database setup run" on the Running tab.) TextTest sets `TEXTTEST_DB_SETUP=1`, so the
   rig calls `db.dump_data_directory("mongodata")`, which writes the whole database into the sandbox's
   `mongodata` and then deletes the collection files that are identical to what was loaded. When the
   run finishes, TextTest **copies that `mongodata` into the test's own folder straight away, before
   any approval**, replacing files of the same name.
3. Now the test's `mongodata` holds only the collections that changed, in full. Re-do what drives
   the test (new options, or re-record the requests) for the act you actually want to test, run it
   normally, read and approve.

Points to watch:
- **The setup run's own comparison is meaningless**: it still compares against the old results. And
  its effect is permanent: the next normal run starts from the saved state, so its `db_*` results
  change (running the setup on `InsertCoin` made the next run show two extra 25s). Run it on a copy,
  never on a test you want to keep, and check `git status` afterwards.
- With a `[dbtext_database_path]` key other than `default`, the option is `-dbtext-setup-<key>` and the
  variable `TEXTTEST_DB_SETUP_<KEY>`.
- Hand-editing the JSON is fine for small changes; the setup run is for states that are tedious to
  type or that must be exactly what the program would write.

## Running and approving

Nothing special: run, read the `db_*` diffs with the rest, approve (see texttest-commandline).
Each test starts a `mongod` and stops it again, which takes a moment; the vending machine suite's 4
tests take about 13 seconds together, most of it building and starting the .NET service.

The sandbox keeps the database files (`ttdb_<pid>/`) and the merged `mongodata` when run with
`-keeptmp`: look there when the starting data isn't what you expected.

## Troubleshooting

- **`RuntimeError: Could not find MongoDB, have you installed it?`**: no `mongod` where dbtext looks
  (above). Install MongoDB Community Server in the default location.
- **"Failed to start mongodb" / `Database was not primary even after waiting 60 seconds`**: `mongod`
  started but wasn't ready. Run with `-keeptmp` and look in the sandbox; try starting the same
  `mongod` by hand.
- **The program connects to the wrong database** (e.g. a real one on 27017, or fails to connect):
  the rig's connection string isn't reaching it. Print the string the program actually uses, as the
  vending machine service does (`using mongo connection string ...`).
- **A test's data is ignored**: check its `mongodata` folder has the database folder level
  (`mongodata/<db>/<coll>.json`), and that the database and collection names match the shared ones
  exactly (a file with a different name is loaded *as well as* the shared one, not instead of it).

## Known gaps

Not yet covered by these skills. Find out what happens before relying on one:
- The SQL backends (`Sqlite3_DBText`, `MySQL_DBText`, `Postgres_DBText`, `MSSQL_DBText`): their data
  formats, set-up and results.
- Several databases in one suite (several `[dbtext_database_path]` keys).
- The `dbMapping` argument of `create()` (substituting values in the starting data).
- Running the vending machine suite on macOS or Linux (it has a `config.machine.posix` for the venv
  path, but has only been tested on Windows).
