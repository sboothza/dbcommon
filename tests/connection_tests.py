import unittest
from unittest.mock import MagicMock, patch

from sb_db_common import (
    CockroachConnection,
    ConnectionBase,
    MsSqlConnection,
    MySqlConnection,
    OracleConnection,
    PgSqlConnection,
    SessionFactory,
    SqliteConnection,
)
from sb_db_common.connections.oracle_connection import _rewrite_returning_for_oracle
from sb_db_common.exceptions import DataException
from sb_db_common.session import Session


class ProviderRegistrationTests(unittest.TestCase):
    def test_empty_ctors_expose_provider_names(self):
        self.assertEqual(SqliteConnection().db_type(), "sqlite")
        self.assertEqual(MySqlConnection().db_type(), "mysql")
        self.assertEqual(PgSqlConnection().db_type(), "pgsql")
        self.assertEqual(MsSqlConnection().db_type(), "mssql")
        self.assertEqual(OracleConnection().db_type(), "oracle")
        self.assertEqual(CockroachConnection().db_type(), "cockroach")

    def test_session_factory_registers_providers(self):
        SessionFactory.register()
        for name in ("sqlite", "mysql", "pgsql", "mssql", "oracle", "cockroach"):
            self.assertIn(name, SessionFactory.connections)

    def test_invalid_connection_string_raises(self):
        with self.assertRaises(DataException):
            SessionFactory.connect("not-a-connection-string")
        with self.assertRaises(DataException):
            SessionFactory.connect("unknown://user:pass@localhost/db")


class EscapeNameTests(unittest.TestCase):
    def test_escape_name_per_provider(self):
        self.assertEqual(SqliteConnection().escape_name("t"), '"t"')
        self.assertEqual(MySqlConnection().escape_name("t"), "`t`")
        self.assertEqual(PgSqlConnection().escape_name("t"), '"t"')
        self.assertEqual(MsSqlConnection().escape_name("t"), "[t]")
        self.assertEqual(OracleConnection().escape_name("t"), '"t"')
        self.assertEqual(CockroachConnection().escape_name("t"), '"t"')
        self.assertEqual(ConnectionBase().escape_name("t"), "t")


class NormalizeQueryTests(unittest.TestCase):
    def test_mysql_named_params_and_exists(self):
        conn = MySqlConnection()
        q = conn.normalize_query("select * from t where id=:id and name=:name")
        self.assertIn("%(id)s", q)
        self.assertIn("%(name)s", q)
        exists = conn.normalize_query("SELECT exists(Foo);")
        self.assertIn("DATABASE()", exists)
        self.assertIn("'Foo'", exists)
        self.assertIn("INFORMATION_SCHEMA.TABLES", exists)
        self.assertNotIn("exists(Foo)", exists.lower())

    def test_pgsql_named_params_and_exists(self):
        conn = PgSqlConnection()
        q = conn.normalize_query("select * from t where id=:id")
        self.assertEqual(q, "select * from t where id=%(id)s")
        exists = conn.normalize_query("SELECT exists(Foo);")
        self.assertIn("current_schema()", exists)
        self.assertIn("'Foo'", exists)
        auto = conn.normalize_query("id INTEGER AUTOINCREMENT")
        self.assertIn("GENERATED ALWAYS AS IDENTITY", auto)

    def test_mssql_named_params_and_exists(self):
        conn = MsSqlConnection()
        q = conn.normalize_query("select * from t where id=:id")
        self.assertEqual(q, "select * from t where id=%(id)s")
        exists = conn.normalize_query("SELECT exists(Foo);")
        self.assertIn("sys.tables", exists)
        self.assertIn("'Foo'", exists)

    def test_sqlite_exists_case_insensitive(self):
        conn = SqliteConnection()
        exists = conn.normalize_query("SELECT exists(Foo);")
        self.assertIn("sqlite_master", exists)
        self.assertIn("'Foo'", exists)

    def test_oracle_exists_uppercases_name(self):
        conn = OracleConnection()
        exists = conn.normalize_query("SELECT exists(Foo);")
        self.assertIn("UPPER('Foo')", exists)
        self.assertIn("user_tables", exists)

    def test_oracle_returning_rewrite(self):
        rewritten = _rewrite_returning_for_oracle(
            "insert into test(name) values (:name) returning id;"
        )
        self.assertIn("INTO :out_id", rewritten)
        self.assertRegex(rewritten, r"(?i)returning\s+id\s+into\s+:out_id")


