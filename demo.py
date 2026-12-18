"""Read synthetic meter data and write a CSV ledger and printable HTML report."""

import argparse
import csv
from pathlib import Path

from allocation import STRATEGIES, allocate
from readings import load


def euros(cents):
    return f"{cents // 100}.{cents % 100:02d}"


def export(rows, folder, strategy="area"):
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / "ledger.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["unit", "area_m2", "kwh", "fixed_cents", "usage_cents", "total_cents", "strategy"])
        writer.writerows((*row, strategy) for row in rows)

    area, kwh, fixed, usage, total = [sum(col) for col in list(zip(*rows))[1:]]
    body = ""
    for unit, size, consumed, base, energy, due in rows:
        width = 100 * due // max(1, total)
        body += f"""<tr><th>{unit}</th><td>{size}</td><td>{consumed}</td>
        <td>{euros(base)}</td><td>{euros(energy)}</td>
        <td><b>{euros(due)}</b><div style="width:{width}%"></div></td></tr>"""
    report = f"""<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Energy statement</title><style>
    body{{font:16px system-ui;color:#183853;background:#f2f6f7;margin:5vw auto;max-width:880px}}
    main{{background:white;padding:4%;overflow:auto;border-top:6px solid #08786d}}
    p{{color:#406072}}strong{{color:#08786d;letter-spacing:2px;font-size:12px}}
    table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
    th,td{{text-align:right;padding:16px 8px;border-bottom:1px solid #dae4e6}}
    th:first-child{{text-align:left}}tfoot{{background:#e2f4ee;font-weight:bold}}
    div{{height:4px;background:#08786d;margin:4px 0 0 auto}}
    </style><main><strong>DEMO &nbsp; / &nbsp; SYNTHETIC READINGS</strong>
    <h1>Building energy statement</h1>
    <p>{len(rows)} units &middot; {kwh} kWh &middot; EUR {euros(total)} allocated</p>
    <table><thead><tr><th>Unit</th><th>m²</th><th>kWh</th><th>Fixed €</th>
    <th>Usage €</th><th>Total €</th></tr></thead><tbody>{body}</tbody>
    <tfoot><tr><th>Building</th><td>{area}</td><td>{kwh}</td><td>{euros(fixed)}</td>
    <td>{euros(usage)}</td><td>{euros(total)}</td></tr></tfoot></table>
    <p>Fixed charge allocation · {STRATEGIES[strategy]}. Meter differences determine the usage share.
    Bars show each unit’s fraction of the full bill.</p></main></html>"""
    (folder / "statement.html").write_text(report, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("examples/readings.csv"))
    parser.add_argument("--fixed", type=int, default=9000, help="fixed charge in cents")
    parser.add_argument("--variable", type=int, default=25000, help="usage charge in cents")
    parser.add_argument("--strategy", choices=STRATEGIES, default="area")
    args = parser.parse_args()
    try:
        ledger = allocate(load(args.input), args.fixed, args.variable, args.strategy)
        export(ledger, Path("output"), args.strategy)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(f"Allocated EUR {euros(args.fixed + args.variable)} across {len(ledger)} units.")
    print("Open output/statement.html or inspect output/ledger.csv")
