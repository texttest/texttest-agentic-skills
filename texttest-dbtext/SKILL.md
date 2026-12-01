---
name: texttest-dbtext
description: Test a program that uses a database (MongoDB, or MySQL/MariaDB) with TextTest and dbtext - each test starts a private, throwaway database loaded from JSON files checked in with the tests, and afterwards writes what changed (db_<name>_created / _updated / _deleted files) for TextTest to compare. Use when a program under TextTest reads or writes MongoDB or MySQL/MariaDB, when setting up dbtext_database_path and a test rig that starts the database, when writing or sharing starting data, when making a new starting state with a "database setup run", when reading db_*_updated results. For HTTP services driven by recorded requests see texttest-mock-http; for the general rig and files see texttest-commandline and texttest-design.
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

This skill is verified for MongoDB with `dbtext.LocalMongo_DBText`, and for MySQL/MariaDB with
`dbtext.MySQL_DBText` (see "MySQL and MariaDB", which works differently). dbtext also has classes
for SQLite, PostgreSQL and SQL Server (see "Known gaps").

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

## MySQL and MariaDB

[texttest/newsletter-microservices](https://github.com/texttest/newsletter-microservices) has a
working example: its `users` service (Python, SQLAlchemy with PyMySQL) keeps a `people` table in
MySQL, and the rig in `texttest/fixture.py` (app name `news`) gives each test its own database. Most
of the above applies (merge-copied data folder, `db_*` results, the setup run); what differs:

**dbtext doesn't start a server.** Unlike `LocalMongo_DBText`, `MySQL_DBText` connects to a MySQL or
MariaDB server that is **already running on `localhost`**, and creates a new *database* in it for
each test. It connects through ODBC, whatever driver the program itself uses. So the machine needs:
- the server installed and running (as a service), and a user that may create and drop databases
  (see "user and password" below);
- an empty database called **`master`**, which dbtext connects to first in order to create the
  others: `create database master;` once, from the `mysql`/`mariadb` prompt;
- an **ODBC driver** whose name starts with `MySQL` or `MariaDB` (the
  [MySQL Connector/ODBC](https://dev.mysql.com/downloads/connector/odbc/) works with MariaDB too;
  dbtext takes the highest-named one). Check with
  `python -c "import pyodbc; print(pyodbc.drivers())"`, which should list e.g.
  `MySQL ODBC ... Unicode Driver`. Otherwise it fails with
  `RuntimeError: No suitable drivers found for MySQL, is it installed?`;
- `dbtext` and `pyodbc` in the rig's venv.

The rig can't install or configure these, so check them before the first run and tell the user
what's missing.

**User and password.** dbtext's connection string is fixed
(`DRIVER={...};SERVER=localhost;USER=root;OPTION=3;DATABASE=...;`): user `root`, no password. That
suits a developer machine where local `root` has none, as in the newsletter example. Otherwise,
subclass it in the rig and add what your server needs, rather than changing the server:
```python
class TestMySQL(MySQL_DBText):
    @classmethod
    def make_connection_string_template(cls):
        return super().make_connection_string_template() + "PWD=" + os.environ["TEST_MYSQL_PASSWORD"] + ";"
```
Use it in place of `MySQL_DBText`. Take the password from
the environment, not the test files, and keep it out of anything the tests print.

**Layout and config.** The table structure comes from a SQL file, the rows from JSON:
```
users/schema.sql                    # CREATE TABLE people (...): the service's own schema
texttest/
  config.news                       # dbtext_database_path:mysqldata/users
  mysqldata/users/people.json       # one file per table, named after it: a JSON list of rows
  AddUser/db_users_created.news
```
```json
[
  { "description": "On the origin of species", "name": "Charles Darwin", "title": "Dr." },
  ...
]
```
Changes are worked out by matching rows on the table's primary key (read from the database), so
give every row its key.
Tables are loaded in any order, and a row that fails a foreign key constraint is retried after the
others, up to five rounds.

**The rig**:
```python
dbname = "usersdb_" + str(os.getpid())        # unique per test, and see below
testenv["USERS_DB_NAME"] = dbname             # the program builds its connection from this
db = MySQL_DBText(dbname)
db.create(sqlfile="<path>/users/schema.sql", tables_dir="mysqldata/users")
try:
    # ... start the program, drive it, stop it ...
    db.dumpchanges(table_fn_pattern="db_users_{type}.news", tables_dir="mysqldata/users")
    if "TEXTTEST_DB_SETUP" in os.environ:
        db.write_data("mysqldata", json_format=True)
finally:
    db.drop()                                 # or the server fills up with test databases
```
- **Name the database `<folder>db_<something unique>`.** `write_data` (the setup run) writes the
  tables into `mysqldata/<the part before "db_">`, so `usersdb_1234` writes `mysqldata/users/`, the
  folder the data came from.
- `create()` runs the SQL file and then loads every `*.json` in `tables_dir`. It sends the file as
  **one query**, unless lines saying just `GO` split it into batches (comment lines starting `--` or
  inside `/* */` are skipped). The example's schema is a single `CREATE TABLE`; with several
  statements, put a `GO` line after each in case the ODBC connection runs only one statement per
  query. Use the program's real schema file rather than a copy for the tests.
- The program needs a way to be given the database name (here `USERS_DB_NAME`, read by
  `users/src/database.py`); the server, user and port stay the program's defaults.
- **`drop()` in `finally`.** A database left by a crashed run stays on the server; it does no harm
  (each run has its own name) but clutters it. `SHOW DATABASES` lists them.
- `dumpchanges` writes `db_users_created.news` and so on, with the changed tables by name, like the
  MongoDB files:
  ```
  people: [
    {
      "description": null,
      "name": "Geoff",
      "title": null
    }
  ]
  ```
- `MySQL_DBText(..., ansi_sql_mode=True)` if the server runs in ANSI SQL mode; by default dbtext quotes
  names with backticks.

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
- The other SQL backends (`Sqlite3_DBText`, `Postgres_DBText`, `MSSQL_DBText`): their data
  formats, set-up and results. They share `MySQL_DBText`'s base class, so expect them to be similar.
- For MySQL: the older `.table` data format, a server that isn't on `localhost`, and `dbMapping`.
  The password subclass above has been checked only to the point that the server receives the
  password (a wrong one is refused with "Access denied ... using password: YES").
- Several databases in one suite (several `[dbtext_database_path]` keys).
- The `dbMapping` argument of `create()` (substituting values in the starting data).
- Running the vending machine suite on macOS or Linux (it has a `config.machine.posix` for the venv
  path, but has only been tested on Windows).
