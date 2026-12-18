from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from demo import load
from history import History


class HistoryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "bills.sqlite"
        self.history = History(self.path)
        self.meters = load(Path("examples/readings.csv"))

    def test_persistence(self):
        first = self.history.save(self.meters, 23, 55)
        second = self.history.save(self.meters, 45, 98)
        reopened = History(self.path)
        self.assertEqual(reopened.restore(first), (self.meters, 23, 55, "area"))
        self.assertEqual([r[0] for r in reopened.list_bills()], [second, first])

    def test_duplicate_unit_rejected(self):
        with self.assertRaises(ValueError):
            self.history.save(self.meters * 2, 1, 5)
        self.assertFalse(self.history.list_bills())

    def test_missing_bill(self):
        with self.assertRaises(KeyError):
            self.history.restore(99)
