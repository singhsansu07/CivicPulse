
import pandas as pd
import duckdb
import sys
import time
import hashlib
from pathlib import Path
from datetime import datetime

start = time.perf_counter()

if len(sys.argv) != 2:
    sys.exit("Please provide the CSV file path.")

file_path = Path(sys.argv[1])
source_file = file_path.name

file_hash = hashlib.sha256(
    file_path.read_bytes()
).hexdigest()

df = pd.read_csv(
    file_path,
    dtype=str,
    keep_default_na=False
)

rows_read = len(df)

required_columns = [
    "TICKET_ID", "CREATED", "CLOSED",
    "ISSUE", "AREA", "STATE", "VIA",
    "CUST_NAME", "PHONE", "CUST_ID", "PLAN"
]

if set(df.columns) != set(required_columns):
    sys.exit("Invalid CSV structure")

df = df.drop(columns=["CUST_NAME", "PHONE"])

df["source_file"] = source_file
df["source_row"] = range(2, len(df) + 2)

Path("data/processed").mkdir(
    parents=True, exist_ok=True
)

con = duckdb.connect(
    "data/processed/civicpulse.duckdb"
)

con.execute("""
CREATE TABLE IF NOT EXISTS run_log (
    source_file VARCHAR,
    file_hash VARCHAR,
    run_time TIMESTAMP,
    rows_read BIGINT,
    rows_loaded BIGINT,
    rows_set_aside BIGINT,
    duration_seconds DOUBLE,
    status VARCHAR
)
""")


previous_rows = con.execute("""
    SELECT rows_read, rows_loaded, rows_set_aside
    FROM run_log
    WHERE source_file = ?
    AND file_hash = ?
    AND status = 'SUCCESS'
""", [source_file, file_hash]).fetchall()

previous = previous_rows[0] if previous_rows else None


if previous:
    con.execute("""
        INSERT INTO run_log
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        source_file, file_hash, datetime.now(),
        *previous,
        time.perf_counter() - start,
        "SKIPPED_ALREADY_LOADED"
    ])

    print("File already loaded. No duplicates added.")
    con.close()
    sys.exit(0)

    
if con.execute("""
    SELECT COUNT(*) FROM run_log
    WHERE status = 'SUCCESS'
""").fetchall()[0][0]:

    con.close()
    sys.exit("This first-month loader supports one source file only.")

def parse_date(value):
    formats = [
        "%d-%m-%Y %H:%M",
        "%d/%m/%y %I:%M %p",
        "%Y-%m-%dT%H:%M:%S"
    ]

    for fmt in formats:
        try:
            return datetime.strptime(
                value.strip(), fmt
            )
        except ValueError:
            continue

    return None

valid_rows = []
rejected_rows = []
seen_ids = set()

for _, row in df.iterrows():

    record = row.to_dict()
    reasons = []

    ticket_id = row["TICKET_ID"].strip()
    created = parse_date(row["CREATED"])
    closed = parse_date(row["CLOSED"])

    if not ticket_id:
        reasons.append("MISSING_TICKET_ID")

    if created is None:
        reasons.append("INVALID_CREATED")

    if row["CLOSED"].strip() and closed is None:
        reasons.append("INVALID_CLOSED")

    if created and closed and closed < created:
        reasons.append("CLOSED_BEFORE_CREATED")

    if row["ISSUE"].strip().upper() == "TEST":
        reasons.append("TEST_RECORD")

    if not row["ISSUE"].strip():
        reasons.append("MISSING_ISSUE")

    if ticket_id in seen_ids:
        reasons.append("DUPLICATE_TICKET")

    if reasons:
        record["reason_code"] = "|".join(reasons)
        rejected_rows.append(record)

    else:
        seen_ids.add(ticket_id)

        record["created_at"] = created
        record["closed_at"] = closed

        record["area_clean"] = (
            row["AREA"].strip() or "Unallocated"
        )

        record["in_scope"] = (
            row["ISSUE"].strip().upper()
            not in ["INSTALLATION", "BILLING"]
        )

        valid_rows.append(record)

loaded_df = pd.DataFrame(
    valid_rows,
    columns=[
        *df.columns,
        "created_at",
        "closed_at",
        "area_clean",
        "in_scope"
    ]
)

rejects_df = pd.DataFrame(
    rejected_rows,
    columns=[*df.columns, "reason_code"]
)

loaded_df["created_at"] = pd.to_datetime(
    loaded_df["created_at"]
)

loaded_df["closed_at"] = pd.to_datetime(
    loaded_df["closed_at"]
)

loaded_df["in_scope"] = loaded_df["in_scope"].astype(bool)

rows_loaded = len(loaded_df)
rows_set_aside = len(rejects_df)

assert rows_read == rows_loaded + rows_set_aside

con.register("loaded_data", loaded_df)
con.register("rejected_data", rejects_df)

con.execute("BEGIN TRANSACTION")

try:
    con.execute("""
        CREATE TABLE tickets AS
        SELECT * FROM loaded_data
    """)

    con.execute("""
        CREATE TABLE rejects AS
        SELECT * FROM rejected_data
    """)

    duration = round(
        time.perf_counter() - start, 3
    )

    con.execute("""
        INSERT INTO run_log
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, [
        source_file,
        file_hash,
        datetime.now(),
        rows_read,
        rows_loaded,
        rows_set_aside,
        duration,
        "SUCCESS"
    ])

    con.execute("COMMIT")

except Exception:
    con.execute("ROLLBACK")
    raise

finally:
    con.close()

print("\nFILE LOADED SUCCESSFULLY")
print("-------------------------")
print("Source file:", source_file)
print("Rows read:", rows_read)
print("Rows loaded:", rows_loaded)
print("Rows set aside:", rows_set_aside)
print("Duration:", duration, "seconds")
print("Reconciliation:",
      rows_read == rows_loaded + rows_set_aside)