class ConnectionStringParseTests(unittest.TestCase):
    @patch("sb_db_common.connections.mysql_connection.mysql.connector.connect")
    def test_mysql_parse_default_and_custom_port(self, mock_connect):
        mock_connect.return_value = MagicMock()
        conn = MySqlConnection("mysql://u:p@localhost/db")
        self.assertEqual(conn.provider_name, "mysql")
        self.assertEqual(conn.user, "u")
        self.assertEqual(conn.password, "p")
        self.assertEqual(conn.hostname, "localhost")
        self.assertEqual(conn.port, 3306)
        self.assertEqual(conn.database, "db")
        mock_connect.assert_called_once()

        mock_connect.reset_mock()
        conn = MySqlConnection("mysql://u:p@localhost:3307/db")
        self.assertEqual(conn.port, 3307)

    @patch("sb_db_common.connections.mysql_connection.mysql.connector.connect")
    def test_mysql_invalid_connection_string(self, mock_connect):
        with self.assertRaises(Exception):
            MySqlConnection("mysql://bad")
        mock_connect.assert_not_called()

    @patch("sb_db_common.connections.pgsql_connection.psycopg2.connect")
    def test_pgsql_parse(self, mock_connect):
        mock_connect.return_value = MagicMock()
        conn = PgSqlConnection("pgsql://u:p@localhost/db")
        self.assertEqual(conn.provider_name, "pgsql")
        self.assertEqual(conn.port, 5432)
        self.assertEqual(conn.database, "db")
        conn = PgSqlConnection("pgsql://u:p@localhost:5433/db")
        self.assertEqual(conn.port, 5433)

    @patch("sb_db_common.connections.cockroach_connection.psycopg2.connect")
    def test_cockroach_parse_default_port(self, mock_connect):
        mock_connect.return_value = MagicMock()
        conn = CockroachConnection("cockroach://u:p@localhost/db1")
        self.assertEqual(conn.provider_name, "cockroach")
        self.assertEqual(conn.port, 26257)
        self.assertEqual(conn.database, "db1")

    @patch("sb_db_common.connections.oracle_connection.oracledb.connect")
    def test_oracle_parse(self, mock_connect):
        mock_connect.return_value = MagicMock()
        conn = OracleConnection("oracle://test:test@localhost/FREEPDB1")
        self.assertEqual(conn.provider_name, "oracle")
        self.assertEqual(conn.port, 1521)
        self.assertEqual(conn.database, "FREEPDB1")
        mock_connect.assert_called_once_with(
            user="test",
            password="test",
            host="localhost",
            service_name="FREEPDB1",
            port=1521,
        )

    @patch("sb_db_common.connections.mssql_connection.pymssql.connect")
    def test_mssql_parse_database_and_port(self, mock_connect):
        mock_connect.return_value = MagicMock()
        conn = MsSqlConnection("mssql://sa:secret@localhost/testdb")
        self.assertEqual(conn.database, "testdb")
        self.assertEqual(conn.port, 1433)
        self.assertEqual(conn.provider_name, "mssql")
        mock_connect.assert_called_once_with(
            user="sa",
            password="secret",
            server="localhost",
            database="testdb",
            port=1433,
        )

        mock_connect.reset_mock()
        conn = MsSqlConnection("mssql://sa:secret@localhost:1444/testdb")
        self.assertEqual(conn.database, "testdb")
        self.assertEqual(conn.port, 1444)

    @patch("sb_db_common.connections.mssql_connection.pymssql.connect")
    def test_mssql_trusted_connection_defaults_off(self, mock_connect):
        mock_connect.return_value = MagicMock()
        MsSqlConnection("mssql://sa:secret@localhost/testdb")
        kwargs = mock_connect.call_args.kwargs
        self.assertIn("user", kwargs)
        self.assertNotEqual(kwargs.get("user"), None)

        mock_connect.reset_mock()
        MsSqlConnection("mssql://sa:secret@localhost/testdb?trusted_connection=yes")
        kwargs = mock_connect.call_args.kwargs
        self.assertNotIn("user", kwargs)
        self.assertEqual(kwargs["database"], "testdb")

        mock_connect.reset_mock()
        MsSqlConnection("mssql://sa:secret@localhost/testdb?trusted_connection=true")
        kwargs = mock_connect.call_args.kwargs
        self.assertNotIn("user", kwargs)


class SessionNormalizeTests(unittest.TestCase):
    def test_fetch_one_uses_normalize_query(self):
        connection = MagicMock()
        connection.normalize_query.side_effect = lambda q: q.replace(":id", "%(id)s")
        cursor = MagicMock()
        cursor.fetchone.return_value = (1, "bob")
        connection.new_cursor.return_value = cursor

        session = Session(connection)
        row = session.fetch_one("select * from test where id = :id", {"id": 1})

        connection.normalize_query.assert_called_once_with("select * from test where id = :id")
        cursor.execute.assert_called_once_with("select * from test where id = %(id)s", {"id": 1})
        self.assertEqual(row, (1, "bob"))


if __name__ == "__main__":
    unittest.main()
