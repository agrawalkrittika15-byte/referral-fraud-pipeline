"""
referral_pipeline.py
---------------------
Springer Capital - Data Engineer Take-Home Test

Loads, cleans, joins, and applies fraud-detection business rules to the
referral program data, producing a single analysis-ready report.

Run:
    python referral_pipeline.py
"""

import os
import warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

DATA_DIR = "data"
OUTPUT_DIR = "output"
os.makedirs(OUTPUT_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# 1. LOAD
# ---------------------------------------------------------------------------
def load_data(data_dir):
    na_vals = ["null", "NULL", "None", ""]
    files = {
        "lead_logs": "lead_log.csv",
        "user_referrals": "user_referrals.csv",
        "user_referral_logs": "user_referral_logs.csv",
        "user_logs": "user_logs.csv",
        "user_referral_statuses": "user_referral_statuses.csv",
        "referral_rewards": "referral_rewards.csv",
        "paid_transactions": "paid_transactions.csv",
    }
    tables = {}
    for name, filename in files.items():
        tables[name] = pd.read_csv(os.path.join(data_dir, filename), na_values=na_vals)
    return tables


# ---------------------------------------------------------------------------
# 2. CLEAN
# ---------------------------------------------------------------------------
def initcap(series):
    return series.apply(lambda x: x.title() if isinstance(x, str) else x)


def clean_user_logs(df):
    df = df.copy()
    df = df.drop_duplicates(subset=["user_id"], keep="first")
    df["is_deleted"] = df["is_deleted"].astype(str).str.lower().map({"true": True, "false": False})
    df["membership_expired_date"] = pd.to_datetime(df["membership_expired_date"], errors="coerce")
    df["name"] = initcap(df["name"])
    return df


def clean_lead_logs(df):
    df = df.copy()
    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce", utc=True)
    df = df.sort_values("created_at").drop_duplicates(subset=["lead_id"], keep="last")
    df["current_status"] = initcap(df["current_status"])
    df["source_category"] = initcap(df["source_category"])
    return df


def clean_user_referral_logs(df):
    df = df.copy()
    df["is_reward_granted"] = df["is_reward_granted"].astype(str).str.upper().map(
        {"TRUE": True, "FALSE": False}
    )
    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce", utc=True)
    granted = (
        df[df["is_reward_granted"] == True]
        .sort_values("created_at")
        .drop_duplicates(subset=["user_referral_id"], keep="last")
        .rename(columns={"created_at": "reward_granted_at"})
        [["user_referral_id", "reward_granted_at", "is_reward_granted"]]
    )
    return granted


def clean_referral_rewards(df):
    df = df.copy()
    df["num_reward_days"] = df["reward_value"].astype(str).str.extract(r"(\d+)").astype(float)
    return df


def clean_paid_transactions(df):
    df = df.copy()
    df["transaction_status"] = initcap(df["transaction_status"])
    df["transaction_type"] = initcap(df["transaction_type"])
    df["transaction_at"] = pd.to_datetime(df["transaction_at"], errors="coerce", utc=True)
    return df


def clean_user_referrals(df):
    df = df.copy()
    df["referral_at"] = pd.to_datetime(df["referral_at"], errors="coerce", utc=True)
    df["updated_at"] = pd.to_datetime(df["updated_at"], errors="coerce", utc=True)
    df["referral_source"] = initcap(df["referral_source"])
    df["referee_name"] = initcap(df["referee_name"])
    df = df.drop_duplicates(subset=["referral_id"], keep="first")
    return df


def clean_user_referral_statuses(df):
    df = df.copy()
    df["description"] = initcap(df["description"])
    return df


# ---------------------------------------------------------------------------
# 3. PROCESS: join everything down to one row per referral
# ---------------------------------------------------------------------------
def build_report(tables):
    referrals = clean_user_referrals(tables["user_referrals"])
    logs = clean_user_logs(tables["user_logs"])
    statuses = clean_user_referral_statuses(tables["user_referral_statuses"])
    rewards = clean_referral_rewards(tables["referral_rewards"])
    txns = clean_paid_transactions(tables["paid_transactions"])
    leads = clean_lead_logs(tables["lead_logs"])
    granted = clean_user_referral_logs(tables["user_referral_logs"])

    df = referrals.copy()
    start_len = len(df)

    df = df.merge(
        statuses.rename(columns={"id": "user_referral_status_id", "description": "referral_status"}),
        on="user_referral_status_id", how="left"
    )
    assert len(df) == start_len, "duplicate keys in statuses join"

    df = df.merge(
        rewards.rename(columns={"id": "referral_reward_id"})[["referral_reward_id", "reward_value", "num_reward_days", "reward_type"]],
        on="referral_reward_id", how="left"
    )
    assert len(df) == start_len, "duplicate keys in rewards join"

    df = df.merge(
        txns.rename(columns={"transaction_id": "transaction_id"}),
        on="transaction_id", how="left"
    )
    assert len(df) == start_len, "duplicate keys in transactions join"

    referrer_cols = logs.rename(columns={
        "user_id": "referrer_id",
        "name": "referrer_name",
        "phone_number": "referrer_phone_number",
        "homeclub": "referrer_homeclub",
        "timezone_homeclub": "referrer_timezone",
        "membership_expired_date": "referrer_membership_expired_date",
        "is_deleted": "referrer_is_deleted",
    })[["referrer_id", "referrer_name", "referrer_phone_number", "referrer_homeclub",
        "referrer_timezone", "referrer_membership_expired_date", "referrer_is_deleted"]]
    df = df.merge(referrer_cols, on="referrer_id", how="left")
    assert len(df) == start_len, "duplicate keys in referrer join"

    df = df.merge(
        granted.rename(columns={"user_referral_id": "referral_id"}),
        on="referral_id", how="left"
    )
    assert len(df) == start_len, "duplicate keys in granted join"
    df["is_reward_granted"] = df["is_reward_granted"].fillna(False)

    df = df.merge(
        leads.rename(columns={"lead_id": "referee_id", "source_category": "lead_source_category"})[
            ["referee_id", "lead_source_category"]
        ],
        on="referee_id", how="left"
    )
    assert len(df) == start_len, "duplicate keys in leads join"

    conditions = [
        df["referral_source"] == "User Sign Up",
        df["referral_source"] == "Draft Transaction",
        df["referral_source"] == "Lead",
    ]
    choices = ["Online", "Offline", df["lead_source_category"]]
    df["referral_source_category"] = np.select(conditions, choices, default=None)

    def localize(ts_col, tz_col):
        out = []
        for ts, tz in zip(df[ts_col], df[tz_col]):
            if pd.isna(ts):
                out.append(pd.NaT)
            elif pd.isna(tz):
                out.append(ts)
            else:
                out.append(ts.tz_convert(tz))
        return out

    df["referral_at_local"] = localize("referral_at", "referrer_timezone")
    df["updated_at_local"] = localize("updated_at", "referrer_timezone")
    df["reward_granted_at_local"] = localize("reward_granted_at", "referrer_timezone")
    df["transaction_at_local"] = localize("transaction_at", "timezone_transaction")

    return df


# ---------------------------------------------------------------------------
# 4. BUSINESS LOGIC: is_business_logic_valid
# ---------------------------------------------------------------------------
def apply_business_logic(df):
    reward_days = df["num_reward_days"].fillna(0)
    has_reward = reward_days > 0
    no_reward = df["num_reward_days"].isna()
    status = df["referral_status"]
    has_txn = df["transaction_id"].notna()
    txn_paid = df["transaction_status"] == "Paid"
    txn_new = df["transaction_type"] == "New"
    txn_after_referral = df["transaction_at"] > df["referral_at"]
    txn_before_referral = df["transaction_at"] < df["referral_at"]
    same_month = df["transaction_at"].dt.to_period("M") == df["referral_at"].dt.to_period("M")
    membership_active = df["referrer_membership_expired_date"] >= df["referral_at"].dt.tz_localize(None)
    referrer_active = df["referrer_is_deleted"] == False
    reward_granted = df["is_reward_granted"] == True

    cond1_valid = (
        has_reward & (status == "Berhasil") & has_txn & txn_paid & txn_new
        & txn_after_referral & same_month & membership_active & referrer_active & reward_granted
    )
    cond2_valid = status.isin(["Menunggu", "Tidak Berhasil"]) & no_reward

    invalid1 = has_reward & (status != "Berhasil")
    invalid2 = has_reward & (~has_txn)
    invalid3 = no_reward & has_txn & txn_paid & txn_after_referral
    invalid4 = (status == "Berhasil") & (reward_days == 0)
    invalid5 = df["transaction_at"].notna() & txn_before_referral

    is_invalid = invalid1 | invalid2 | invalid3 | invalid4 | invalid5
    is_valid = (cond1_valid | cond2_valid) & (~is_invalid)

    df["is_business_logic_valid"] = is_valid
    return df


# ---------------------------------------------------------------------------
# 5. OUTPUT
# ---------------------------------------------------------------------------
def finalize_output(df):
    df = df.reset_index(drop=True)
    df.insert(0, "referral_details_id", df.index + 101)

    df = df.drop(columns=["referral_at", "updated_at", "reward_granted_at", "transaction_at"])

    out = df.rename(columns={
        "referral_at_local": "referral_at",
        "updated_at_local": "updated_at",
        "reward_granted_at_local": "reward_granted_at",
        "transaction_at_local": "transaction_at",
    })

    cols = [
        "referral_details_id", "referral_id", "referral_source", "referral_source_category",
        "referral_at", "referrer_id", "referrer_name", "referrer_phone_number", "referrer_homeclub",
        "referee_id", "referee_name", "referee_phone", "referral_status", "num_reward_days",
        "transaction_id", "transaction_status", "transaction_at", "transaction_location",
        "transaction_type", "updated_at", "reward_granted_at", "is_business_logic_valid",
    ]
    out = out[cols]
    return out


def main():
    print("Loading data...")
    tables = load_data(DATA_DIR)

    print("Cleaning + joining...")
    df = build_report(tables)

    print("Applying business logic...")
    df = apply_business_logic(df)

    print("Finalizing output...")
    report = finalize_output(df)

    out_path = os.path.join(OUTPUT_DIR, "referral_report.csv")
    report.to_csv(out_path, index=False)

    print(f"\nDone. {len(report)} rows written to {out_path}")
    print(f"Valid: {report['is_business_logic_valid'].sum()}  |  Invalid: {(~report['is_business_logic_valid']).sum()}")


if __name__ == "__main__":
    main()