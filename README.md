# Building Cost Allocation System

A building receives one energy bill for **€340**. Four apartments share the cost, but one meter shows no consumption. How much does that apartment owe?

With the default floor-area rule, that apartment pays **€21**. Switching to an equal split raises its share to **€22.50**. In both cases the four bills add up to exactly €340.

## Project background

I developed a desktop application to help property managers allocate shared utility costs. The production system handled several utilities, imported XML and Excel readings, validated consumption and generated individual reports. My work also included migrating the data from MySQL to Microsoft SQL Server.

This repository contains a smaller, independently implemented example of that workflow. It uses synthetic readings, one energy meter per apartment and local SQLite storage. It runs offline and includes no production code, credentials or customer records. The three policies below illustrate how the choice of allocation rule affects the same bill.

![Desktop showing four synthetic apartments, 500 kWh and €340 allocated](docs/desktop.png)

## Compare fixed charges

The example divides €90 in fixed costs and €250 in usage charges. Only the fixed component changes. Unit B1 used zero kWh, so its entire bill comes from its fixed share.

| Strategy | Fixed share for each apartment | B1 bill |
| --- | --- | ---: |
| `area` (default) | Proportional to floor area | €21.00 |
| `equal` | One equal share per apartment | €22.50 |
| `mixed` | Average of the two unrounded shares | €21.75 |

For B1, the mixed share is half of €90 × 70/300 plus half of €90 × 1/4. The engine rounds only after combining the weights. Every strategy allocates the usage charge in proportion to the difference between consecutive readings.

## Desktop app

Use Python 3.10+ in a virtual environment. From the repository root, run

```bash
python -m pip install -r requirements.txt
python desktop.py
```

1. Choose **Split fixed charge by** to compare the three methods. Use **Import CSV / XML** to load either example. Click **Save snapshot** to keep the starting example. Change B1's current reading from 2110 to 2160 and press Enter. Its usage rises by 50 kWh. The €250 usage pool now covers 550 kWh and the building total stays at €340.
2. **Restore** retrieves the selected inputs and strategy from SQLite and recalculates the bill. Loading a file or restoring replaces unsaved edits.
3. **Export reports** opens a new timestamped folder under `output/` with PDF, Excel, CSV and HTML statements. The CSV stores charges in cents. The other formats show euros.

Use synthetic data only. Local snapshots in `output/history.sqlite` and exported files are unencrypted. Each snapshot stores inputs for a single period. Only explicit saves are retained. Earlier snapshots automatically keep their original floor-area rule.

## Architecture

```mermaid
flowchart TD
    A["CSV or XML"] --> B["Parse and validate readings"]
    B --> C["Desktop or command line"]
    C --> D["Split fixed costs by policy"]
    C --> E["Split usage costs by kWh"]
    D --> F["Reconcile both charges in cents"]
    E --> F
    F --> G["CSV and HTML"]
    F --> H["Excel and PDF on desktop"]
    C <-->|Desktop snapshots| I["Local SQLite"]
```

### Project structure

| Module | Responsibility |
| --- | --- |
| [readings.py](readings.py) | Parse CSV and XML into the same validated meter records |
| [allocation.py](allocation.py) | Validate inputs, apportion charges and reconcile cents |
| [desktop.py](desktop.py) | PySide6 table, charge controls and live feedback |
| [history.py](history.py) | Store each bill and its readings in one SQLite transaction |
| [reports.py](reports.py) | Generate Excel with openpyxl and PDF with Qt |
| [demo.py](demo.py) | Run the command line and write a ledger and printable HTML |

Run `python -m unittest -v` with desktop dependencies installed for the full suite. Without them the desktop tests are skipped.

## Command line · standard library only

Run from the repository root with Python 3.10 or later.

```bash
python demo.py
python demo.py --input examples/readings.xml --strategy mixed
python -m unittest -v
```

Open `output/statement.html` for a printable statement or inspect `output/ledger.csv` for the amounts in integer cents. Running the demo again replaces both outputs.

## Worked example with the floor-area rule

The [sample readings](examples/readings.csv) cover one billing period. The building has 300 m² of floor area and used 500 kWh. That makes the €90 fixed charge equivalent to €0.30/m² and the €250 variable charge equivalent to €0.50/kWh.

| Unit | Area (m²) | Energy (kWh) | Fixed | Usage | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| A1 | 60 | 120 | €18 | €60 | €78 |
| A2 | 80 | 180 | €24 | €90 | €114 |
| B1 | 70 | 0 | €21 | €0 | **€21** |
| B2 | 90 | 200 | €27 | €100 | €127 |
| **Building** | **300** | **500** | **€90** | **€250** | **€340** |

B1 pays €21 because its 70 m² account for 70/300 of the fixed charge. Its meter reading stayed at 2,110 kWh throughout the period.

## What happens to rounding differences?

Try allocating one extra cent in each component.

```bash
python demo.py --fixed 9001 --variable 25001
```

[The allocation engine](allocation.py) uses integer division for each share, then gives leftover cents to units with the largest remainders. Ties follow unit ID order, so sorting the input differently cannot change the bill. In this example B2 receives both extra cents.

## Input and validation

Choose [CSV](examples/readings.csv) or [XML](examples/readings.xml) with `--input`. Both examples represent the same four apartments. XML uses the following demo format.

```xml
<readings>
  <meter unit="A1" area_m2="60" previous_kwh="1500" current_kwh="1620"/>
</readings>
```

Use UTF-8 XML up to 2 MiB with no document type declaration. Each meter needs exactly the four attributes shown. CSV uses the same fields in the order shown. IDs start with an uppercase letter or digit and may also contain underscores and hyphens. Each unit needs a unique ID, a positive integer area and two non-negative whole-kWh readings. A decreasing reading requires review before import. A positive variable charge with zero building consumption raises an error.

The [allocation tests](test_allocation.py) cover rounding and reconciliation. The [import and policy tests](test_readings.py) check equivalent formats, malformed records and database upgrades. The [desktop tests](test_desktop.py) exercise edits, restores and export formats.
