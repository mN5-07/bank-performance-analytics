import json
import logging
from datetime import date
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_URL = "https://api.fdic.gov/banks/financials"

PAGE_SIZE = 1000
START_YEAR = 2019
END_YEAR = 2025

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "fdic"

FIELDS = [
    "ID",
    "CERT",
    "REPDTE",
    "NAME",
    "STALP",
    "ASSET",
    "DEP",
    "LNLSNET",
    "NETINC",
    "EQ",
    "ROA"
]

REQUIRED_FIELDS = {
    "ID",
    "CERT",
    "REPDTE"
}


# --------------------------------------------------
# Logging
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)








# --------------------------------------------------
# HTTP session configuration
# --------------------------------------------------

def create_session() -> requests.Session:
    """Create an HTTP session with automatic retries."""

    session = requests.Session()

    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[
            429,
            500,
            502,
            503,
            504
        ],
        allowed_methods=["GET"],
        respect_retry_after_header=True
    )

    adapter = HTTPAdapter(
        max_retries=retry_strategy
    )

    session.mount("https://", adapter)

    return session


# --------------------------------------------------
# Generate quarterly reporting dates
# --------------------------------------------------

def generate_quarter_dates(
    start_year: int,
    end_year: int
) -> list[date]:
    """Generate quarter-end reporting dates."""

    if start_year > end_year:
        raise ValueError(
            "Start year must be less than or equal to end year."
        )

    quarter_ends = [
        (3, 31),
        (6, 30),
        (9, 30),
        (12, 31)
    ]

    reporting_dates = []

    for year in range(start_year, end_year + 1):

        for month, day in quarter_ends:

            reporting_dates.append(
                date(year, month, day)
            )

    return reporting_dates


# --------------------------------------------------
# Save validated quarterly records
# --------------------------------------------------

def save_quarter(
    records: list[dict],
    reporting_date: date
) -> Path:
    """Save validated financial records as JSON Lines."""

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    file_path = (
        RAW_DIR /
        f"financials_{reporting_date:%Y%m%d}.jsonl"
    )

    temp_path = file_path.with_suffix(".jsonl.part")

    with temp_path.open("w", encoding="utf-8") as file:

        for record in records:

            file.write(
                json.dumps(
                    record,
                    ensure_ascii=False,
                    allow_nan=False
                ) + "\n"
            )

    temp_path.replace(file_path)

    logger.info(
        "Saved %s records to %s",
        len(records),
        file_path.name
    )

    return file_path


# --------------------------------------------------
# Read previously extracted records
# --------------------------------------------------

def read_quarter(file_path: Path) -> list[dict]:
    """Load financial records from a JSONL file."""

    with file_path.open("r", encoding="utf-8") as file:

        return [
            json.loads(line)
            for line in file
            if line.strip()
        ]





# --------------------------------------------------
# Extract individual API page
# --------------------------------------------------

def fetch_page(
    session: requests.Session,
    reporting_date: date,
    offset: int
) -> dict:
    """Retrieve one page of FDIC financial records."""

    params = {
        "filters": f"REPDTE:{reporting_date:%Y%m%d}",
        "fields": ",".join(FIELDS),
        "limit": PAGE_SIZE,
        "offset": offset,
        "sort_by": "CERT",
        "sort_order": "ASC",
        "format": "json"
    }

    response = session.get(
        BASE_URL,
        params=params,
        timeout=30
    )

    response.raise_for_status()

    payload = response.json()

    if "data" not in payload or "meta" not in payload:
        raise ValueError(
            "Unexpected FDIC API response structure."
        )

    return payload








# --------------------------------------------------
# Validate quarterly extraction
# --------------------------------------------------

