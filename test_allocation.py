import csv
from pathlib import Path
import tempfile
import unittest

from allocation import Meter, allocate, split
from demo import export, load


class AllocationTests(unittest.TestCase):
    def setUp(self):
        self.meters = load(Path("examples/readings.csv"))

    def test_example(self):
        rows = allocate(self.meters, 9000, 25000)
        self.assertEqual([r[-1] for r in rows], [7800, 11400, 2100, 12700])

    def test_reconciles_every_cent(self):
        for cents in range(1001):
            shares = split(cents, {"A": 17, "B": 29, "C": 73})
            self.assertEqual(sum(shares.values()), cents)
            for unit, weight in zip("ABC", [17, 29, 73]):
                self.assertLess(abs(shares[unit] * 119 - cents * weight), 119)

    def test_ties_ignore_input_order(self):
        self.assertEqual(split(1, {"B": 1, "A": 1}), {"A": 1, "B": 0})

    def test_no_usage(self):
        self.assertEqual(split(0, {"A": 0}), {"A": 0})
        with self.assertRaises(ValueError):
            split(1, {"A": 0})

    def test_invalid_inputs(self):
        for meters in ([], self.meters * 2, [Meter("A", 10, 4, 3)],
                       [Meter("A", 0, 1, 2)], [Meter("=X", 2, 1, 2)]):
            with self.subTest(meters=meters), self.assertRaises(ValueError):
                allocate(meters, 1, 1)
        with self.assertRaises(ValueError):
            allocate(self.meters, -1, 1)

    def test_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            export(allocate(self.meters, 9000, 25000), out)
            with (out / "ledger.csv").open() as stream:
                self.assertEqual(sum(int(r["total_cents"]) for r in csv.DictReader(stream)), 34000)
            self.assertIn("EUR 340.00", (out / "statement.html").read_text(encoding="utf-8"))
