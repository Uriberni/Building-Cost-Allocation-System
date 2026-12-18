import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", str(Path(os.environ["WINDIR"]) / "Fonts"))

try:
    import PySide6
    import openpyxl
except ImportError:
    raise unittest.SkipTest("Install requirements.txt to run desktop tests")

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtPdf import QPdfDocument
from desktop import Window, QApplication
from allocation import allocate
from reports import bundle


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.window = Window(self.root)
        self.addCleanup(self.window.close)

    def test_edit_restore(self):
        w = self.window
        w.save()
        w.table.item(0, 3).setText("1")
        self.assertFalse(w.export_button.isEnabled())
        self.assertFalse(w.save_button.isEnabled())
        w.restore()
        self.assertTrue(w.export_button.isEnabled())
        self.assertEqual(w.table.item(0, 7).text(), "78.00")

    def test_add_and_remove(self):
        w = self.window
        w.add()
        self.assertFalse(w.save_button.isEnabled())
        w.table.selectRow(4)
        w.remove()
        self.assertTrue(w.save_button.isEnabled())

    def test_export_matches_ledger(self):
        rows = allocate(*self.window.inputs())
        bundle(rows, self.root)
        book = openpyxl.load_workbook(self.root / "allocation.xlsx")
        self.addCleanup(book.close)
        self.assertEqual(book.active["F6"].value, 340)
        pdf = QPdfDocument()
        buffer = QBuffer(pdf)
        buffer.setData((self.root / "statement.pdf").read_bytes())
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        pdf.load(buffer)
        self.addCleanup(pdf.close)
        self.assertEqual(pdf.pageCount(), 1)
        text = pdf.getAllText(0).text()
        for amount in ("78.00", "114.00", "21.00", "127.00", "340.00"):
            self.assertIn(amount, text)

    def test_strategy_and_xml_import(self):
        w = self.window
        w.strategy.setCurrentIndex(w.strategy.findData("mixed"))
        with patch("desktop.QFileDialog.getOpenFileName", return_value=("examples/readings.xml", "")):
            w.import_readings()
        self.assertEqual(w.table.item(2, 7).text(), "21.75")
        w.save()
        w.example()
        w.restore()
        self.assertEqual(w.strategy.currentData(), "mixed")
        invalid = self.root / "bad.xml"
        invalid.write_text("<readings/>")
        original = w.inputs()
        with patch("desktop.QFileDialog.getOpenFileName", return_value=(str(invalid), "")):
            w.import_readings()
        self.assertEqual(w.inputs(), original)
        self.assertIn("rejected", w.status.text())

    def test_equal_split_reports(self):
        w = self.window
        w.strategy.setCurrentIndex(w.strategy.findData("equal"))
        bundle(allocate(*w.inputs()), self.root, "equal")
        book = openpyxl.load_workbook(self.root / "allocation.xlsx")
        self.addCleanup(book.close)
        self.assertEqual(book.active["B7"].value, "Equal per unit")
        self.assertEqual(book.active["F4"].value, 22.50)
        self.assertIn("Equal per unit", (self.root / "statement.html").read_text(encoding="utf-8"))
        self.assertIn("B1,70,0,2250,0,2250,equal", (self.root / "ledger.csv").read_text())
