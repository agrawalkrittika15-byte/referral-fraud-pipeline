"""
test_pipeline.py
------------------
Lightweight sanity checks for the fraud-detection business logic in
referral_pipeline.py. These are not a full test suite -- they exist to
catch obvious regressions in apply_business_logic() if the rules are
ever edited.

Run:
    python test_pipeline.py
"""

import pandas as pd
from referral_pipeline import apply_business_logic

REF_AT = pd.Timestamp("2023-06-15 10:00:00", tz="UTC")
FUTURE_EXPIRY = pd.Timestamp("2030-01-01")


def make_row(**overrides):
    """Build a one-row DataFrame with sane defaults, overridden per test."""
    base = {
        "num_reward_days": None,
        "referral_status": "Menunggu",
        "transaction_id": None,
        "transaction_status": None,
        "transaction_type": None,
        "transaction_at": pd.NaT,
        "referral_at": REF_AT,
        "referrer_membership_expired_date": FUTURE_EXPIRY,
        "referrer_is_deleted": False,
        "is_reward_granted": False,
    }
    base.update(overrides)
    df = pd.DataFrame([base])
    df["referral_at"] = pd.to_datetime(df["referral_at"], utc=True)
    df["transaction_at"] = pd.to_datetime(df["transaction_at"], utc=True)
    return df


def run_case(name, df, expected_valid):
    result = apply_business_logic(df.copy())
    actual_valid = bool(result["is_business_logic_valid"].iloc[0])
    reason = result["validation_reason"].iloc[0]
    status = "PASS" if actual_valid == expected_valid else "FAIL"
    print(f"[{status}] {name} -> valid={actual_valid} ({reason})")
    assert actual_valid == expected_valid, (
        f"{name}: expected valid={expected_valid}, got {actual_valid} ({reason})"
    )


def test_pending_no_reward_is_valid():
    df = make_row(referral_status="Menunggu", num_reward_days=None)
    run_case("Pending status, no reward", df, expected_valid=True)


def test_failed_no_reward_is_valid():
    df = make_row(referral_status="Tidak Berhasil", num_reward_days=None)
    run_case("Failed status, no reward", df, expected_valid=True)


def test_reward_but_not_successful_is_invalid():
    df = make_row(referral_status="Menunggu", num_reward_days=30)
    run_case("Reward assigned but status not Successful", df, expected_valid=False)


def test_reward_but_no_transaction_is_invalid():
    df = make_row(referral_status="Berhasil", num_reward_days=30, transaction_id=None)
    run_case("Reward assigned but no transaction linked", df, expected_valid=False)


def test_successful_zero_reward_is_invalid():
    df = make_row(referral_status="Berhasil", num_reward_days=0)
    run_case("Successful status but zero reward days", df, expected_valid=False)


def test_full_valid_condition_1():
    df = make_row(
        referral_status="Berhasil",
        num_reward_days=30,
        transaction_id="txn_1",
        transaction_status="Paid",
        transaction_type="New",
        transaction_at=REF_AT + pd.Timedelta(days=2),
        is_reward_granted=True,
    )
    run_case("Fully valid Condition-1 referral", df, expected_valid=True)


def test_transaction_before_referral_is_invalid():
    df = make_row(
        referral_status="Berhasil",
        num_reward_days=30,
        transaction_id="txn_2",
        transaction_status="Paid",
        transaction_type="New",
        transaction_at=REF_AT - pd.Timedelta(days=2),
        is_reward_granted=True,
    )
    run_case("Transaction occurred before referral", df, expected_valid=False)


if __name__ == "__main__":
    test_pending_no_reward_is_valid()
    test_failed_no_reward_is_valid()
    test_reward_but_not_successful_is_invalid()
    test_reward_but_no_transaction_is_invalid()
    test_successful_zero_reward_is_invalid()
    test_full_valid_condition_1()
    test_transaction_before_referral_is_invalid()
    print("\nAll tests passed.")