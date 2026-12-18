# dbtext with MySQL and MariaDB

Part of the **texttest-database** skill: read its SKILL.md and [sql.md](sql.md) first. Verified with
`dbtext.MySQL_DBText` using
[texttest/newsletter-microservices](https://github.com/texttest/newsletter-microservices): its `users`
service (Python, SQLAlchemy with PyMySQL) keeps a `people` table in MySQL, and the rig in
`texttest/fixture.py` (app `news`) gives each test its own database. Points marked "OSPOS" come from
[emilybache/opensourcepos](https://github.com/emilybache/opensourcepos/tree/texttest_demo/texttest) (a PHP application on MariaDB, branch `texttest_demo`), whose
[`test_rig.py`](https://github.com/emilybache/opensourcepos/blob/texttest_demo/texttest/test_rig.py) subclasses `MySQL_DBText` for all of them.

## What's needed

**dbtext doesn't start a server.** `MySQL_DBText` connects to a MySQL or MariaDB server that is
**already running on `localhost`**, and creates a new *database* in it for each test. It connects
through ODBC, whatever driver the program itself uses. So the machine needs:
- the server installed and running (as a service), and a user that may create and drop databases
  (see "User and password" below);
- an empty database called **`master`**, which dbtext connects to first in order to create the
  others: `create database master;` once, from the `mysql`/`mariadb` prompt. Or do without it
  (OSPOS): connect with no database named, and pass that connection in:
  ```python
  server = TestMySQL.make_connection("")          # DATABASE= left empty
  db = TestMySQL(db_name, master_connection=server)
  db.create_empty_db()
  ```
  This also suits a test user that may only create databases with a given prefix (below);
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
keep it out of anything the tests print.

**A dedicated test user** (OSPOS) keeps the tests away from the developer's own databases:
```sql
CREATE USER 'texttest'@'localhost' IDENTIFIED BY '<password>';
GRANT ALL PRIVILEGES ON `osposdb\_%`.* TO 'texttest'@'localhost';
```
It can create, use and drop only databases named `osposdb_...`, so name the test databases to
match (`osposdb_<pid>`). OSPOS's subclass builds the whole connection string, since it also needs
the server, port and user; the password is wrapped in `{}` (with `}` doubled) so that `;` or `}`
in it can't break the string, and `%` is doubled because dbtext fills the template's `%s` with
the database name:
```python
@classmethod
def make_connection_string_template(cls):
    password = "{" + os.environ["TEXTTEST_MYSQL_PASSWORD"].replace("}", "}}") + "}"
    return (f"DRIVER={{{cls.get_driver()}}};SERVER=127.0.0.1;PORT=3306;USER=texttest;"
            f"PWD={password.replace('%', '%%')};OPTION=3;DATABASE=%s;")
```
Checked end to end with MariaDB: create, load, dump and drop as that user. On Windows a variable
set in the user's environment reaches only processes started afterwards: restart the terminal or
IDE (or the agent's session) after setting it.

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
data by hand, or with a query after loading. OSPOS needs the same override: its starting data has
customers referring to people, and stock referring to items.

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

## DECIMAL columns show as updated in every test

Whenever dbtext writes the start state as JSON, a `DECIMAL` column is `"8.00"` in the file
(dbtext's JSON writer turns `Decimal` into a string) but comes back from the database as
`Decimal('8.00')`, and the two never compare equal. So every row with a price or quantity is
reported as **updated**, in every test, though nothing changed. This covers OSPOS's rig (see
SKILL.md "When the program makes its own schema") and starting data copied from an existing
database (SKILL.md "Making a new starting state", way 2). SQL Server returns `Decimal` too, so
it has the same problem. Hand-written JSON numbers compare equal only when they're exact in
binary: `8.00` does, `0.10` doesn't. Turn decimals into strings when dbtext reads the table
(OSPOS):
```python
def convert_to_row_dicts(self, rows, colinfo):
    return [{name: str(value) if isinstance(value, Decimal) else value
             for name, value in row.items()}
            for row in super().convert_to_row_dicts(rows, colinfo)]
```
The results then show decimals as strings (`"quantity": "19.000"`), with the column's scale.
Check it once: a test that changes nothing in a table with decimals should have no updated file.
(The same override could go into dbtext itself.)

## Not yet checked

A server that isn't on `localhost`. `.table` starting data is checked for loading with MariaDB
(SKILL.md, way C), not for `write_data` in that format.
