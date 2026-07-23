"""
create_data_dictionary.py
--------------------------
Generates data_dictionary.xlsx: a plain-language description of every column
in output/referral_report.csv, intended for non-technical business users.

Run:
    python create_data_dictionary.py
"""

import pandas as pd
import os

OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)

rows = [
    ("referral_details_id", "Integer", "A unique row number for this report, used only for reference (not a business ID).", "Always populated."),
    ("referral_id", "Text", "The unique ID of the referral itself, from the original sign-up record.", "Always populated."),
    ("referral_source", "Text", "How the referral was created: 'User Sign Up' (referee signed up online), 'Draft Transaction' (started in-club), or 'Lead' (came from a sales lead).", "Always populated."),
    ("referral_source_category", "Text", "Simplified grouping of referral_source into 'Online', 'Offline', or the lead's original source category.", "May be blank if the referral came from a lead not found in our lead records."),
    ("referral_at", "Date/Time", "When the referral was created, shown in the referrer's local club time (not UTC).", "Always populated."),
    ("referrer_id", "Text", "The unique ID of the existing member who made the referral.", "May be blank for a small number of older/incomplete records."),
    ("referrer_name", "Text", "Name of the member who made the referral.", "Blank if referrer_id is blank or the referrer's profile could not be found."),
    ("referrer_phone_number", "Text", "Phone number of the referrer.", "Blank if referrer_id is blank or the referrer's profile could not be found."),
    ("referrer_homeclub", "Text", "The gym/club branch the referrer belongs to.", "Blank if referrer_id is blank or the referrer's profile could not be found."),
    ("referee_id", "Text", "The unique ID of the new person being referred (only present when the referral came from a Lead).", "Blank when referral_source is not 'Lead'."),
    ("referee_name", "Text", "Name of the person being referred.", "May be blank for some records."),
    ("referee_phone", "Text", "Phone number of the person being referred.", "Always populated."),
    ("referral_status", "Text", "Current status of the referral: 'Berhasil' (Successful), 'Menunggu' (Pending), or 'Tidak Berhasil' (Failed).", "Always populated."),
    ("num_reward_days", "Number", "Number of free membership days awarded as the referral reward, if any.", "Blank means no reward has been assigned to this referral."),
    ("transaction_id", "Text", "ID of the purchase/transaction linked to this referral, if one occurred.", "Blank means no transaction is linked yet."),
    ("transaction_status", "Text", "Status of the linked transaction, e.g. 'Paid'.", "Blank if there is no linked transaction."),
    ("transaction_at", "Date/Time", "When the linked transaction happened, shown in the transaction location's local time.", "Blank if there is no linked transaction."),
    ("transaction_location", "Text", "Club/branch where the linked transaction took place.", "Blank if there is no linked transaction."),
    ("transaction_type", "Text", "Type of transaction, e.g. 'New' (new membership) or 'Rejoin'.", "Blank if there is no linked transaction."),
    ("updated_at", "Date/Time", "When this referral record was last updated, shown in the referrer's local club time.", "Always populated."),
    ("reward_granted_at", "Date/Time", "When the reward was actually confirmed/granted to the referee, if it was.", "Blank means the reward has not been confirmed as granted -- see note below."),
    ("is_business_logic_valid", "True/False", "Our fraud-check flag. TRUE means this referral reward passes all the business rules for a legitimate reward. FALSE means it fails at least one rule and should be reviewed before payout.", "Always populated (never blank)."),
]

df = pd.DataFrame(rows, columns=["Column Name", "Data Type", "Description", "Notes / Constraints"])

notes_df = pd.DataFrame({
    "Important Note": [
        "In the current dataset, no referral marked 'Berhasil' (Successful) with a reward "
        "has a confirmed reward-grant record. This means every currently 'Successful' "
        "referral with a reward is flagged is_business_logic_valid = FALSE, because the "
        "reward was never confirmed as actually given to the referee. This is flagged as "
        "a genuine finding worth investigating, not a data error in this report.",
        "",
        "All date/time values have been converted from the raw UTC timestamps into local "
        "club time, so they reflect what a staff member on the ground would have seen on "
        "their clock at that moment.",
    ]
})

excel_path = os.path.join(OUTPUT_DIR, "data_dictionary.xlsx")
with pd.ExcelWriter(excel_path, engine="openpyxl") as writer:
    df.to_excel(writer, sheet_name="Data Dictionary", index=False)
    notes_df.to_excel(writer, sheet_name="Key Findings", index=False)

    for sheet_name, frame in [("Data Dictionary", df), ("Key Findings", notes_df)]:
        ws = writer.sheets[sheet_name]
        for i, col in enumerate(frame.columns, start=1):
            max_len = max(frame[col].astype(str).map(len).max(), len(col)) + 2
            ws.column_dimensions[chr(64 + i)].width = min(max_len, 60)

print(f"Done. See {excel_path}")