import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from allocation import STRATEGIES, allocate
from history import History
from readings import MAX_BYTES, load


class ReadingTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.meters = load(Path("examples/readings.xml"))

    def test_equivalent_formats(self):
        self.assertEqual(self.meters, load(Path("examples/readings.csv")))

    def test_invalid_xml(self):
        path = self.root / "bad.xml"
        good = Path("examples/readings.xml").read_text()
        for case in ("<readings>", "<readings/>", "<wrong/>",
                     "<!DOCTYPE readings><readings/>", " " * (MAX_BYTES + 1),
                     good.replace("A2", "A1"), good.replace("1620", "1200"),
                     good.replace("60\"", "6.5\""), good.replace("area_m2", "area"),
                     good.replace("<meter", "<meter extra='0'")):
            path.write_text(case, encoding="utf-8")
            with self.assertRaises(ValueError):
                load(path)

    def test_three_fixed_charge_rules(self):
        expected = {"area": [1800, 2400, 2100, 2700],
                    "equal": [2250] * 4, "mixed": [2025, 2325, 2175, 2475]}
        for key in STRATEGIES:
            rows = allocate(self.meters, 9000, 25000, key)
            self.assertEqual([r[3] for r in rows], expected[key])
            self.assertEqual([r[4] for r in rows], [6000, 9000, 0, 10000])
            for cents in range(101):
                result = allocate(self.meters, cents, 101 - cents, key)
                self.assertEqual(sum(r[3] for r in result), cents)
                self.assertEqual(sum(r[5] for r in result), 101)

    def test_unknown_strategy(self):
        with self.assertRaises(ValueError):
            allocate(self.meters, 1, 1, "other")

    def test_database_upgrade(self):
        path = self.root / "old.sqlite"
        db = sqlite3.connect(path)
        db.executescript("""
            CREATE TABLE bills (id INTEGER PRIMARY KEY, created TEXT, fixed INTEGER, variable INTEGER);
            INSERT INTO bills VALUES (1, '2026-01-01', 9000, 25000);
            CREATE TABLE readings (bill INTEGER, unit TEXT, area INTEGER, previous INTEGER, current INTEGER);
            INSERT INTO readings VALUES (1, 'A1', 60, 1500, 1620);
        """)
        db.close()
        history = History(path)
        self.assertEqual(history.restore(1), (self.meters[:1], 9000, 25000, "area"))
        key = history.save(self.meters, 5, 8, "mixed")
        self.assertEqual(History(path).restore(key)[-1], "mixed")
