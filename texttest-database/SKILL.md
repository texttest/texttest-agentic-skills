---
name: texttest-database
description: Test a program that uses a database (MongoDB, MySQL/MariaDB, SQLite or SQL Server) with TextTest and dbtext - each test gets a private, throwaway database loaded from JSON files checked in with the tests, and afterwards writes the rows or documents that were created, updated or deleted, for TextTest to compare. Use when a program under TextTest reads or writes a database, when writing a test rig that creates the database and hands it to the program, when writing, sharing or overriding starting data (including tests that add rows to a suite's tables), when the schema comes from the program's own migrations (and running them is slow), when making a new starting state (from a "database setup run" or an existing database), when reading created/updated/deleted results, or when running one suite against two database engines. For HTTP services driven by recorded requests see texttest-mock-http; for the general rig and files see texttest-commandline and texttest-design.
---

# Test a program's database with dbtext

[dbtext](https://pypi.org/project/dbtext/) gives each TextTest test its **own database, started from
text files**, and **writes the changes as text** at the end. So:
- the starting data is a folder of JSON files (one per table or collection) in the test suite, with
  per-test overrides;
- each test runs against a fresh private database, so tests can run in parallel and never touch a
  real or shared database;
- what the program did to the database becomes result files (rows created, updated, deleted) that
  TextTest compares and a person approves, like stdout.

The database stays real: the program's own queries and driver run. Only its *contents* come from text.

This file has what is common to every database. **Read the file for your database too:**

| Database | dbtext class | Read | Worked example |
|---|---|---|---|
| MongoDB | `LocalMongo_DBText` | [mongodb.md](mongodb.md) | VendingMachineService, restful-booker |
| Any SQL database | | [sql.md](sql.md) (schema, primary keys, ids), then one of: | |
| SQLite | `Sqlite3_DBText` | [sqlite.md](sqlite.md) | tutorial_database |
| SQL Server (LocalDB, Express) | `MSSQL_DBText` | [sqlserver.md](sqlserver.md) | tutorial_database |
| MySQL, MariaDB | `MySQL_DBText` | [mysql.md](mysql.md) | newsletter-microservices, spring-petclinic, opensourcepos |

dbtext also has `Postgres_DBText`, not covered yet (see "Known gaps").

## Worked examples

- [texttest/VendingMachineService](https://github.com/texttest/VendingMachineService)
  (`IntegrationTests/`, app `machine`): an ASP.NET Core Web API with MongoDB. The rig starts MongoDB
  through dbtext, starts the service and drives it with recorded HTTP requests (texttest-mock-http).
- [texttest/restful-booker](https://github.com/texttest/restful-booker/tree/with_texttests)
  (`integration_tests/`, app `rb`): a Node/Express API with MongoDB, with tests that create, update
  and delete. Before dbtext, the service itself had test code: it loaded starting data when
  `LOAD_DB=true`, and had a `/dumpdb` endpoint the rig called at the end. The commit that moved to
  dbtext removed both ("Use dbtext instead of hacks in the SUT"). That's the point: the program needs
  no test code, only a way to be given its database connection.
- [texttest/newsletter-microservices](https://github.com/texttest/newsletter-microservices)
  (`texttest/`, app `news`): a Python service with a MySQL table, among other services.
- [emilybache/spring-petclinic](https://github.com/emilybache/spring-petclinic/tree/main/src/test/texttest) (`src/test/texttest/gui`, app `gui`): a Spring Boot web
  application tested in a browser (texttest-webgui), on H2 by default and on MariaDB with
  `-v mariadb`. The rig creates the tables from the project's own `schema.sql` and loads the rows
  with dbtext; see [mysql.md](mysql.md).
- [emilybache/opensourcepos](https://github.com/emilybache/opensourcepos/tree/texttest_demo/texttest) (`texttest/`, app `ospos`, branch `texttest_demo`): Open
  Source Point of Sale, a PHP web application on MariaDB, tested in a browser (texttest-webgui).
  Its schema comes from the program's own migrations, cached as a snapshot (see "When the program
  makes its own schema"), and its starting data is in `.table` files that a test *adds rows to*
  (way C below).
- [texttest/tutorial_database](https://github.com/texttest/tutorial_database) (sample solutions on
  the `with_tests` branch): a student exercise with two Python programs, `birds_insects` (app
  `birds`, SQLAlchemy) and `customer_sync` (app `csync`, legacy code with hand-written SQL). The
  tests use SQLite by default and SQL Server with `-v mssql`, with the same expected results.

**Which suite gets the database**: the one that runs the program the way its users do, so each
test shows what the user saw and what was saved. For a service with an API that's the HTTP suite
(texttest-mock-http), as in the examples above. For a web application that renders its pages on
the server it's the browser suite (texttest-webgui): "add a pet" shows the page and the new row.
Don't build an HTTP suite for such an application just to hang the database on it
(texttest-design, "Choose the interface each suite tests through").

## The pieces

1. **Starting data**: a folder in the suite with one JSON file per table or collection, each a JSON
   list of rows/documents. Tests override it with their own folder of the same name.
2. **Getting it into the sandbox**: TextTest copies the folder into each test's sandbox, one of two
   ways (below).
3. **The test rig**: creates the private database, loads the folder, runs the program against it,
   then calls dbtext to write the changes. The rig is Python, even when the program isn't.
4. **Results**: the change files, compared and approved like any other.

The rig needs `dbtext` (and the database's driver module) in the Python that runs it. Point the
config's `interpreter:` at an environment that has them, for example a venv
(`interpreter:${TEXTTEST_ROOT}/venv/Scripts/python.exe`), or, with uv, a project whose
`pyproject.toml` lists them:
```
executable:${TEXTTEST_ROOT}/test_rig.py
interpreter:uv run --quiet --project ${TEXTTEST_ROOT}/..
```
The uv form needs no per-platform path (`Scripts` vs `bin`), and TextTest itself can then run as
`uvx --from texttest texttestc ...`, with nothing installed beforehand.

## Getting the data into the sandbox: two ways

**A. `dbtext_database_path`** (used by the MongoDB and MySQL examples):
```
dbtext_database_path:mongodata
```
- TextTest **merge-copies** the folder into each sandbox: the test's own copy first, then the suite's,
  *without overwriting*. So the override unit is **one table/collection file**: a test's
  `mongodata/VendingMachine/Bank.json` replaces the shared `Bank.json`, and every other file still
  comes from the shared folder. A test can't add or remove single rows from a shared file; it copies
  the whole file and edits it. A file with a *different* name is loaded as well as the shared ones.
- It adds the **"Database setup run"** option (below).
- The name is a key: `dbtext_database_path:mongodata` sets the entry `default`.
- Name the result files in the rig; the convention is `db_<database>_created.<app>` and so on, which
  TextTest picks up without further config.

**B. `copy_test_path` and `[collate_file]`** (used by tutorial_database):
```
copy_test_path:db_tables
copy_test_path:empty_db.sql

[collate_file]
created:created.json
updated:updated.json
deleted:deleted.json
[end]
```
- A test's own `db_tables` **replaces the whole shared folder**: no merging, so it must hold every
  table the test needs. A test with no `db_tables` anywhere starts with **empty tables**, which is
  how to test "a brand new customer". customer_sync has no shared `db_tables` at all; every test that
  needs data has its own.
- The rig writes `created.json` etc. and `[collate_file]` makes them `created.<app>` results.
- No setup-run option; make new starting states by hand or from an existing database (below).

**C. `copy_test_path_merge` with `.table` files** (used by opensourcepos): a test **adds rows** to
the suite's tables instead of replacing them.
```
copy_test_path_merge:ospos_items.table
copy_test_path_merge:ospos_item_quantities.table
copy_test_path_merge:ospos_people.table
copy_test_path_merge:ospos_customers.table
```
- For a *file*, `copy_test_path_merge` appends every level's copy, the suite's first
  (texttest-commandline, "Test data and the sandbox"). With one file per table in the suite folder
  and some in a test folder, the test's rows come after the suite's in the sandbox copy. JSON can't
  be merged like that (two lists appended aren't valid JSON), but dbtext's older **`.table`**
  format can:
  ```
  ROW:1
     item_id: 1
     item_number: 1001
     name: Coffee Beans 250g
     description: 
     unit_price: 8.00
     reorder_level: 5
  ```
  A line starting `ROW` starts a row; every other line with a `:` is `column: value`, split at the
  first `:` and stripped, so an empty value is an empty string and **`None` is NULL** (there's no
  way to write the string "None"). Two more values aren't text: one starting `0x` is read as a
  hex number and stored as 8 bytes of binary (so `0x1F` can't be stored as a string, and `0xyz`
  stops the load), and `<blob data>` reads a blob file. `${VAR}` is expanded from the environment.
  dbtext opens the file in Python's default encoding: cp1252 on Windows up to Python 3.14, UTF-8
  from Python 3.15. So a non-ASCII file can read differently under two Pythons: keep it ASCII
  (from the dbtext 2.3.1 source, not tried).
- **End every `.table` file with a newline.** TextTest appends the files exactly as they are. If
  the suite's file has no newline at the end, its last line and the test's `ROW` line become one
  (`unit_price: 9.50ROW:2`), so no new row starts: the test's values replace the suite's last
  row, and that row disappears without any error (checked with dbtext 2.3.1's parser). Editors
  usually add the newline; files a script or an agent writes often don't. A suite row missing
  from one test is the sign.
- **A test's rows need exactly the suite's columns, in the same order.** dbtext inserts every row
  of a file with the column list of its first row, which in a merged file is the suite's first row
  (the same rule as for JSON, see [sql.md](sql.md)). With this way the files are often written by
  different people, so check it when adding a test's file.
- **Every table any test fills needs its own config line.** A `.table` file with no line isn't
  copied.
- **A test can only add rows**, not remove or change the suite's: a test that needs a row absent
  uses different data, or a suite of its own.
- **`dumpchanges` compares only with `<table>.json`** (a TODO in dbtext's source), so `.table`
  starting data can't be its baseline. Write the start state as JSON after loading and compare
  with that (see "When the program makes its own schema"), which is better anyway when the schema
  brings rows of its own.
- **Where data goes**: rows most tests in a suite use go in the suite's folder; rows only one test
  uses go in that test's folder, and nowhere else. When a second test needs a row, move it up. OSPOS's
  shop suite started with one item at suite level; each item moved up as a second test used it.

Use A when most tests share one data set and differ in a table or two; B when each test's data is
small and its own, or when the suite is simpler without dbtext-specific config (as in a tutorial);
C when tests share most rows and each adds a few of its own.

## Giving the program its database

The program must use the rig's private database, never its normal configuration. Ways, from the
examples:
- an **environment variable** the program already reads (ASP.NET:
  `my_env["VendingMachineDatabase:ConnectionString"] = db_conn_string`; newsletter: `USERS_DB_NAME`);
- an **argument**: birds_insects' `load_observations.py` takes a SQLAlchemy URL;
- **in-process**, when the program is Python: the rig imports it and calls its entry point with the
  URL (`load_observations.main(db.database_url())`), or, for legacy code with no entry point at all,
  passes dbtext's own connection to the data-access layer:
  ```python
  conn = db.make_connection(testdbname)
  try:
      CustomerSync(CustomerDataAccess(conn)).syncWithDataLayer(externalRecord)
  except ConflictException as e:
      print(f"ConflictException: {e}")     # an expected failure becomes part of stdout
  finally:
      conn.close()
  ```

If the program has no way to be pointed at another database, adding one is the change that makes it
testable; ask the user. Keep the database or schema names the same as in production where the data
folder names them.

Let the program **finish writing before dumping**: stop it, or wait for its last request, before the
rig writes the changes.

## When the program makes its own schema

Some programs have no schema file: the tables come from running their **migrations** (CodeIgniter's
`php spark migrate`, Rails, Django, Flyway, EF Core), which often also insert rows: settings,
permissions, an administrator. OSPOS's rig ([`test_rig.py`](https://github.com/emilybache/opensourcepos/blob/texttest_demo/texttest/test_rig.py)) shows what that takes:

- **Run the program's own migration command** against the private database, pointed at it the same
  way as the program (see "Giving the program its database"). Then **check it worked**: `spark
  migrate` exits with 0 even when it can't reach the database, so the rig queries a table the
  migrations make (`ospos_migrations`) and stops with an error if it isn't there.
- **Compare with the state after loading, not with the starting files.** The migrations' own rows
  aren't in the starting data, so `dumpchanges` against the starting files reports hundreds of
  them as created in every test. After migrating and loading, write the whole database as JSON
  into the sandbox, and compare with that:
  ```python
  db.populate_empty_db(str(snapshot), tables_dir=".", encoding="utf-8")   # schema, then *.table
  Path("db_start").mkdir()
  with db.make_connection(db.database_name) as connection:
      db.write_all_tables(str(Path("db_start", "${table_name}.json")), [], connection, "ospos_sessions")
  # ... run the use case, stop the server ...
  db.dumpchanges("db_{type}.ospos", tables_dir="db_start", exclude="ospos_sessions")
  ```
  The results then show only what the test did. The last argument of `write_all_tables` and the
  `exclude` of `dumpchanges` leave out tables that change on every request (here the session table)
  and say nothing about the scenario. `tables_dir="."` loads **every** `*.table` and `*.json`
  file at the top of the sandbox, so any other JSON file there is taken for a table and stops the
  load: keep other JSON files out of the sandbox's top folder, or put the table files in a folder
  of their own.
- **Migrations are slow: run them once and cache the result.** OSPOS's 49 migrations took about 20
  seconds per test. The rig migrates a scratch database only when the migrations change, saves it
  as a SQL file dbtext can load (one statement per `GO`), and every test loads that file in under a
  second. [`db_snapshot.py`](https://github.com/emilybache/opensourcepos/blob/texttest_demo/texttest/db_snapshot.py) has the general part:
  - the snapshot's name holds a **fingerprint** of what decides its contents (the migrations folder,
    a helper they use, and the snapshot code itself), so changing a migration builds a new one by
    itself; code the migrations call that isn't in the fingerprint means deleting the file by hand
    after changing it;
  - it lives in **TextTest's temporary folder** (`TEXTTEST_TMP`, normally `~/.texttest/tmp`), which
    outlives runs and is shared by every checkout, so a new worktree reuses it;
  - tests running in parallel may each build a missing snapshot; each writes under a temporary
    name and renames, so nobody reads half a file. Snapshots unused for 14 days are deleted.

  That saves about 20 seconds per test: the suite of eight browser tests runs in about 35
  seconds, plus 20 once after the migrations change.

## Reading the results

dbtext compares the database at the end with the starting files, row by row, **matched on the primary
key** (`_id` for MongoDB), and writes up to three files:

| File | Holds |
|---|---|
| `..._created...` | rows whose key wasn't there at the start |
| `..._updated...` | rows there at both ends but different: the **whole new row** |
| `..._deleted...` | rows gone at the end: the old row |

Each file lists the changed tables by name, rows with keys sorted. From tutorial_database's
`NewWildlifeObservations`:
```
observations: [
  {
    "date": "2022-08-06",
    "internalId": 1,
    "wildlifeId": 5
  },
  ...
]
wildlife: [
  {
    "internalId": 5,
    "name": "mosquito",
    "type": "insect"
  },
  ...
```
- **A file appears only when there's something in it, and no result file is a result.** A test that
  only reads gets none, so if a later change makes it write, a new file appears and the test fails.
- **Updates show the whole row, not the field that changed.** Keep rows small in test data so a
  reader can spot the change; compare with the starting JSON.
- **The matching depends on the key being right.** If dbtext can't find a table's primary key, it
  sorts rows into the wrong files without any error. This happens with SQLite and with tables that
  have no primary key; see [sql.md](sql.md).
- **Generated ids**: MongoDB's are replaced with stable names; in SQL databases they are numbers that
  come out the same every run anyway. See the backend file.
- **Timestamps the program writes** (`created_at: now`) are not replaced. Filter them with
  `[run_dependent_text]`, or better, give the program a fixed clock (see texttest-design). With the
  ODBC backends, a column of type `timestamp` **with a default** (MySQL's `DEFAULT
  current_timestamp()`) is left out of the results altogether, unless the environment variable
  `DB_TABLE_DUMP_INCLUDE_TIMESTAMP` lists its table (`base_odbc.py`, dbtext 2.3.1): OSPOS's
  `sale_time` needs no filter. For the same reason, leave such a column out of hand-written
  starting JSON and let the database fill it in: if the starting file gives it a value, every row
  of that table differs from it and shows as updated in every test.
- **Decimals** from MySQL/MariaDB and SQL Server can show as updated in every test, whenever the
  starting JSON was written by dbtext (see [mysql.md](mysql.md), "DECIMAL columns show as updated
  in every test").

## Making a new starting state

Three ways to get a test whose starting data isn't just a copy of another's:

1. **Edit the JSON by hand.** Fine for small changes, and the usual way in tutorial_database
   (customer_sync's exercise 3: "edit the json files in 'db_tables' to set up the different starting
   situations").
2. **Copy it from an existing database.** For legacy systems with a real database (or a copy of one),
   dbtext can write its tables as starting-data JSON. customer_sync's `test/dump_db.py`, run from the
   test folder that should get a `db_tables`:
   ```python
   with sqlite3.connect(".../src/legacy.db") as conn:
       legacy_db = dbtext.Sqlite3_DBText("legacy", conn)    # use this connection, don't create anything
       legacy_db.write_all_tables(os.path.join("db_tables", "${table_name}.json"), [], conn)
   ```
   Make the folder first (`os.makedirs("db_tables", exist_ok=True)`). Then trim it to the rows the
   test needs: a real database is too big to read in a diff.
3. **Let the program make it: the "Database setup run"** (only with `dbtext_database_path`):
   1. Copy a test that does the actions that produce the state, under the new test's name, and add it
      to `testsuite.<app>`.
   2. Run it with the setup option:
      ```
      texttestc -d . -a machine -con -t NewTest -dbtext-setup-default < /dev/null
      ```
      (In the GUI: "Database setup run" on the Running tab.) TextTest sets `TEXTTEST_DB_SETUP=1`, and
      the rig responds by writing the whole database into the sandbox's data folder (the call differs
      per backend; see its file). When the run finishes, TextTest **copies that folder into the test's
      own folder straight away, before any approval**, replacing files of the same name.
   3. Re-do what drives the test (new options, or re-record the requests) for the act you actually
      want to test, run it normally, read and approve.

   Points to watch:
   - **The setup run's own comparison is meaningless**: it still compares against the old results.
     And its effect is permanent: the next normal run starts from the saved state (running the setup
     on `InsertCoin` made the next run show two extra 25s). Run it on a copy, never on a test you
     want to keep, and check `git status` afterwards.
   - With a `[dbtext_database_path]` key other than `default`, the option is `-dbtext-setup-<key>` and
     the variable `TEXTTEST_DB_SETUP_<KEY>`.

## Running and approving

Nothing special: run, read the change files with the rest, approve (see texttest-running-tests).
Creating a database per test takes a moment: the vending machine suite's 4 tests take about 13
seconds together, most of it building and starting the .NET service. SQLite needs no server
start, so it adds least.

Run with `-keeptmp` and look in the sandbox when the starting data isn't what you expected: it keeps
the merged or copied data folder (and the database files, for MongoDB and SQLite; a LocalDB `.mdf`
is deleted when the database is dropped).

## Troubleshooting (any database)

- **A test's data is ignored**: check the folder layout matches the shared one exactly (for MongoDB
  the database folder level, `mongodata/<db>/<coll>.json`), that file names match table names, and
  that the rig's data folder name is the one dbtext reads (see [sql.md](sql.md) for how SQL backends
  choose it).
- **New rows appear as "updated", or deleted rows don't appear**: dbtext hasn't got the table's
  primary key. See [sql.md](sql.md).
- **The program connects to the wrong database**: the rig's connection isn't reaching it. Print the
  connection string or URL the program actually uses (filtering anything run-dependent, like a port).

## Known gaps

Not yet covered by these skills. Find out what happens before relying on one:
- `Postgres_DBText`: it shares the SQL base class, so expect it to work like the others, but its
  setup and results are unchecked.
- The setup run with SQLite or SQL Server (tutorial_database doesn't use `dbtext_database_path`). The
  folder `write_data(..., json_format=True)` writes to is named after the database name's prefix
  (see [sql.md](sql.md)), so for `ttdb_<pid>` it would be `tt/`, not `db_tables/`: check before
  relying on it.
- Several databases in one suite (several `[dbtext_database_path]` keys).
- The `dbMapping` argument of `create()` (substituting values in the starting data). The `.table`
  format is checked for loading, with MySQL (way C), but not for `write_data` without
  `json_format`, or with other databases.
- MySQL with a server that isn't on `localhost`; see [mysql.md](mysql.md) for what's checked about
  passwords.
- Running the vending machine suite on macOS or Linux (it has a `config.machine.posix` for the venv
  path, but has only been tested on Windows).
