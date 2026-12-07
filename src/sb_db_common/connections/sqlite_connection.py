import datetime
import re
import sqlite3
from typing import Any

from sb_db_common.utils import get_fullname, get_filename
from .connection_base import ConnectionBase

class SqliteConnection(ConnectionBase):
    _sqlite_datetime_handlers_registered = False

    def __init__(self, connection_string: str = ""):
        if connection_string == "":
            self.provider_name = "sqlite"
            return

        super().__init__(connection_string)
        self.provider_name = "sqlite"
        self._register_datetime_handlers()
        connection_string = self.connection_string.replace("sqlite://", "")
        connection_string = get_fullname(connection_string)
        self.connection = sqlite3.connect(connection_string, check_same_thread=False,
                                          detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES)
        self.connection.isolation_level = None
        self.database = get_filename(connection_string)
        self.cursor = self.connection.cursor()
        self.cursor.execute("PRAGMA journal_mode=WAL;")

    @classmethod
    def _register_datetime_handlers(cls):
        if cls._sqlite_datetime_handlers_registered:
            return
        sqlite3.register_adapter(datetime.datetime, cls._adapt_datetime)
        sqlite3.register_converter("TIMESTAMP", cls._convert_timestamp)
        cls._sqlite_datetime_handlers_registered = True

    @staticmethod
    def _adapt_datetime(value: datetime.datetime) -> str:
        return value.isoformat(sep=" ")

    @staticmethod
    def _convert_timestamp(value: bytes) -> datetime.datetime:
        value_str = value.decode()
        if value_str.endswith("Z"):
            value_str = f"{value_str[:-1]}+00:00"
        try:
            return datetime.datetime.fromisoformat(value_str)
        except ValueError:
            try:
                return datetime.datetime.strptime(value_str, "%Y-%m-%d %H:%M:%S.%f")
            except ValueError:
                return datetime.datetime.strptime(value_str, "%Y-%m-%d %H:%M:%S")

    def escape_name(self, name: str) -> str:
        return f"\"{name}\""

    def normalize_query(self, query: str) -> str:
        # "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='table_name';"
        new_query = re.sub(r"select exists\((\w+)\);",
                           "SELECT count(*) FROM sqlite_master WHERE type='table' AND name='\\1';", query,
                           flags=re.IGNORECASE)
        return new_query

    def _execute_lastrowid(self, query: str, params: dict) -> Any:
        if params is None:
            params = {}
        self.cursor.execute(query, params)
        return self.cursor.lastrowid

    def close(self):
        self.connection.close()
