# dbtext with Microsoft SQL Server

Part of the **texttest-database** skill: read its SKILL.md and [sql.md](sql.md) first. Verified with
`dbtext.MSSQL_DBText` (dbtext 2.3.1) on Windows, using
[texttest/tutorial_database](https://github.com/texttest/tutorial_database) (`with_tests` branch,
run with `-v mssql`), whose rig works with SQL Server Express LocalDB or a SQL Server Express
instance.

## What's needed

dbtext creates a new database per test in a SQL Server that is already there; it doesn't start one.
The machine needs:
- **SQL Server Express LocalDB** (preferred for tests: it starts on demand, needs no service, and
  dbtext puts each test's database files in its sandbox), **or a SQL Server instance** such as SQL
  Server Express (`.\SQLEXPRESS`). Both come from the SQL Server Express installer
  (https://www.microsoft.com/sql-server/sql-server-downloads): "Basic" installs Express; "Download
  Media" > "LocalDB" downloads `SqlLocalDB.msi`. Check LocalDB with `SqlLocalDB info`, which should
  list `MSSQLLocalDB`.
- **Microsoft ODBC Driver for SQL Server**, e.g. `winget install Microsoft.msodbcsql.18`. dbtext uses
  the highest-named driver starting `ODBC Driver`, else one starting `SQL Server`. Check with
  `python -c "import pyodbc; print(pyodbc.drivers())"`.
- **`dbtext` and `pyodbc`** in the rig's Python (in `pyproject.toml`:
  `"pyodbc>=5 ; sys_platform == 'win32'"` keeps it out of other platforms' environments). SQLite
  runs without it, but then its errors appear as `NameError: name 'pyodbc' is not defined` (see
  [sqlite.md](sqlite.md), "Troubleshooting"); install it everywhere if that gets in the way. On
  macOS and Linux, pyodbc also needs the **unixODBC** library (`brew install unixodbc`,
  `apt install unixodbc`). Without it, importing pyodbc raises `ImportError`, which dbtext doesn't
  catch (it catches only `ModuleNotFoundError`), so `import dbtext` itself fails, even for SQLite or
  MongoDB. (From pyodbc's packaging; not tried.)

The rig can't install these, so check them before the first run and tell the user what's missing.
tutorial_database's `build_and_run.py --mssql` does these checks before starting TextTest.

## Connecting

The default connection string is for LocalDB, logging in as the current Windows user:
```
DRIVER={ODBC Driver 18 for SQL Server};SERVER=(localdb)\MSSQLLocalDB;Integrated Security=true;DATABASE=%s;
```
It connects to the `master` database first, which every SQL Server has, and runs `CREATE DATABASE`.
With LocalDB, the database's `.mdf` file is created in `$TEXTTEST_SANDBOX`, so it goes with the
sandbox. Dropping the database at the end deletes it, so `-keeptmp` does **not** keep it: to look at
the data after a run, dump it from the rig before the `with` block ends. With another server, the files go wherever that server keeps them, so dropping the database
at the end matters (`with` does it).

For anything else, override `make_connection_string_template` in a subclass. tutorial_database's,
which also takes a server name from an environment variable:
```python
class MssqlTestDB(dbtext.MSSQL_DBText):
    exclude_tables = "trace*"            # SQL Server's own tables (trace_xe_*), not the program's

    @classmethod
    def make_connection_string_template(cls):
        server = os.getenv("TUTORIAL_MSSQL_SERVER") or default_mssql_server()   # None for LocalDB
        if server:  # log in to the server as the current Windows user
            template = "DRIVER={" + cls.get_driver() + "};SERVER=" + server + ";Trusted_Connection=yes;DATABASE=%s;"
        else:
            template = super().make_connection_string_template()
        # ODBC Driver 18 encrypts connections by default, and a local server's certificate is self-signed
        return template + "TrustServerCertificate=yes;"

    def get_primary_key_columns(self, ttcxn, tableName):
        # a table without a primary key is keyed on all its columns, see sql.md
        return super().get_primary_key_columns(ttcxn, tableName) or \
            tuple(col.column_name for col in ttcxn.cursor().columns(table=tableName))

    def database_url(self):
        from sqlalchemy.engine import URL
        return URL.create("mssql+pyodbc", query={"odbc_connect": self.get_connection_string()})
```
- **`TrustServerCertificate=yes`** is needed with ODBC Driver 18 against a local server; without it
  the connection fails on the certificate.
- For SQL login rather than Windows login, `MSSQL_DBText.set_connection_string_template(server, user,
  password)` sets `UID`/`PWD`. Take the password from the environment, never the test files. Call it
  **before constructing** the object (the constructor connects to `master` straight away), and note
  that the string it makes has no `TrustServerCertificate=yes;`, so with ODBC Driver 18 against a
  local server add it: `MSSQL_DBText.connectionStringTemplate += "TrustServerCertificate=yes;"`
  (`cls.` only inside a classmethod), or build the
  string in `make_connection_string_template` as above.
- The template is worked out once per process and cached on the class.
- `get_connection_string()` gives the test database's ODBC string: pass it to a program using
  `pyodbc` directly, or wrap it as above for SQLAlchemy. A .NET program needs an ADO.NET string
  (`Server=...;Database=...;Trusted_Connection=True;TrustServerCertificate=True`) built from the same
  server and `db.database_name`.

The rig is otherwise the one in [sql.md](sql.md), with `exclude=db.exclude_tables`.

## Dialect points

- Auto-numbered keys are `INT IDENTITY(1,1)`. Starting data may give them explicit values: dbtext
  retries the insert with `IDENTITY_INSERT` on, and new rows continue from the highest.
- String comparison ignores case under the default collation.
- Several `CREATE TABLE` statements can go in one batch, with no `GO` between them; `GO` is still
  needed before statements that must start a batch (`CREATE VIEW`, `CREATE PROCEDURE`).
- `DATETIMEOFFSET` columns are converted to text in the results.
- `DECIMAL` and `NUMERIC` columns come back as Python `Decimal`, so with starting JSON written by
  dbtext they show as updated in every test. Use the override in [mysql.md](mysql.md), "DECIMAL
  columns show as updated in every test" (from the dbtext 2.3.1 source, not tried on SQL Server).
- dbtext drops the database by switching it to single-user mode first, which disconnects anything
  still connected, such as a program that hasn't exited.

## Troubleshooting

- **`RuntimeError: No suitable drivers found for SQL Server LocalDB, is it installed?`**: no ODBC
  driver for SQL Server (despite the message, it's the driver that's missing). Install one.
- **`RuntimeError: No recognised default LocalDB instance found, is it installed correctly?`**:
  `SqlLocalDB info` doesn't list `MSSQLLocalDB` (or `v11.0`). Install LocalDB, or point the rig at
  another server as above.
- **SSL / certificate errors on connecting**: add `TrustServerCertificate=yes;`.
- **Login failed**: with Windows login, the current user must be allowed on that server (an Express
  install adds the installing user); otherwise use SQL login.
- **Leftover `ttdb_*` databases** on a server, after crashed runs: harmless, since names are unique
  per run, but drop them now and then (`SELECT name FROM sys.databases`).