def validate_records(
    records: list[dict],
    expected_count: int,
    reporting_date: date
) -> None:
    """Validate completeness, uniqueness and reporting dates."""

    expected_date = reporting_date.strftime("%Y%m%d")

    if not records:
        raise ValueError("No financial records retrieved.")

    if len(records) != expected_count:
        raise ValueError(
            f"Expected {expected_count:,} records, "
            f"received {len(records):,}."
        )

    record_ids = set()
    bank_quarters = set()
    observed_fields = set()

    for record in records:

        observed_fields.update(record)

        missing_fields = {
            field
            for field in REQUIRED_FIELDS
            if record.get(field) in (None, "")
        }

        if missing_fields:
            raise ValueError(
                f"Missing required fields: {missing_fields}"
            )

        if record["REPDTE"] != expected_date:
            raise ValueError(
                f"Unexpected reporting date: {record['REPDTE']}"
            )

        record_id = record["ID"]

        bank_quarter = (
            str(record["CERT"]),
            record["REPDTE"]
        )

        if record_id in record_ids:
            raise ValueError(
                f"Duplicate record ID: {record_id}"
            )

        if bank_quarter in bank_quarters:
            raise ValueError(
                f"Duplicate bank-quarter: {bank_quarter}"
            )

        record_ids.add(record_id)
        bank_quarters.add(bank_quarter)

    missing_columns = set(FIELDS) - observed_fields

    if missing_columns:
        raise ValueError(
            f"Expected columns absent from extraction: "
            f"{missing_columns}"
        )

    logger.info(
        "Validation passed | Records: %s | Unique IDs: %s",
        len(records),
        len(record_ids)
    )










    # --------------------------------------------------
# Extract all records for a reporting quarter
# --------------------------------------------------

def extract_quarter(
    session: requests.Session,
    reporting_date: date
) -> list[dict]:
    """Extract and validate all records for one quarter."""

    records = []
    offset = 0
    expected_count = None

    logger.info(
        "Starting extraction for %s",
        reporting_date
    )

    while True:

        payload = fetch_page(
            session=session,
            reporting_date=reporting_date,
            offset=offset
        )

        current_total = int(payload["meta"]["total"])

        if expected_count is None:
            expected_count = current_total

        elif current_total != expected_count:
            raise ValueError(
                "API record count changed during extraction."
            )

        page_records = [
            item["data"]
            for item in payload["data"]
        ]

        if not page_records:
            raise ValueError(
                f"Unexpected empty page at offset {offset}."
            )

        records.extend(page_records)

        offset += len(page_records)

        logger.info(
            "Retrieved %s of %s records",
            len(records),
            expected_count
        )

        if len(records) >= expected_count:
            break

    validate_records(
        records=records,
        expected_count=expected_count,
        reporting_date=reporting_date
    )

    return records









# --------------------------------------------------
# Main execution
# --------------------------------------------------

def main() -> None:

    reporting_dates = generate_quarter_dates(
        START_YEAR,
        END_YEAR
    )

    RAW_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    counts_path = RAW_DIR / "counts.json"

    if counts_path.exists():
        counts = json.loads(
            counts_path.read_text(encoding="utf-8")
        )
    else:
        counts = {}

    total_records = 0
    extracted_quarters = 0
    cached_quarters = 0

    logger.info(
        "Starting historical extraction | Quarters: %s",
        len(reporting_dates)
    )

    with create_session() as session:

        for reporting_date in reporting_dates:

            date_key = reporting_date.isoformat()

            file_path = (
                RAW_DIR /
                f"financials_{reporting_date:%Y%m%d}.jsonl"
            )

            if file_path.exists() and date_key in counts:

                logger.info(
                    "Reading existing quarter: %s",
                    reporting_date
                )

                records = read_quarter(file_path)

                validate_records(
                    records=records,
                    expected_count=counts[date_key],
                    reporting_date=reporting_date
                )

                cached_quarters += 1

            else:

                records = extract_quarter(
                    session=session,
                    reporting_date=reporting_date
                )

                save_quarter(
                    records=records,
                    reporting_date=reporting_date
                )

                counts[date_key] = len(records)

                temp_counts = counts_path.with_suffix(".json.part")

                temp_counts.write_text(
                    json.dumps(counts, indent=4),
                    encoding="utf-8"
                )

                temp_counts.replace(counts_path)

                extracted_quarters += 1

            total_records += len(records)

    logger.info(
        "Historical extraction complete"
    )

    logger.info(
        "Total quarters: %s",
        len(reporting_dates)
    )

    logger.info(
        "Newly extracted quarters: %s",
        extracted_quarters
    )

    logger.info(
        "Previously cached quarters: %s",
        cached_quarters
    )

    logger.info(
        "Total financial records: %s",
        f"{total_records:,}"
    )


if __name__ == "__main__":
    main()