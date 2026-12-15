import sqlite3
import time
from contextlib import closing
from data.database import Database

class TableRepository:
    # Названия таблиц, полей и ключей задаются в коде приложения, не пользователем.
    def __init__(self, table, keys=("id",), createTime=(), updateTime=()):
        self.table = table
        self.keys = keys
        self.createTime = createTime
        self.updateTime = updateTime

    def getAll(self) -> list[sqlite3.Row]:
        with closing(Database.connect()) as connection:
            order = ", ".join(self.keys)
            return connection.execute(f"SELECT * FROM {self.table} ORDER BY {order}").fetchall()

    def create(self, values):
        values = dict(values)
        now = int(time.time())

        for field in self.createTime:
            values[field] = now

        columns = ", ".join(values)
        placeholders = ", ".join("?" for _ in values)

        with closing(Database.connect()) as connection, connection:
            cursor = connection.execute(
                f"INSERT INTO {self.table} ({columns}) VALUES ({placeholders})",
                tuple(values.values())
            )
            return cursor.lastrowid

    def update(self, record, values):
        values = dict(values)

        for field in self.updateTime:
            values[field] = int(time.time())

        columns = ", ".join(f"{field} = ?" for field in values)
        condition = " AND ".join(f"{key} = ?" for key in self.keys)

        with closing(Database.connect()) as connection, connection:
            connection.execute(
                f"UPDATE {self.table} SET {columns} WHERE {condition}",
                tuple(values.values()) + tuple(record[key] for key in self.keys)
            )

    def delete(self, record):
        condition = " AND ".join(f"{key} = ?" for key in self.keys)

        with closing(Database.connect()) as connection, connection:
            connection.execute(
                f"DELETE FROM {self.table} WHERE {condition}",
                tuple(record[key] for key in self.keys)
            )
