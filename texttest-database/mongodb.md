# dbtext with MongoDB

Part of the **texttest-database** skill: read its SKILL.md first for the parts every database shares
(getting data into the sandbox, results, setup runs). Verified with `dbtext.LocalMongo_DBText`,
using [texttest/VendingMachineService](https://github.com/texttest/VendingMachineService)
(`IntegrationTests/`, app `machine`) and
[texttest/restful-booker](https://github.com/texttest/restful-booker/tree/with_texttests)
(`integration_tests/`, app `rb`).

## What's needed

- **MongoDB installed locally**, but not running as a service the tests use: dbtext starts its own
  `mongod` per test, on a free port. `LocalMongo_DBText` looks for `mongod.exe` under
  `C:\Program Files\MongoDB` (or `Program Files (x86)`, newest version first) on Windows, and runs
  `mongod` from PATH elsewhere. Otherwise it fails with
  `RuntimeError: Could not find MongoDB, have you installed it?`. Check with
  `ls "C:/Program Files/MongoDB/Server/"*/bin/mongod.exe` or `which mongod`.
- **`dbtext` and `pymongo`** in the rig's Python, e.g. a `requirements.txt` next to the suite:
  ```
  capturemock
  dbtext
  pymongo
  ```

## Layout

```
IntegrationTests/
  config.machine                  # dbtext_database_path:mongodata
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
- An `_id` that is a valid ObjectId string is inserted as an `ObjectId`; any other string `_id` stays
  a string. **A number as `_id` crashes `create()`** with a `TypeError` (dbtext only catches
  `InvalidId`), so write numeric ids as strings (`"_id": "7"`). Give every document an `_id`: changes
  are worked out by matching `_id`s. `"_id": null` gets a new ObjectId on every run.
- A collection file with invalid JSON is skipped with a warning on stderr
  (`WARNING: DbText found invalid json in MongoDB data file at ...`), so the test fails on stderr
  rather than silently running with less data.
- Databases named `admin`, `config` and `local` are ignored.

## The test rig

```python
import os, sys, logging
import dbtext

testdbname = "ttdb_" + str(os.getpid())   # folder for mongod's files, unique per run
with dbtext.LocalMongo_DBText(data_dirname="mongodata", db_dirname=testdbname) as db:
    db.create(transactions=False)
    if not db.setup_succeeded():          # catches little: see below
        logging.error("Failed to start mongodb")
        sys.exit(1)
    db_conn_string = "mongodb://localhost:" + str(db.port)

    # ... start the program with db_conn_string, drive it, stop it ...

    if "TEXTTEST_DB_SETUP" in os.environ:
        db.dump_data_directory("mongodata")
    db.dump_changes("machine")             # the app name: writes db_<database>_<type>.machine
```

- **`create()`** starts `mongod --port 0 --dbpath <db_dirname> --quiet`, reads the port it picked from
  its log, loads every `mongodata/<db>/<coll>.json` and inserts it. The paths are relative to the
  sandbox, so it gets the merged data and the database files stay in the sandbox. Leaving the `with`
  block stops `mongod`.
- **`setup_succeeded()` is nearly always true**: it only checks that a client object was made, which
  happens even after "Database was not primary even after waiting 60 seconds". Worse, if `mongod`
  exits before printing "Waiting for connections" (a bad `--dbpath`, a version that can't read the
  files), `create()` **waits forever** for that line. Run such suites with a time limit
  (`kill_timeout` in the config, or the CI job's own), and pass `logfile=` to `create()` so
  `mongod`'s output is kept for reading.
- **`transactions=False`** starts a plain server. `True` (the default) starts a one-member replica set
  so the program can use transactions; only ask for it if the program does.
- **Passing the connection**: the vending machine service reads ASP.NET configuration, so the rig sets
  `my_env["VendingMachineDatabase:ConnectionString"] = db_conn_string`. Keep the database *name* the
  same as in production, since the data folder names it.
- **Print the connection string** if it helps a reader, but filter the port, which changes every run:
  ```
  [run_dependent_text]
  stdout:attaching to db mongodb://localhost:\d+{REPLACE port}
  ```
- The vending machine rig sleeps a second after replaying its requests and then terminates the
  service, before `dump_changes`.
- **Setup run**: `db.dump_data_directory("mongodata")` writes the whole database into the sandbox's
  `mongodata` and then deletes the collection files that are identical to what was loaded, so the
  test's `mongodata` ends up with only the collections that changed, in full.

## Results

`dump_changes("machine")` writes `db_<database>_created.machine`, `_updated` and `_deleted`. From
`InsertCoin`, which puts a 25 into the machine:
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

**Generated ids are replaced** in `created` files: an ObjectId (or a non-numeric string, or a
numeric *string* over 1,000,000; a number `_id` is never replaced, however large) becomes `<COLLECTION>_ID_<n>`, e.g. `ORDERS_ID_1`, and other fields in those created
documents that held the same id are replaced too, but only **top-level fields holding the id as a
string**. A reference stored as an `ObjectId`, inside a sub-document or in an array, or in an
`updated` document, keeps the raw id, which changes every run: filter it, or store references as
strings. So a newly inserted document gives the same result
every run. Ids in `updated` and `deleted` files come from your data, so they're stable anyway. An id
the *program* numbers itself is left alone when it's a small number. From restful-booker's
`create_new_booking`:
```
bookings: [
  {
    "_id": "BOOKINGS_ID_1",
    ...
    "bookingid": 4,
```
`bookingid` is the service's own counter, so it's the same every run and is worth checking.

## Troubleshooting

- **`RuntimeError: Could not find MongoDB, have you installed it?`**: no `mongod` where dbtext looks
  (above). Install MongoDB Community Server in the default location.
- **The test hangs in `create()`**: `mongod` exited before it was ready; see `setup_succeeded()`
  above.
- **`TypeError: id must be an instance of (bytes, str, ObjectId), not <class 'int'>`** (bson 4.20)
  from `create()`: a numeric `_id`
  in the starting data.
- **"Failed to start mongodb" / `Database was not primary even after waiting 60 seconds`**: `mongod`
  started but wasn't ready. Run with `-keeptmp` and look in the sandbox (`ttdb_<pid>/`); try starting
  the same `mongod` by hand.
- **The program connects to a real database on 27017, or fails to connect**: the rig's connection
  string isn't reaching it. Print the string the program actually uses, as the vending machine
  service does (`using mongo connection string ...`).
