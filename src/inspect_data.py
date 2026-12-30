
import pandas as pd

file_path = "data/raw/TB_tickets_2025_11.csv"

df = pd.read_csv(
    file_path,
    dtype=str,
    keep_default_na=False
)

safe_df = df.drop(columns=["CUST_NAME", "PHONE"])

print("FIRST FIVE ROWS:")
print(safe_df.head().to_string(index=False))

print("\nCOLUMN NAMES:")
print(df.columns.tolist())

print("\nTOTAL ROWS:")
print(len(df))

print("\nTOTAL COLUMNS:")
print(len(df.columns))

print("\nMISSING VALUES:")
print(df.eq("").sum())
