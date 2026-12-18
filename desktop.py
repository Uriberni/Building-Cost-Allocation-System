"""Run with python desktop.py after installing the desktop requirements."""

import csv
from dataclasses import astuple
from datetime import datetime
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QUrl, QLocale
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout,
    QHeaderView, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from allocation import STRATEGIES, Meter, allocate
from demo import euros, load
from history import History
from reports import bundle

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "examples" / "readings.csv"
STYLE = """
QWidget {background:#f2f5f7;color:#16344a;font:14px "Segoe UI"}
QLabel#title {font:bold 28px "Segoe UI"}
QLabel#tag {color:#087568;font:bold 12px "Segoe UI";letter-spacing:2px}
QLabel#metric {background:#12384b;color:white;padding:17px;border-radius:8px;font:18px "Segoe UI"}
QPushButton,QComboBox,QDoubleSpinBox {background:white;border:1px solid #c5d3db;
border-radius:6px;padding:8px 13px}
QPushButton:hover {background:#e2f4f0}
QPushButton#primary {background:#087568;color:white;font-weight:bold}
QPushButton:disabled {color:#95a2aa}
QTableWidget {background:white;alternate-background-color:#f7fafb;border:1px solid #dde7eb;
selection-background-color:#ccece6;selection-color:#153b48}
QHeaderView::section {background:#dfebef;border:0;padding:10px;font-weight:bold}
"""


