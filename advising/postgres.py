"""Small DB-API bridge for the same parameterized queries used by SQLite.

Imported only when DATABASE_URL is configured. No credentials are logged.
"""
import re
import sqlite3


class Record(dict):
    def __getitem__(self, key):
        return list(self.values())[key] if isinstance(key, int) else super().__getitem__(key)


class Cursor:
    def __init__(self, cursor, lastrowid=None):
        self.cursor, self.lastrowid = cursor, lastrowid

    @property
    def rowcount(self):
        return self.cursor.rowcount

    def fetchone(self):
        row = self.cursor.fetchone()
        return Record(row) if row is not None else None

    def fetchall(self):
        return [Record(row) for row in self.cursor.fetchall()]


class Connection:
    def __init__(self, url):
        import psycopg
        from psycopg.rows import dict_row
        self.db = psycopg.connect(url, row_factory=dict_row, connect_timeout=15)

    def execute(self, query, params=()):
        import psycopg
        insert_id = bool(re.match(r'INSERT INTO (users|plans)\(', query))
        query = query.replace('?', '%s')
        if insert_id:
            query += ' RETURNING id'
        try:
            cursor = self.db.execute(query, params)
        except psycopg.errors.UniqueViolation:
            raise sqlite3.IntegrityError('Duplicate record') from None
        lastrowid = cursor.fetchone()['id'] if insert_id else None
        return Cursor(cursor, lastrowid)

    def executescript(self, script):
        script = script.replace('id INTEGER PRIMARY KEY,', 'id BIGSERIAL PRIMARY KEY,')
        script = script.replace(' REAL ', ' DOUBLE PRECISION ')
        for statement in script.split(';'):
            if statement.strip():
                self.db.execute(statement)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type:
            self.db.rollback()
        else:
            self.db.commit()

    def close(self):
        self.db.close()
