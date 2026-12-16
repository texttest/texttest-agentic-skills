# dbtext with SQLite

Part of the **texttest-database** skill: read its SKILL.md and [sql.md](sql.md) first. Verified with
`dbtext.Sqlite3_DBText` (dbtext 2.3.1) using
[texttest/tutorial_database](https://github.com/texttest/tutorial_database) (`with_tests` branch),
whose two exercises run on Windows, macOS and Linux.

SQLite is the easiest database to test with: **no server, nothing to install** beyond Python's
built-in `sqlite3` and `dbtext`. Each test's database is a file in its sandbox. Use it when the
program uses SQLite, and consider it for running most tests of a program whose SQL is portable (see
"One suite, two databases" in [sql.md](sql.md)).

## How `Sqlite3_DBText` works

- `make_connection(name)` is `sqlite3.connect(f"{name}.db")`, relative to the working folder, which
  is the sandbox. So `ttdb_1234` is the file `ttdb_1234.db` there.
- `create()` doesn't create anything itself (the file appears on first connection); it runs the SQL
  file with `executescript`, so several statements need no `GO` lines, then loads the JSON.
- `drop()` does nothing; the file goes when TextTest cleans the sandbox, and stays with `-keeptmp`,
  where you can open it with any SQLite tool.
- The constructor also connects to a database called `master`, as all SQL backends do, which for
  SQLite creates an empty `master.db` in the sandbox. Harmless; ignore it.
- `make_connection()` returns a plain `sqlite3` connection, which a Python program can use directly
  (customer_sync's data-access layer is handed one). It is not in autocommit mode: the program must
  commit, as it would in production.

## The rig: the primary-key override is required

`Sqlite3_DBText` can't find primary keys (the `sqlite3` cursor has no `primaryKeys`), and without them
the change files are wrong (see "Primary keys" in [sql.md](sql.md)). Always subclass it:

```python
import os
import dbtext
import load_observations

class SqliteTestDB(dbtext.Sqlite3_DBText):
    """A temporary SQLite database, created as a file in the current (TextTest sandbox) directory"""

    def get_primary_key_columns(self, ttcxn, tableName):
        # dbtext can't find primary keys in SQLite by itself, and needs them to tell created rows from
        # updated ones. A table without a primary key is keyed on all its columns.
        columns = list(ttcxn.execute(f"PRAGMA table_info({tableName})"))
        return tuple(col[1] for col in columns if col[5]) or tuple(col[1] for col in columns)

    def database_url(self):
        return f"sqlite:///{self.database_name}.db"      # for SQLAlchemy

def main():
    testdbname = "ttdb_" + str(os.getpid())
    with SqliteTestDB(testdbname) as db:
        db.create(sqlfile="empty_db.sql")
        load_observations.main(db.database_url())
        db.dumpchanges("{type}.json", exclude="sqlite_*")   # sqlite_sequence etc. are SQLite's own

if __name__ == "__main__":
    main()
```
with, in `config.birds`:
```
copy_test_path:observations.csv
copy_test_path:empty_db.sql
copy_test_path:db_tables

[collate_file]
created:created.json
updated:updated.json
deleted:deleted.json
[end]
```

`exclude="sqlite_*"` matters with `AUTOINCREMENT`: SQLite keeps the counters in `sqlite_sequence`,
which would otherwise appear in every created file.

A program that takes a file name rather than a URL gets `f"{db.database_name}.db"`; one run as a
separate process gets the same path, since it starts in the sandbox too.

## Dialect points

- Column types are loose: SQLite stores what it's given, and dbtext returns the stored text
  unchanged (no conversion to Python dates). A datetime written by SQLAlchemy comes out as
  `"2022-08-06 14:30:00.000000"`, with a space, not the `T` the pyodbc databases give: write the
  starting data that way.
- String comparison is case-sensitive by default (`COLLATE BINARY`); `COLLATE NOCASE` on a column
  makes it behave like SQL Server's and MySQL's defaults.
- Foreign keys aren't enforced unless the program runs `PRAGMA foreign_keys = ON`, so starting data
  with a dangling reference loads without complaint.
- For a legacy SQLite database, copy its rows into starting data with `write_all_tables` (see
  "Making a new starting state" in SKILL.md); its `.sql` dump (`sqlite3 legacy.db .dump`) is a start
  for the schema file, after removing the `INSERT`s.

## Troubleshooting

- **`NameError: name 'pyodbc' is not defined`** after an SQLite error: dbtext's error handling
  catches `pyodbc` exceptions even for SQLite, so without `pyodbc` installed any failure while
  creating or loading turns into this `NameError`. Read the exception *above* it in the traceback
  ("During handling of the above exception...") for the real error. Installing `pyodbc` (it needs no
  ODBC driver to import) gives the usual message instead; on macOS and Linux it does need the
  unixODBC library, see [sqlserver.md](sqlserver.md). It also means a foreign-key failure on
  SQLite (`sqlite3.IntegrityError`) is never retried; that only matters with
  `PRAGMA foreign_keys = ON` in the schema.
- **New rows are reported as updated, or nothing is ever deleted**: the `get_primary_key_columns`
  override is missing.
- **`ValueError: file empty_db.sql not found`**: the schema file isn't in the sandbox; add
  `copy_test_path:empty_db.sql` (or name it with a path the rig can reach).
- **`sqlite3.OperationalError: no such table`** from the program: it opened a different file from the
  rig's, e.g. a relative path resolved from another folder, or the production default. Print the path
  or URL the program uses.