class Window(QWidget):
    def __init__(self, output):
        super().__init__()
        self.output = output
        output.mkdir(exist_ok=True, parents=True)
        self.history = History(output / "history.sqlite")
        self.setWindowTitle("Building costs")
        self.resize(1050, 620)
        self.setStyleSheet(STYLE)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(30, 25, 30, 24)
        layout.setSpacing(15)

        def line():
            row = QHBoxLayout()
            layout.addLayout(row)
            return row

        def label(row, text, name=""):
            widget = QLabel(text)
            widget.setObjectName(name)
            row.addWidget(widget)
            return widget

        def button(row, text, action, name=""):
            widget = QPushButton(text)
            widget.setObjectName(name)
            widget.clicked.connect(action)
            row.addWidget(widget)
            return widget

        def charge(row, name):
            label(row, name)
            box = QDoubleSpinBox()
            box.setLocale(QLocale.c())
            box.setRange(0, 99999999)
            box.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
            box.setPrefix("€ ")
            box.setMinimumWidth(140)
            box.setKeyboardTracking(False)
            row.addWidget(box)
            return box

        label(layout, "ENERGY    /    DEMO WORKSPACE", "tag")
        top = line()
        label(top, "Building cost allocation", "title")
        top.addStretch()
        button(top, "Load example", self.example)
        button(top, "Import CSV / XML", self.import_readings)
        inputs = line()
        self.fixed = charge(inputs, "Fixed charge")
        self.variable = charge(inputs, "Usage charge")
        label(inputs, "Split fixed charge by")
        self.strategy = QComboBox()
        for key, name in STRATEGIES.items():
            self.strategy.addItem(name, key)
        inputs.addWidget(self.strategy)
        inputs.addStretch()
        actions = line()
        label(actions, "Edit the first four columns to recalculate each share. Charges are in euros.")
        actions.addStretch()
        button(actions, "Add unit", self.add)
        button(actions, "Remove selected", self.remove)
        cards = line()
        self.cards = [label(cards, "", "metric") for _ in range(3)]
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(["Unit", "Area (m²)", "Previous", "Current", "kWh", "Fixed", "Usage", "Total"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.setAlternatingRowColors(True)
        self.table.setShowGrid(False)
        layout.addWidget(self.table)
        self.status = label(layout, "")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        bottom = line()
        self.saved = QComboBox()
        bottom.addWidget(self.saved)
        self.restore_button = button(bottom, "Restore", self.restore)
        bottom.addStretch()
        self.save_button = button(bottom, "Save snapshot", self.save)
        self.export_button = button(bottom, "Export reports", self.export_reports, "primary")
        self.strategy.currentIndexChanged.connect(self.refresh)
        self.table.itemChanged.connect(self.refresh)
        for box in (self.fixed, self.variable):
            box.valueChanged.connect(self.refresh)
        self.list_saved()
        self.example()

    def example(self):
        self.populate(load(SAMPLE), 9000, 25000)

    def populate(self, meters, fixed, variable, strategy="area"):
        self.table.blockSignals(True)
        self.table.setRowCount(len(meters))
        for i, meter in enumerate(meters):
            for j, value in enumerate(astuple(meter)):
                self.table.setItem(i, j, QTableWidgetItem(str(value)))
        self.table.blockSignals(False)
        self.strategy.setCurrentIndex(self.strategy.findData(strategy))
        self.fixed.setValue(fixed / 100)
        self.variable.setValue(variable / 100)
        self.refresh()

    def inputs(self):
        meters = []
        for i in range(self.table.rowCount()):
            cells = [self.table.item(i, j) for j in range(4)]
            if not all(cells):
                raise ValueError("Fill all four input columns")
            meters.append(Meter(cells[0].text().strip(), *(int(c.text()) for c in cells[1:])))
        if any(max(m.area, m.previous, m.current) > 10**12 for m in meters):
            raise ValueError("Area or meter reading exceeds the desktop limit")
        return (meters, round(self.fixed.value() * 100), round(self.variable.value() * 100),
                self.strategy.currentData())

    def refresh(self):
        try:
            meters, fixed, variable, strategy = self.inputs()
            rows = allocate(meters, fixed, variable, strategy)
            if sum(r[-1] for r in rows) != fixed + variable:
                raise ValueError("Bill does not reconcile")
            by_id = {r[0]: r for r in rows}
            self.status.setText(f"Balanced   /   {len(rows)} units   /   €0.00 unallocated")
        except ValueError as exc:
            rows, by_id = [], {}
            self.status.setText(str(exc))
        for button in (self.save_button, self.export_button):
            button.setEnabled(bool(rows))
        self.table.blockSignals(True)
        for i in range(self.table.rowCount()):
            values = ["—"] * 4
            if rows:
                row = by_id[self.table.item(i, 0).text().strip()]
                values = [str(row[2]), *map(euros, row[3:])]
            for j, value in enumerate(values, 4):
                item = QTableWidgetItem(value)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(i, j, item)
        self.table.blockSignals(False)
        for card, text in zip(self.cards, [f"Area     {sum(r[1] for r in rows)} m²",
                                          f"Energy     {sum(r[2] for r in rows)} kWh",
                                          f"Allocated     €{euros(sum(r[5] for r in rows))}"]):
            card.setText(text if rows else "Check inputs")

    def add(self):
        self.table.insertRow(self.table.rowCount())
        self.refresh()

    def remove(self):
        for index in sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True):
            self.table.removeRow(index)
        self.refresh()

    def import_readings(self):
        name, _ = QFileDialog.getOpenFileName(self, "Meter readings", str(SAMPLE.parent), "Meter readings (*.csv *.xml)")
        if name:
            try:
                meters = load(Path(name))
                if any(max(m.area, m.previous, m.current) > 10**12 for m in meters):
                    raise ValueError("Area or meter reading exceeds the desktop limit")
                self.populate(meters, round(self.fixed.value() * 100),
                              round(self.variable.value() * 100), self.strategy.currentData())
            except (OSError, ValueError, csv.Error) as exc:
                self.status.setText(f"Import rejected. Existing rows retained. {exc}")

    def list_saved(self):
        self.saved.clear()
        for key, stamp, total in self.history.list_bills():
            self.saved.addItem(f"#{key}   {stamp} UTC   €{euros(total)}", key)
        self.restore_button.setEnabled(bool(self.saved.count()))
        if not self.saved.count():
            self.saved.addItem("No saved snapshots")

    def save(self):
        key = self.history.save(*self.inputs())
        self.list_saved()
        self.status.setText(f"Saved snapshot #{key} on this computer")

    def restore(self):
        self.populate(*self.history.restore(self.saved.currentData()))

    def export_reports(self):
        folder = self.output / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        try:
            bundle(allocate(*self.inputs()), folder, self.strategy.currentData())
            self.status.setText(f"Reports saved in {folder}")
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        except OSError as exc:
            self.status.setText(f"Export incomplete. {exc}")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = Window(ROOT / "output")
    window.show()
    sys.exit(app.exec())
