# Db Common Lib

A small, consistent interface for switching between database providers (similar in spirit to ADO.NET). One session API; provider-specific quirks stay in the connection layer.

## Overview

Supports **SQLite**, **MySQL**, **PostgreSQL**, **SQL Server**, **Oracle**, and **CockroachDB** behind a common `Session` / connection interface.

Unit and integration tests under `tests/` show usage.

## Install (local)

This project is developed as a local package (`sb_db_common`). From the repo root:

```bash
pip install -e .
```

Do not rely on an older PyPI copy if you are working from this source tree.

## Exposed API

```python
from sb_db_common import (
    SessionFactory, Session, PersistentSession,
    ConnectionBase, MySqlConnection, PgSqlConnection, MsSqlConnection,
    SqliteConnection, OracleConnection, CockroachConnection,
    ManagedCursor,
    DataException, DatatypeException,
)
```

### Connections

**`ConnectionBase`** — Base for all providers. Holds `connection_string`, `database`, `connection`, `cursor`, and `provider_name`. Implements shared `execute`, `execute_lastrowid`, `fetch`, transaction helpers, and `normalize_query` (overridden per provider).

**Concrete providers** — `MySqlConnection`, `PgSqlConnection`, `MsSqlConnection`, `SqliteConnection`, `OracleConnection`, `CockroachConnection`. Prefer creating them via `SessionFactory` rather than by hand.

```python
from sb_db_common import SessionFactory

conn = SessionFactory.get_connection("sqlite://test.db")
conn.start()
# ... conn.execute(), conn.fetch(), etc. ...
conn.commit()
conn.close()
```

### Session

**`Session`** — Context-managed session. Starts a transaction on enter; commits and closes on exit.

```python
with SessionFactory.connect("sqlite://test.db") as session:
    session.execute("INSERT INTO test(name) VALUES (:name)", {"name": "alice"})
    id = session.execute_lastrowid("INSERT INTO test(name) VALUES (:name)", {"name": "bob"})
    row = session.fetch_one("SELECT * FROM test WHERE id = :id", {"id": id})
    val = session.fetch_scalar("SELECT COUNT(*) FROM test")
```

Methods: `execute`, `execute_lastrowid`, `fetch_one`, `fetch_scalar`, `fetch`, `commit`, `rollback`, `start`, `close`.

Named parameters use **`:name`** in application SQL. Providers that need another style rewrite them in `normalize_query` (for example to `%(name)s`). `Session.fetch_one` / `fetch` / `execute` all go through that path.

**`PersistentSession`** — Reuses a single global connection (used when the connection string contains `"memory"`, e.g. `sqlite://:memory:`). Does not close the underlying connection on exit.

**`SessionFactory`** — Builds sessions from connection strings. Providers self-register on import via `SessionFactory.register()`.

```python
SessionFactory.register()  # also runs at import
with SessionFactory.connect("pgsql://user:pass@localhost/mydb") as session:
    session.execute("SELECT 1")
```

### ManagedCursor

Wrapper around a DB-API cursor. Returned by `Session.fetch()` / `Connection.fetch()`.

- `description` — list of column names (from DB-API `cursor.description`)
- `fetchone`, `fetchall`, iteration
- `rowcount`
- closes on context exit when used as `with session.fetch(...) as cursor:`

Column names are available for SQLite, MySQL, PostgreSQL, SQL Server, and Oracle. Oracle typically returns unquoted identifiers in **uppercase**.

### Exceptions

- **`DataException`** — data-layer errors (e.g. invalid connection string)
- **`DatatypeException`** — type/conversion errors

## Connection strings

Format:

```text
<provider>://<username>:<password>@<host>[:port]/<database>[?options]
```

Providers: `sqlite`, `mysql`, `mssql`, `pgsql`, `oracle`, `cockroach`

Examples:

```text
sqlite://:memory:
sqlite://test.db
mysql://user:pass@localhost/mydb
mysql://user:pass@localhost:3307/mydb
pgsql://user:pass@localhost/mydb
pgsql://user:pass@localhost:5433/mydb
mssql://sa:pass@localhost/mydb
mssql://sa:pass@localhost:1433/mydb
mssql://user:pass@host/mydb?trusted_connection=yes
oracle://user:pass@localhost/FREEPDB1
cockroach://user:pass@localhost/mydb
```

### SQL Server integrated security

Opt in with `trusted_connection=yes` or `trusted_connection=true`. Default is SQL authentication. Username/password are ignored when trusted connection is enabled. This requires a Windows/AD-backed SQL Server; Linux Docker SQL Server images generally cannot use Windows auth against a host local account.

## Usage notes

```python
with SessionFactory.connect("sqlite://test.db") as session:
    id = session.execute_lastrowid(
        "insert into test(name) values (:name);", {"name": "bob"}
    )
    session.execute(
        "update test set name = :name where id = :id",
        {"id": id, "name": "bob1"},
    )
```

The session commits and closes when the `with` block ends. Call `commit` / `rollback` yourself for finer control (a new transaction is started after each).

SQL dialect still differs by provider (types, identity, etc.). Application parameter style is consistently `:name`.

For PostgreSQL / Cockroach / Oracle identity inserts, include `RETURNING id` (Oracle is rewritten to `RETURNING id INTO :out_id` internally). For SQL Server, use `OUTPUT inserted.id`.

### Provider DDL / insert differences

#### sqlite

```sql
CREATE TABLE test(
    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
    name TEXT
);
INSERT INTO test(name) VALUES (:name);
```

#### mysql

```sql
CREATE TABLE test(
    id INT NOT NULL PRIMARY KEY AUTO_INCREMENT,
    name VARCHAR(50) NULL
);
INSERT INTO test(name) VALUES (:name);
```

#### pgsql / cockroach

```sql
CREATE TABLE test(
    id INT NOT NULL PRIMARY KEY GENERATED ALWAYS AS IDENTITY,
    name VARCHAR(50) NULL
);
INSERT INTO test(name) VALUES (:name) RETURNING id;
```

#### oracle

```sql
CREATE TABLE test(
    id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(50) NULL
);
INSERT INTO test(name) VALUES (:name) RETURNING id;
```

Oracle Free Docker images typically expose services `FREE` / `FREEPDB1` (not `ORCL`).

#### mssql

```sql
CREATE TABLE test(
    id INT IDENTITY(1,1) NOT NULL PRIMARY KEY,
    name VARCHAR(50) NULL
);
INSERT INTO test(name) OUTPUT inserted.id VALUES (:name);
```

## Tests

```bash
python -m unittest tests.connection_tests tests.db_tests -v
```

- `tests/connection_tests.py` — unit tests (parsing, `normalize_query`, registration, etc.; drivers mocked where needed)
- `tests/db_tests.py` — integration CRUD against live databases

Optional integration flags on `DbTests`:

- `ENABLE_MSSQL_INTEGRATED` — Windows/AD SQL Server test (default `False`)
- `ENABLE_COCKROACH` — CockroachDB CRUD (default `False`)

Edit the class connection-string constants in `db_tests.py` to match your local containers/servers.

## Building

```bash
python -m build
```

## Deploying

```bash
python -m twine upload --repository pypi dist/*
```
