# Referral Program Fraud Detection Pipeline

Data Engineer take-home test — processes the referral program data, joins all
source tables into a single report, and flags potentially fraudulent referral
rewards using business rules.

## Project Structure

```
referral-fraud-pipeline/
├── data/                      # source CSVs (not committed)
├── output/                    # final report lands here (not committed)
├── profiling/                 # data profiling reports (not committed)
├── profile_data.py            # data profiling script
├── referral_pipeline.py       # main ETL + business logic script
├── test_pipeline.py           # sanity checks for the business logic rules
├── create_data_dictionary.py  # generates data_dictionary.xlsx
├── Dockerfile
├── requirements.txt
├── .gitignore
├── .dockerignore
└── README.md
```

## Setup (local, without Docker)

1. Install Python 3.11+
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
3. Place all 7 source CSVs into the `data/` folder.

## Running the scripts

**Data profiling** (null counts, distinct counts, etc. per column, per table):
```bash
python profile_data.py
```
Output: `profiling/data_profile_report.xlsx` and `.csv`

**Main pipeline** (clean, join, apply business rules, output report):
```bash
python referral_pipeline.py
```
Output: `output/referral_report.csv` (46 rows — one per referral)

**Data dictionary** (business-friendly column descriptions):
```bash
python create_data_dictionary.py
```
Output: `output/data_dictionary.xlsx`

**Tests** (sanity checks on the fraud-detection rules — not a full suite,
but enough to catch obvious regressions if the rules are edited later):
```bash
python test_pipeline.py
```
Expected output: 7 `[PASS]` lines and `All tests passed.`

## Running via Docker

Build the image:
```bash
docker build -t referral-pipeline .
```

Run the pipeline in a container:
```bash
docker run --name referral-temp referral-pipeline
```

Copy the generated report out of the container to your local `output/` folder:
```bash
docker cp referral-temp:/app/output/referral_report.csv output/referral_report.csv
docker rm referral-temp
```

(Note: a direct volume mount, e.g. `-v $(pwd)/output:/app/output`, can hit
file-permission issues on some Windows/Docker Desktop setups — the copy-out
approach above avoids that reliably.)

## Business logic assumptions

- **Timezone conversion:** `user_referrals` has no timezone column of its own.
  `referral_at`, `updated_at`, and `reward_granted_at` are localized using the
  referrer's `timezone_homeclub` (joined via `referrer_id -> user_logs.user_id`),
  as the best available proxy for the referrer's local business time.
  `transaction_at` uses its own `timezone_transaction` column directly.
- **Deduplication:** `user_logs` and `lead_log` contain repeated rows per
  user/lead (status history / duplicate entries) and are deduplicated to one
  row per ID before joining.
- **Reward-granted matching:** `is_business_logic_valid` Condition 1 requires
  a confirmed reward grant (`is_reward_granted = TRUE` in `user_referral_logs`,
  matched via `referral_id`). In this dataset, no "Berhasil" (Successful)
  referral has a matching confirmed grant record — meaning every referral
  currently marked successful with a reward is flagged **invalid**, since the
  reward was never actually confirmed as granted. This is treated as a
  legitimate fraud signal, not a data error.

## Output columns

See `data_dictionary.xlsx` for a full description of every column in
`referral_report.csv`, written for a non-technical audience.

`referral_report.csv` also includes a `validation_reason` column alongside
`is_business_logic_valid`, stating in plain language which rule drove that
row's valid/invalid flag (e.g. "Invalid: reward assigned but no transaction
linked"), so the flag doesn't require reading the code to interpret.

## Data quality safeguards

- `referral_pipeline.py` asserts row counts stay constant after every join
  (`assert len(df) == start_len`), so a duplicate-key join fan-out fails
  loudly instead of silently inflating the report.
- Before writing output, the script asserts the final report has the
  expected 46 rows (per the take-home spec), catching any unexpected drop
  or duplication upstream.
- `test_pipeline.py` runs 7 synthetic scenarios through the fraud-detection
  rules (pending/no-reward, fully valid referral, reward-but-no-transaction,
  transaction-before-referral, etc.) to catch regressions if the rules are
  ever modified.

## Project hygiene

- `requirements.txt` pins exact dependency versions so the Docker build is
  reproducible.
- `.gitignore` excludes generated files (`output/`, `profiling/`) from
  version control — they're reproducible by re-running the scripts, not
  meant to be committed.
- `.dockerignore` keeps the Docker build context small (excludes `.git`,
  generated outputs, and local virtual environments).