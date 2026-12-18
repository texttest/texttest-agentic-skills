# dbtext with SQL databases

Part of the **texttest-database** skill: read its SKILL.md first. This file is what the SQL backends
(`Sqlite3_DBText`, `MSSQL_DBText`, `MySQL_DBText`, and probably `Postgres_DBText`) have in common,
since they share one base class, `DBText`. Then read the file for your database:
[sqlite.md](sqlite.md), [sqlserver.md](sqlserver.md) or [mysql.md](mysql.md).

Examples are from [texttest/tutorial_database](https://github.com/texttest/tutorial_database)
(`with_tests` branch) unless marked otherwise.

## Schema from SQL, rows from JSON

```
birds_insects/test/
  config.birds
  test_rig.py
  empty_db.sql                 # CREATE TABLE ...: the tables, no rows
  db_tables/                   # shared starting rows
    wildlife.json              # one file per table, named after it
  NewWildlifeObservations/
    observations.csv
    created.birds
```
A table file is a JSON list of rows, column names as keys:
```json
[
  { "internalId": 1, "name": "Blackbird", "type": "bird" },
  { "internalId": 2, "name": "Magpie",    "type": "bird" }
]
```
- A table with no file starts empty. Tables are loaded in any order; a table file whose insert fails
  a foreign key constraint is retried **as a whole** after the others, up to five rounds. That only
  helps between tables: rows in one table that reference each other must be in dependency order.
  The retry needs the driver to report the failure as `pyodbc.IntegrityError`; MySQL Connector/ODBC
  doesn't, so there it doesn't happen (see [mysql.md](mysql.md)).
- **Give every row its primary key**, explicitly. If a single-column key is missing from some rows,
  dbtext fills it in with the row's position in the file, starting at 0, which is rarely what the
  program expects.
- Explicit values for auto-numbered key columns are fine: SQLite accepts them, and on SQL Server
  dbtext retries the insert with `IDENTITY_INSERT` on.
- **Write every column in every row, in the same order.** dbtext compares a row as a whole, and
  the insert takes its column list from the *first* row and the values from each row in its own
  order. So when *every* row leaves out a nullable column, it comes back from the database as
  `null`, differs from the starting row, and is reported as **updated** on every run, even
  untouched. When only a later row leaves it out, the load fails ("Incorrect number of bindings
  supplied" on SQLite). And a row with its keys in a different order puts values in the wrong
  columns (or fails to insert).
- Use `null` for NULL. Write dates and datetimes in the starting data exactly as the database
  returns them, or the row shows as updated. Through pyodbc (SQL Server, MySQL) they come out as
  Python's ISO strings: dates as `"2022-08-06"`, datetimes with a `T`, `"2022-08-06T14:30:00"`.
  SQLite returns the stored text unchanged instead, e.g. `"2022-08-06 14:30:00.000000"` for a
  datetime written through SQLAlchemy (see [sqlite.md](sqlite.md)).

The SQL file is read like this:
- lines starting `--`, blank lines and any line *containing* `USE [` are skipped, and so are lines
  from one starting `/*` to one ending `*/`. Keep `/* */` comments on lines of their own: a line
  like `/* note */ CREATE TABLE ...` doesn't end in `*/`, so it and every line after it, up to one
  that does, are skipped;
- a line saying just `GO` (or `go`) ends a batch, and each batch is sent as **one query**. Without
  `GO` lines, the whole file is one query. SQLite runs it with `executescript`, so several statements
  are fine; SQL Server accepts several `CREATE TABLE`s in one batch (tutorial_database's
  `empty_db_mssql.sql` has two and no `GO`); for MySQL, put a `GO` after each statement in case the
  connection runs only one statement per query.

Where the program has its own schema file, use that rather than a copy for the tests. Where it
doesn't (as in the tutorial, which keeps `empty_db.sql` in the test folder), the copy can drift
from production; say so to the user.

## The rig

The shape is the same for every SQL backend; only the class and connection differ:

```python
testdbname = "ttdb_" + str(os.getpid())    # unique per test run, and names the data folder (below)
with SqliteTestDB(testdbname) as db:        # leaving the block drops the database
    db.create(sqlfile="empty_db.sql")       # create the tables, load db_tables/*.json if it exists

    # Act: run the program against this database (see SKILL.md, "Giving the program its database")
    load_observations.main(db.database_url())

    db.dumpchanges("{type}.json", exclude="sqlite_*")   # created.json, updated.json, deleted.json
```

- **`create(sqlfile=None, encoding=None, tables_dir=None)`** (pass `tables_dir` by keyword: the
  second positional argument is the SQL file's encoding) creates the database, runs the SQL file, then loads every
  `*.json` in `tables_dir`. A missing `tables_dir` isn't an error: the tables stay empty. A missing
  `sqlfile` is: `ValueError: file empty_db.sql not found`, usually a missing `copy_test_path`.
- **`dumpchanges(table_fn_pattern, tables_dir=None, exclude="")`** compares every table with
  `<tables_dir>/<table>.json` and writes the changes. `{type}` in the pattern becomes `created`,
  `updated` or `deleted`: `"{type}.json"` for the `[collate_file]` setup,
  `"db_users_{type}.news"` for the `dbtext_database_path` one. It reads **only `.json`** files
  as the start state, even though `create()` loads `.table` files too: with `.table` starting
  data, or rows the schema inserts itself, write the start state as JSON after loading and pass
  that folder (SKILL.md, "When the program makes its own schema").
- **`exclude`** leaves out the database's own tables: `"sqlite_*"` for SQLite, `"trace*"` for SQL
  Server. It's a comma-separated list, matched as patterns only if it contains a `*`; otherwise names
  must match exactly.
- `with` (or `drop()` in a `finally`) removes the database, which matters for server databases: one
  left by a crashed run clutters the server.

### The database name decides the data folder

When `tables_dir` isn't given, `create()` and `dumpchanges()` use a folder named after the part of the
database name before `db_`:

| Database name | Default `tables_dir` |
|---|---|
| `ttdb_1234`, `databasedb_1234` | `db_tables` |
| `usersdb_1234` | `usersdb_tables` |

That's why tutorial_database names its databases `ttdb_<pid>`: everything then finds `db_tables`
without being told. With any other name, pass `tables_dir` to both calls, as the MySQL example does.
`write_data(dir, json_format=True)`, for the setup run, writes into `<dir>/<prefix>` instead
(`usersdb_...` writes `<dir>/users`), so choose the name and folder layout together.

## Primary keys: get them right or the results are wrong

dbtext sorts rows into created/updated/deleted by matching primary keys between the starting JSON and
the table at the end. It asks the database driver for each table's key, and when it gets none, every
row has the same empty key, so **without any error**:
- if the table had starting rows, every new or changed row is reported as **updated**, and nothing is
  ever **created**, or **deleted** (except when the table ends up empty: then every row is deleted);
- if the table started empty, everything is created (which looks right, and hides the problem).

This happens:
- **always with SQLite**, whose Python driver can't report keys: override `get_primary_key_columns`
  (see [sqlite.md](sqlite.md));
- **for tables without a primary key**, on any database, such as a link table
  (customer_sync's `customer_shoppinglists`). Fall back to keying on all columns, so a row is only
  ever created or deleted, which is what a change to a link table is:
  ```python
  # SQL Server: keep the real key where there is one
  def get_primary_key_columns(self, ttcxn, tableName):
      return super().get_primary_key_columns(ttcxn, tableName) or \
          tuple(col.column_name for col in ttcxn.cursor().columns(table=tableName))
  ```

Check it once: make a test that inserts a row into a table that has starting data, and see that the
row is in the created file.

## Generated ids

dbtext doesn't replace ids in SQL results the way it does for MongoDB, and needn't: in a fresh
database, auto-numbered keys (SQLite `AUTOINCREMENT`, SQL Server `IDENTITY`, MySQL
`AUTO_INCREMENT`) and a program's own `MAX(id) + 1` all continue from the highest key in the starting
data, so they come out the same every run. In `NewWildlifeObservations` the starting data has
wildlife 1-4, and the new ones are 5 and 6, with the observations pointing at them:
```
wildlife: [
  { "internalId": 5, "name": "mosquito", ... },
```
These numbers are worth reading: a wrong foreign key shows up as a wrong number.

## One suite, two databases

tutorial_database runs the same tests, with the same expected results, on SQLite (the default,
anywhere) and on SQL Server (Windows), chosen by a TextTest **variation**:
```
# environment.birds        (always read)
PYTHONPATH:${TEXTTEST_ROOT}/../src

# environment.birds.mssql  (read as well when run with -v mssql)
TUTORIAL_DATABASE:mssql
```
```python
DATABASE = os.getenv("TUTORIAL_DATABASE", "sqlite")
TestDB = MssqlTestDB if DATABASE == "mssql" else SqliteTestDB
```
Each class carries what differs (`schema_file`, `exclude_tables`, `database_url()`), so `main()`
doesn't change. Run with `texttestc -a birds -d test -v mssql`.

This gives fast, server-free tests for everyday use, and a check against the real dialect when it
matters. What had to be done to make the results identical:
- **One schema file per dialect** where they differ: `INTEGER PRIMARY KEY AUTOINCREMENT` (SQLite) vs
  `INT IDENTITY(1,1)` (SQL Server). customer_sync manages with one file because its ids are plain
  `INT`s the program numbers itself.
- **Case sensitivity**: SQL Server compares strings ignoring case by default, SQLite doesn't, so
  "bumblebee" in the input matched "Bumblebee" in the data only on SQL Server. The SQLite schema says
  `name VARCHAR(100) COLLATE NOCASE` to behave the same.
- **Primary-key handling** for both (above), and each database's own tables excluded.

If the results differ between the two, that's a real difference in how the program behaves on each
database; don't filter it away without telling the user.

When only one of the databases writes the change files (spring-petclinic dumps rows only on
MariaDB, not on its in-memory H2), the change files are **results of that version alone**. They
don't exist until someone runs the version and approves them into it (`db_*.<app>.mariadb`, not
`db_*.<app>`). Adding the version isn't finished until that's done; see texttest-versions,
"Adding a version".
