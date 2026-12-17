# dbtext with MySQL and MariaDB

Part of the **texttest-database** skill: read its SKILL.md and [sql.md](sql.md) first. Verified with
`dbtext.MySQL_DBText` using
[texttest/newsletter-microservices](https://github.com/texttest/newsletter-microservices): its `users`
service (Python, SQLAlchemy with PyMySQL) keeps a `people` table in MySQL, and the rig in
`texttest/fixture.py` (app `news`) gives each test its own database.

## What's needed

**dbtext doesn't start a server.** `MySQL_DBText` connects to a MySQL or MariaDB server that is
**already running on `localhost`**, and creates a new *database* in it for each test. It connects
through ODBC, whatever driver the program itself uses. So the machine needs:
- the server installed and running (as a service), and a user that may create and drop databases
  (see "User and password" below);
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

## User and password

dbtext's connection string is fixed
(`DRIVER={...};SERVER=localhost;USER=root;OPTION=3;DATABASE=...;`): user `root`, no password. That
suits a developer machine where local `root` has none, as in the newsletter example. Otherwise,
subclass it in the rig and add what your server needs, rather than changing the server:
```python
class TestMySQL(MySQL_DBText):
    @classmethod
    def make_connection_string_template(cls):
        return super().make_connection_string_template() + "PWD=" + os.environ["TEST_MYSQL_PASSWORD"] + ";"
```
Use it in place of `MySQL_DBText`. Take the password from the environment, not the test files, and
keep it out of anything the tests print. This has been checked only to the point that the server
receives the password (a wrong one is refused with "Access denied ... using password: YES").

## Layout and config

The newsletter example uses `dbtext_database_path`, with the program's own schema file:
```
users/schema.sql                    # CREATE TABLE people (...): the service's own schema
texttest/
  config.news                       # dbtext_database_path:mysqldata/users
  mysqldata/users/people.json       # one file per table, named after it
  AddUser/db_users_created.news
```
```json
[
  { "description": "On the origin of species", "name": "Charles Darwin", "title": "Dr." },
  ...
]
```
Changes are matched on the table's primary key (read from the database), so give every row its key.

## The rig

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
  folder the data came from. `tables_dir` is passed explicitly because the default would be
  `usersdb_tables` (see [sql.md](sql.md)).
- The SQL file is sent as one query unless `GO` lines split it; with several statements, put a `GO`
  after each. MySQL Connector/ODBC does refuse several statements in one query. To use a project's
  own `schema.sql` unchanged instead (it has no `GO` lines), run it from the rig one statement at a
  time, as below.
- The program needs a way to be given the database name (here `USERS_DB_NAME`, read by
  `users/src/database.py`); the server, user and port stay the program's defaults.
- **`drop()` in `finally`** (or use `with`). A database left by a crashed run stays on the server; it
  does no harm (each run has its own name) but clutters it. `SHOW DATABASES` lists them.
- The result, `db_users_created.news`:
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

## Foreign keys: dbtext's retry doesn't work with MySQL Connector/ODBC

dbtext loads the table files in any order, and a table whose insert fails on a foreign key is
retried after the others ([sql.md](sql.md)). It recognises that failure by catching
`pyodbc.IntegrityError` (`base_odbc.py`, dbtext 2.3.1). MySQL Connector/ODBC reports it as a plain
`pyodbc.Error` instead, so the first table loaded before the one it refers to (`pets.json` before
`types.json`) stops the whole load. Seen with Connector/ODBC 26.10 and pyodbc 5.5.0, on MariaDB.

Turn the checks off while loading instead, in a subclass (from Spring PetClinic's
[`petclinic_mariadb.py`](https://github.com/emilybache/spring-petclinic/blob/main/src/test/texttest/gui/petclinic_mariadb.py)):
```python
class PetClinicTestDB(MySQL_DBText):
    def read_tables_dir(self, connection, tables_dir):
        # The foreign keys are only checked once every row is in (see above)
        self.execute_setup_query(connection, "SET FOREIGN_KEY_CHECKS=0")
        try:
            super().read_tables_dir(connection, tables_dir)
        finally:
            self.execute_setup_query(connection, "SET FOREIGN_KEY_CHECKS=1")
```
The setting is per connection, so it doesn't affect the program, which then gets the database with
its foreign keys in force. Rows that break a key aren't caught while loading: check the starting
data by hand, or with a query after loading.

The same rig ran the project's own schema file one statement at a time, since the driver refuses
several in one query:
```python
with self.make_connection(self.database_name) as connection:
    for statement in SCHEMA_FILE.read_text(encoding="utf-8").split(";"):
        if statement.strip():
            self.execute_setup_query(connection, statement)
```
That simple split only works if no statement has a `;` inside a string or a stored procedure.

**If loading fails, don't dump the changes.** The rig's `dumpchanges` would compare an empty or
half-loaded database with the starting files and report every starting row as deleted, burying the
real error (in stderr) under a long, wrong result. Note that loading finished, and skip the dump if
it didn't.

## Not yet checked

A server that isn't on `localhost`, and the older `.table` data format.
