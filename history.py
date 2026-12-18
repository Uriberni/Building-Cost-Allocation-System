"""Local, append-only snapshots of validated billing inputs."""

from contextlib import closing
from dataclasses import astuple
import sqlite3

from allocation import Meter, allocate


class History:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS bills (
                    id INTEGER PRIMARY KEY, created TEXT DEFAULT CURRENT_TIMESTAMP,
                    fixed INTEGER NOT NULL, variable INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS readings (
                    bill INTEGER REFERENCES bills(id), unit TEXT, area INTEGER,
                    previous INTEGER, current INTEGER, PRIMARY KEY (bill, unit)
                );
            """)
            columns = {row[1] for row in db.execute("PRAGMA table_info(bills)")}
            if "strategy" not in columns:
                db.execute("ALTER TABLE bills ADD COLUMN strategy TEXT NOT NULL DEFAULT 'area'")

    def connect(self):
        db = sqlite3.connect(self.path)
        db.execute("PRAGMA foreign_keys = ON")
        return db

    def save(self, meters, fixed, variable, strategy="area"):
        allocate(meters, fixed, variable, strategy)
        with closing(self.connect()) as db, db:
            key = db.execute("INSERT INTO bills(fixed, variable, strategy) VALUES (?, ?, ?)",
                             (fixed, variable, strategy)).lastrowid
            db.executemany("INSERT INTO readings VALUES (?, ?, ?, ?, ?)",
                           [(key, *astuple(m)) for m in meters])
            return key

    def list_bills(self):
        with closing(self.connect()) as db:
            return db.execute("SELECT id, created, fixed + variable FROM bills ORDER BY id DESC").fetchall()

    def restore(self, key):
        with closing(self.connect()) as db:
            charges = db.execute("SELECT fixed, variable, strategy FROM bills WHERE id=?", (key,)).fetchone()
            if charges is None:
                raise KeyError(key)
            rows = db.execute("SELECT unit, area, previous, current FROM readings WHERE bill=? ORDER BY unit",
                              (key,)).fetchall()
            return [Meter(*row) for row in rows], *charges
