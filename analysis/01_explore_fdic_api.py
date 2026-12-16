import json
import pandas as pd
import requests


# FDIC BankFind Suite financials endpoint
BASE_URL = "https://api.fdic.gov/banks/financials"


fields = [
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

params = {
    "filters": "REPDTE:20251231",
    "fields": ",".join(fields),
    "limit": 100,
    "offset": 0,
    "format": "json"
}


# Submit the API request
response = requests.get(
    BASE_URL,
    params=params,
    timeout=30
)


# Inspect the HTTP response
print("Request URL:", response.url)
print("Status code:", response.status_code)
print("Content type:", response.headers.get("Content-Type"))


# Raise an exception for HTTP errors
response.raise_for_status()


# Convert the JSON response into Python objects
payload = response.json()


# Inspect the response structure
print("\nTop-level keys:")
print(payload.keys())


# Extract financial records from the nested response
records = [
    record["data"]
    for record in payload["data"]
]

# Convert records into a DataFrame
df = pd.DataFrame(records)
print("\n--- Sample records ---")
print(df.head().to_string(index=False))


print("\n--- Dataset dimensions ---")
print(f"Available records: {payload['meta']['total']:,}")
print(f"Retrieved records: {len(df):,}")
print(f"Columns: {len(df.columns)}")


print("\n--- Data types ---")
print(df.dtypes)


print("\n--- Missing values ---")
print(df.isna().sum())


print("\n--- Distinct values ---")
print(df.nunique())


print("\n--- Missing expected fields ---")
missing_fields = set(fields) - set(df.columns)
print(missing_fields)


print("\n--- Duplicate record IDs ---")
print(df["ID"].duplicated().sum())


print("\n--- Duplicate bank-quarter combinations ---")
print(
    df.duplicated(
        subset=["CERT", "REPDTE"]
    ).sum()
)


print("\n--- Reporting dates ---")
print(df["REPDTE"].unique())


print("\n--- Financial summary statistics ---")
financial_fields = [
    "ASSET",
    "DEP",
    "LNLSNET",
    "NETINC",
    "EQ",
    "ROA"
]

print(df[financial_fields].describe().T.to_string())

