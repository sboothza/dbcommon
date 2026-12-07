import unittest

from sb_db_common import SessionFactory
from sb_db_common.exceptions import DataException


class DbTests(unittest.TestCase):
    SQLITE_MEMORY = "sqlite://:memory:"
    SQLITE = "sqlite://test.db"
    MYSQL = "mysql://testuser:test@localhost/test"
    PGSQL = "pgsql://testuser:test@localhost/test"
    MSSQL = "mssql://sa:E15ag0at123@localhost/test"
    MSSQL_INTEGRATED = "mssql://dummyuser:dummypass@TV4-POLSQLAG-01/UNSanctions?trusted_connection=yes"
    ENABLE_MSSQL_INTEGRATED = False
    ORACLE = "oracle://test:test@localhost/FREEPDB1"
    COCKROACH = "cockroach://cuser:cpass@localhost/db1"
    ENABLE_COCKROACH = False

    def setUp(self):
        SessionFactory.register()

    def test_invalid_connection_string(self):
        with self.assertRaises(DataException):
            SessionFactory.connect("not-a-valid-connection")
        with self.assertRaises(DataException):
            SessionFactory.connect("unknown://user:pass@localhost/db")

    def test_crud_sqlite(self):
        with SessionFactory.connect(self.SQLITE_MEMORY) as session:
            session.execute("create table test(id integer not null primary key autoincrement, name text);")
            session.commit()
            # insert and select
            id = session.execute_lastrowid("insert into test(name) values (:name);", {"name": "bob"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")

            # update
            session.execute("update test set name = :name where id = :id", {"id": id, "name": "bob1"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob1")

            # delete
            session.execute("delete from test where id = :id", {"id": id})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertIsNone(row)

    def test_fetch_scalar_sqlite(self):
        with SessionFactory.connect(self.SQLITE) as session:
            try:
                session.execute("drop table test;")
            except:
                session.rollback()
            session.commit()
            session.execute("create table test(id integer not null primary key autoincrement, name text);")
            session.commit()
            row_id = session.execute_lastrowid("insert into test(name) values (:name);", {"name": "bob"})
            session.commit()
            name = session.fetch_scalar("select name from test where id = :id", {"id": row_id})
            self.assertEqual(name, "bob")
            missing = session.fetch_scalar("select name from test where id = :id", {"id": -1})
            self.assertIsNone(missing)

    def test_sqlite_close(self):
        session = SessionFactory.connect(self.SQLITE)
        session.start()
        connection = session.connection.connection
        session.close()
        with self.assertRaises(Exception):
            connection.execute("select 1")

    def test_crud_mysql(self):
        with SessionFactory.connect(self.MYSQL) as session:
            try:
                session.execute("drop table test;")
            except:
                session.rollback()
            session.execute("create table test(id int not null primary key AUTO_INCREMENT, name varchar(50) null);")
            session.commit()
            # insert and select
            id = session.execute_lastrowid("insert into test(name) values (:name);", {"name": "bob"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")

            # update
            session.execute("update test set name = :name where id = :id", {"id": id, "name": "bob1"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob1")

            # delete
            session.execute("delete from test where id = :id", {"id": id})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertIsNone(row)

    def test_crud_pgsql(self):
        with SessionFactory.connect(self.PGSQL) as session:
            try:
                session.execute("drop table test;")
                session.commit()
            except:
                session.rollback()
            session.execute("create table test(id int not null primary key GENERATED ALWAYS AS IDENTITY, name varchar(50) null);")
            session.commit()
            # insert and select
            id = session.execute_lastrowid("insert into test(name) values (:name) returning id;", {"name": "bob"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")

            # update
            session.execute("update test set name = :name where id = :id", {"id": id, "name": "bob1"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob1")

            # delete
            session.execute("delete from test where id = :id", {"id": id})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertIsNone(row)

    def test_mssql_integrated_security(self):
        if not self.ENABLE_MSSQL_INTEGRATED:
            self.skipTest("MSSQL integrated auth test disabled")
        with SessionFactory.connect(self.MSSQL_INTEGRATED) as session:
            rows = session.fetch("select * from [dbo].[questions]")
            for row in rows:
                print(row)
            self.assertTrue(True)


    def test_crud_mssql(self):
        with SessionFactory.connect(self.MSSQL) as session:
            try:
                session.execute("drop table test;")
                session.commit()
            except:
                session.rollback()
            session.execute("create table test(id int identity(1,1) not null primary key, name varchar(50) null);")
            session.commit()
            # insert and select
            id = session.execute_lastrowid("insert into test(name) output inserted.id values (:name);", {"name": "bob"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")

            # update
            session.execute("update test set name = :name where id = :id", {"id": id, "name": "bob1"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob1")

            # delete
            session.execute("delete from test where id = :id", {"id": id})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertIsNone(row)

    def test_crud_oracle(self):
        with SessionFactory.connect(self.ORACLE) as session:
            try:
                session.execute("drop table test;")
                session.commit()
            except:
                session.rollback()
            session.execute("create table test(id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY, name varchar(50) null);")
            session.commit()
            # insert and select
            id = session.execute_lastrowid("insert into test(name) values (:name) returning id;", {"name": "bob"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")

            # update
            session.execute("update test set name = :name where id = :id", {"id": id, "name": "bob1"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob1")

            # delete
            session.execute("delete from test where id = :id", {"id": id})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertIsNone(row)

    def test_crud_cockroach(self):
        if not self.ENABLE_COCKROACH:
            self.skipTest("Cockroach test disabled")
        with SessionFactory.connect(self.COCKROACH) as session:
            try:
                session.execute("drop table test;")
                session.commit()
            except:
                session.rollback()

            session.execute(
                "create table test(id int not null primary key GENERATED ALWAYS AS IDENTITY, name varchar(50) null);")
            session.commit()
            # insert and select
            id = session.execute_lastrowid("insert into test(name) values (:name) returning id;", {"name": "bob"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")

            # update
            session.execute("update test set name = :name where id = :id", {"id": id, "name": "bob1"})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob1")

            # delete
            session.execute("delete from test where id = :id", {"id": id})
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertIsNone(row)

    def test_transactions(self):
        with SessionFactory.connect(self.SQLITE) as session:
            try:
                session.execute("drop table test;")
            except:
                session.rollback()

            session.commit()
            session.execute("create table test(id integer not null primary key autoincrement, name text);")
            session.commit()

            id = session.execute_lastrowid("insert into test(name) values (:name);", {"name": "bob"})
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")

            session.rollback()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertIsNone(row)

            id = session.execute_lastrowid("insert into test(name) values (:name);", {"name": "bob"})
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            session.execute("update test set name = :name where id = :id", {"name": "Bill", "id": id})
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "Bill")
            session.commit()
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "Bill")

            session.execute("update test set name = :name where id = :id", {"name": "bob", "id": id})
            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "bob")
            session.rollback()

            row = session.fetch_one("select * from test where id = :id", {"id": id})
            self.assertEqual(row[1], "Bill")

    # def test_crud_queued(self):
    #     with QueuedSession(SessionFactory.connect("sqlite://:memory:")) as session:
    #         sleep(2)
    #         session.execute("create table test(id integer not null primary key autoincrement, name text);")
    #         session.commit()
    #
    #         # insert and select
    #         id = session.execute_lastrowid("insert into test(name) values (:name);", {"name": "bob"})
    #         session.commit()
    #
    #         row = session.fetch_one("select * from test where id = :id", {"id": id})
    #         self.assertEqual(row[1], "bob")
    #
    #         # update
    #         session.execute("update test set name = :name where id = :id", {"id": id, "name": "bob1"})
    #         session.commit()
    #
    #         row = session.fetch_one("select * from test where id = :id", {"id": id})
    #         self.assertEqual(row[1], "bob1")
    #
    #         # delete
    #         session.execute("delete from test where id = :id", {"id": id})
    #         session.commit()
    #
    #         row = session.fetch_one("select * from test where id = :id", {"id": id})
    #         self.assertIsNone(row)

    def test_columns(self):
        with SessionFactory.connect(self.SQLITE) as session:
            try:
                session.execute("drop table test;")
            except:
                session.rollback()

            session.commit()
            session.execute("create table test(id integer not null primary key autoincrement, name text);")
            session.commit()

            cursor = session.fetch("select * from test")
            self.assertEqual(cursor.description, ["id", "name"])