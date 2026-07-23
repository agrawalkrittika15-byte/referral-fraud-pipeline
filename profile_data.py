"""
profile_data.py
----------------
Data Profiling script for the Referral Program tables.
"""

import pandas as pd
import os
import glob
import warnings

DATA_DIR = "data"
OUTPUT_DIR = "profiling"
os.makedirs(OUTPUT_DIR, exist_ok=True)


def load_raw_csvs(data_dir):
    tables = {}
    for path in sorted(glob.glob(os.path.join(data_dir, "*.csv"))):
        table_name = os.path.splitext(os.path.basename(path))[0]
        df = pd.read_csv(path, na_values=["null", "NULL", ""])
        tables[table_name] = df
    return tables


def profile_column(series):
    n = len(series)
    null_count = int(series.isna().sum())
    non_null = series.dropna()
    dtype = str(series.dtype)
    min_val, max_val, max_len = None, None, None

    if pd.api.types.is_numeric_dtype(series):
        if len(non_null):
            min_val, max_val = non_null.min(), non_null.max()
        max_len = int(non_null.astype(str).str.len().max()) if len(non_null) else None
    else:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed = pd.to_datetime(non_null, errors="coerce", utc=True)
        if len(non_null) > 0 and parsed.notna().mean() > 0.9:
            min_val, max_val = str(parsed.min()), str(parsed.max())
            dtype = "datetime (string)"
        max_len = int(non_null.astype(str).str.len().max()) if len(non_null) else None
        if min_val is None and len(non_null):
            min_val, max_val = non_null.astype(str).min(), non_null.astype(str).max()

    return {
        "Data Type": dtype,
        "Row Count": n,
        "Null Count": null_count,
        "Percentage Populated": f"{(1 - null_count / n) * 100:.2f}%" if n else "0.00%",
        "Distinct Value Count": int(non_null.nunique()),
        "Min Value": min_val,
        "Max Value": max_val,
        "Max Actual Length": max_len,
    }


def profile_table(df):
    rows = []
    for col in df.columns:
        stats = {"Column Name": col}
        stats.update(profile_column(df[col]))
        rows.append(stats)
    return pd.DataFrame(rows)


def main():
    tables = load_raw_csvs(DATA_DIR)
    all_profiles = []
    excel_path = os.path.join(OUTPUT_DIR, "data_profile_report.xlsx")
    with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
        for table_name, df in tables.items():
            print(f"Profiling {table_name} ({len(df)} rows, {len(df.columns)} cols)...")
            profile_df = profile_table(df)
            profile_df.insert(0, "Table Name", table_name)
            all_profiles.append(profile_df)
            profile_df.drop(columns=["Table Name"]).to_excel(
                writer, sheet_name=table_name[:31], index=False
            )

    combined = pd.concat(all_profiles, ignore_index=True)
    combined.to_csv(os.path.join(OUTPUT_DIR, "data_profile_report.csv"), index=False)
    print(f"\nDone. See {OUTPUT_DIR}/data_profile_report.xlsx")


if __name__ == "__main__":
    main()
