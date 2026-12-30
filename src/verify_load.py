
import duckdb

con = duckdb.connect(
    "data/processed/civicpulse.duckdb",
    read_only=True
)

source = "TB_tickets_2025_11.csv"

print("\nAVAILABLE TABLES:")
print(con.execute("SHOW TABLES").df())

print("\nRUN LOG:")
print(con.execute("""
    SELECT source_file,
           rows_read,
           rows_loaded,
           rows_set_aside,
           duration_seconds,
           status
    FROM run_log
    ORDER BY run_time DESC
""").df().to_string(index=False))

loaded = con.execute("""
    SELECT COUNT(*) FROM tickets
    WHERE source_file = ?
""", [source]).fetchall()[0][0]

rejected = con.execute("""
    SELECT COUNT(*) FROM rejects
    WHERE source_file = ?
""", [source]).fetchall()[0][0]

log = con.execute("""
    SELECT rows_read, rows_loaded, rows_set_aside
    FROM run_log
    WHERE source_file = ?
    AND status = 'SUCCESS'
    ORDER BY run_time DESC
    LIMIT 1
""", [source]).fetchall()

if not log:
    con.close()
    raise RuntimeError("No successful load found")

rows_read, logged_loaded, logged_rejected = log[0]

print("\nACTUAL DATABASE COUNTS:")
print("Rows read:", rows_read)
print("Rows loaded:", loaded)
print("Rows set aside:", rejected)
print("Total accounted for:", loaded + rejected)

print("\nREJECT REASONS:")
print(con.execute("""
    SELECT reason_code, COUNT(*) AS total
    FROM rejects
    WHERE source_file = ?
    GROUP BY reason_code
    ORDER BY total DESC
""", [source]).df().to_string(index=False))

passed = (
    rows_read == loaded + rejected
    and loaded == logged_loaded
    and rejected == logged_rejected
    and rows_read == 2552
)

print("\nRECONCILIATION CHECK:", passed)

if passed:
    print("PASS: All source rows are accounted for.")
else:
    print("FAIL: Row counts do not match.")

con.close()
