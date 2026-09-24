# file: ch09_mapping/build_source_db.py
"""Create a small SQLite 'operational database' from the kit CSV files,
plus a second party source: the Kestrelford Wealth CRM (crm_clients)."""
import csv
import sqlite3
from pathlib import Path

from ekai.paths import DATA_DIR

DB_PATH = Path(__file__).with_name("kestrelford_ops.db")
TABLES = {  # table -> (CSV file, primary key)
    "parties": ("parties.csv", "party_id"),
    "policies": ("policies.csv", "policy_number"),
    "coverages": ("coverages.csv", "coverage_id"),
}
# The wealth CRM spells names its own way and uses its own keys.
CRM_ROWS = [
    ("C-01", "Brambleway Retail Incorporated", "risk.brambleway@example.com", "US"),
    ("C-02", "Wrenfield Air Limited", "insurance.wrenfield@example.com", "GB"),
    ("C-03", "Amelia Thornbury", "amelia.thornbury@example.com", "US"),
    ("C-04", "Amelia Thornberry", "a.thornberry@example.com", "US"),
    ("C-05", "Rohan Mehta", "rohan.mehta@example.com", "IN"),
    ("C-06", "Tallowmere Bank", "treasury.tallowmere@example.com", "GB"),
    ("C-07", "Copperdale Foods LLC", "hello.copperdale@example.com", "US"),
    ("C-08", "Nightjar Ventures Ltd", "office.nightjar@example.com", "GB"),
]
# One policy row with problems, to show how the mapper quarantines bad data.
BAD_POLICY = ("POL-1013", "MotorPolicy", "P015", "P001", "Motor", "31/12/2026",
              "2027-12-30", "455.00", "XYZ", "US-TX", "")


def load_csv_table(con: sqlite3.Connection, table: str, file: str, key: str):
    with open(DATA_DIR / file, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cols = list(rows[0])
    col_defs = ", ".join(f"{c} TEXT" + (" PRIMARY KEY" if c == key else "")
                         for c in cols)
    con.execute(f"CREATE TABLE {table} ({col_defs})")
    marks = ", ".join("?" for _ in cols)
    con.executemany(f"INSERT INTO {table} VALUES ({marks})",
                    [tuple(r[c] for c in cols) for r in rows])
    return len(rows)


def build(db_path: Path = DB_PATH, verbose: bool = False) -> Path:
    db_path.unlink(missing_ok=True)  # always start from a clean copy
    con = sqlite3.connect(db_path)
    for table, (file, key) in TABLES.items():
        rows = load_csv_table(con, table, file, key)
        if verbose:
            print(f"{table:<12} {rows:>3} rows")
    con.execute("INSERT INTO policies VALUES (?,?,?,?,?,?,?,?,?,?,?)", BAD_POLICY)
    con.execute("CREATE TABLE crm_clients (client_id TEXT PRIMARY KEY, "
                "display_name TEXT, email TEXT, country TEXT)")
    con.executemany("INSERT INTO crm_clients VALUES (?,?,?,?)", CRM_ROWS)
    con.commit()
    con.close()
    return db_path


if __name__ == "__main__":
    print("Created", build(verbose=True).name)
