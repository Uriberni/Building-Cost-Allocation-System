"""Read the same single-period meter schema from CSV or XML."""

import csv
import xml.etree.ElementTree as ET

from allocation import Meter, allocate

FIELDS = ("unit", "area_m2", "previous_kwh", "current_kwh")
MAX_BYTES = 2 * 1024 * 1024


def _meter(values, where):
    if len(values) != len(FIELDS):
        raise ValueError(f"{where}: expected four fields")
    if any(not x.isascii() or not x.isdecimal() or len(x) > 13 for x in values[1:]):
        raise ValueError(f"{where}: expected unsigned integers of up to 13 digits")
    return Meter(values[0], *map(int, values[1:]))


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream, strict=True)
        if tuple(next(rows, [])) != FIELDS:
            raise ValueError("Expected the four columns shown in examples/readings.csv")
        return [_meter(row, f"Line {i}") for i, row in enumerate(rows, 2)]


def _xml(path):
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("XML exceeds 2 MiB")
    text = data.decode("utf-8-sig")
    if "<!DOCTYPE" in text or "\x00" in text:
        raise ValueError("Only UTF-8 XML without document types is supported")
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise ValueError(f"Malformed XML at line {exc.position[0]}") from exc
    if root.tag != "readings" or root.attrib or (root.text or "").strip():
        raise ValueError("Expected a plain <readings> root")
    meters = []
    for i, node in enumerate(root, 1):
        if (node.tag != "meter" or set(node.attrib) != set(FIELDS) or len(node)
                or (node.text or "").strip() or (node.tail or "").strip()):
            raise ValueError(f"Record {i}: expected a meter with exactly four attributes")
        meters.append(_meter([node.attrib[k] for k in FIELDS], f"Meter {i}"))
    return meters


def load(path):
    reader = {".xml": _xml, ".csv": _csv}.get(path.suffix.lower())
    if reader is None:
        raise ValueError("Choose a CSV or XML file")
    meters = reader(path)
    allocate(meters, 0, 0)  # Apply shared unit and meter consistency checks.
    return meters
