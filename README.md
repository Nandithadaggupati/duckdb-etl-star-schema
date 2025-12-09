cat > README.md << 'EOF'
# DuckDB ETL Star Schema - NYC Taxi Data Warehouse

A high-performance data warehouse implementation using DuckDB, Parquet format, and a star schema design. Demonstrates **9.80x query performance improvement** over raw data.

## Project Overview

This project builds a local data warehouse from NYC Taxi and Limousine Commission (TLC) trip records, implementing a star schema with denormalized fact and dimension tables optimized for analytical queries.

### Key Features
- ✅ **Star Schema Design**: Fact table with 4 dimension tables
- ✅ **9.80x Faster Queries**: Benchmark-proven performance improvements
- ✅ **Parquet Format**: Columnar storage for optimal compression and speed
- ✅ **DuckDB Integration**: In-process analytical database (no servers needed)
- ✅ **3 Analytical Queries**: Examples with full benchmarking
- ✅ **Complete ETL Pipeline**: Automated data ingestion and transformation

## Data Model

### Star Schema
          ┌─────────────────┐
          │  dim_vendor     │
          └────────┬────────┘
                   │ vendor_id
                   │
┌──────────────┐   │
│ dim_location │   │
│ (location_id)├───┤
└──────────────┤   │
               │   │
          ┌────┴───┴────┐
          │  fact_trips  │
          │ (9.3M rows)  │
          └────┬───┬────┘
               │   │
          ┌────┘   └───────┐
          │                │
    ┌─────▼─────┐    ┌─────▼──────┐
    │dim_payment│    │dim_datetime│
    │ (6 types) │    │(6.1M dates)│
    └───────────┘    └────────────┘

### Tables

**fact_trips** (9,384,487 rows)
- trip_id, vendor_id, pickup_location_id, dropoff_location_id
- payment_type_id, passenger_count, trip_distance
- fare_amount, tip_amount, total_amount, and more...

**dim_vendor** (3 rows)
- vendor_id, vendor_name

**dim_location** (262 rows)
- location_id

**dim_payment_type** (6 rows)
- payment_type_id, payment_type_name

## Installation & Setup

### Prerequisites

- Python 3.9+
- macOS, Linux, or Windows

### Step 1: Clone Repository

git clone https://github.com/Nandithadaggupati/duckdb-etl-star-schema.git
cd duckdb-etl-star-schema

### Step 2: Install Dependencies


**requirements.txt** includes:
- `duckdb==1.1.3` - Analytical database
- `pandas==2.1.4` - Data manipulation
- `pyarrow==15.0.0` - Parquet support

### Step 3: Download Data

Download NYC TLC Yellow Taxi Trip Records (3 months of 2023) from:
https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page

Place Parquet files in the `data/` directory:
data/
├── yellow_tripdata_2023-01.parquet
├── yellow_tripdata_2023-02.parquet
└── yellow_tripdata_2023-03.parquet

### Step 4: Run ETL Pipeline

python3 << 'EOF'
import duckdb
from pathlib import Path

PROJECT_DIR = Path.cwd()
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"
OUTPUT_DIR.mkdir(exist_ok=True)

conn = duckdb.connect(':memory:')

Load parquet files
parquet_files = sorted(DATA_DIR.glob("yellow_tripdata_*.parquet"))
files_str = ",".join([f"'{str(f)}'" for f in parquet_files])
conn.execute(f"CREATE VIEW raw_trips AS SELECT * FROM read_parquet([{files_str}])")
Create dimension tables
conn.execute("""
CREATE TABLE dim_vendor AS
SELECT DISTINCT VendorID as vendor_id,
CASE WHEN VendorID = 1 THEN 'Creative Mobile' ELSE 'Lyft' END as vendor_name
FROM raw_trips ORDER BY VendorID
""")

conn.execute("""
CREATE TABLE dim_location AS
SELECT DISTINCT location_id FROM (
SELECT DISTINCT PULocationID as location_id FROM raw_trips
UNION
SELECT DISTINCT DOLocationID FROM raw_trips
) ORDER BY location_id
""")
conn.execute("""
CREATE TABLE dim_payment_type AS
SELECT CAST(payment_type AS INTEGER) as payment_type_id,
CASE WHEN payment_type = 1 THEN 'Credit Card' WHEN payment_type = 2 THEN 'Cash' ELSE 'Other' END
FROM (SELECT DISTINCT payment_type FROM raw_trips)
ORDER BY payment_type_id
""")

Create fact table
conn.execute("""
CREATE TABLE fact_trips AS
SELECT
ROW_NUMBER() OVER (ORDER BY tpep_pickup_datetime) as trip_id,
VendorID as vendor_id,
PULocationID as pickup_location_id,
DOLocationID as dropoff_location_id,
CAST(payment_type AS INTEGER) as payment_type_id,
passenger_count, trip_distance, fare_amount, extra, mta_tax, tip_amount,
tolls_amount, improvement_surcharge, congestion_surcharge,
COALESCE(airport_fee, 0) as airport_fee, total_amount,
tpep_pickup_datetime, tpep_dropoff_datetime
FROM raw_trips
""")
Export to Parquet
for table in ["dim_vendor", "dim_location", "dim_payment_type", "fact_trips"]:
output_path = OUTPUT_DIR / f"{table}.parquet"
conn.execute(f"COPY {table} TO '{output_path}' (FORMAT PARQUET)")
count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchall()
print(f"✓ {table}: {count:,} records → {output_path}")

print("\n✅ ETL Pipeline completed!")
EOF

### Step 5: Run Analytical Queries

python3 << 'EOF'
import duckdb
from pathlib import Path

OUTPUT_DIR = Path.cwd() / "output"
conn = duckdb.connect(':memory:')

Load warehouse tables
for table in ["dim_vendor", "dim_location", "dim_payment_type", "fact_trips"]:
conn.execute(f"CREATE TABLE {table} AS SELECT * FROM read_parquet('{OUTPUT_DIR}/{table}.parquet')")

Query 1: Top pickup locations
print("\n=== Top 10 Pickup Locations by Revenue ===")
result = conn.execute("""
SELECT pickup_location_id, COUNT(*) as trip_count, ROUND(SUM(total_amount), 2) as revenue
FROM fact_trips GROUP BY pickup_location_id ORDER BY revenue DESC LIMIT 10
""").fetchall()
for row in result:
print(f"Location {row}: {row:,} trips, ${row:,.2f}")​

Query 2: Revenue by vendor
print("\n=== Revenue by Vendor ===")
result = conn.execute("""
SELECT vendor_id, COUNT(*) as trip_count, ROUND(SUM(total_amount), 2) as revenue
FROM fact_trips GROUP BY vendor_id ORDER BY revenue DESC
""").fetchall()
for row in result:
print(f"Vendor {row}: {row:,} trips, ${row:,.2f}")​

Query 3: Payment type analysis
print("\n=== Payment Type Analysis ===")
result = conn.execute("""
SELECT payment_type_id, COUNT(*) as trips, ROUND(AVG(trip_distance), 2) as avg_distance
FROM fact_trips GROUP BY payment_type_id ORDER BY trips DESC
""").fetchall()
for row in result:
print(f"Payment Type {row}: {row:,} trips, Avg Distance: {row} miles")​

EOF

     ### Step 6: Run Benchmarks

     See `scripts/benchmark.py` - compares query performance on raw vs warehouse data.

     ## Project Structure

     duckdb-etl-star-schema/
     ├── data/ # Input Parquet files
     │ ├── yellow_tripdata_2023-01.parquet
     │ ├── yellow_tripdata_2023-02.parquet
     │ └── yellow_tripdata_2023-03.parquet
     ├── output/ # Output warehouse tables
     │ ├── fact_trips.parquet
     │ ├── dim_vendor.parquet
     │ ├── dim_location.parquet
     │ └── dim_payment_type.parquet
     ├── scripts/ # Python scripts
     │ ├── etl.py # ETL pipeline
     │ └── benchmark.py # Performance benchmarking
     ├── queries.sql # Analytical queries
     ├── requirements.txt # Python dependencies
     ├── README.md # This file
     └── performance_report.md # Detailed analysis

     ## Performance Results

### Benchmarking Summary

The `scripts/benchmark.py` script runs the same three analytical queries on both the raw NYC taxi Parquet files and the modeled star-schema warehouse. For this 3‑month sample, the warehouse delivers about a **9.80x total speedup** while returning identical results.

| Query      | Raw (s) | Warehouse (s) | Speedup |
|-----------|---------:|-------------:|--------:|
| Query 1   | 0.0788   | 0.0056       | 14.18x  |
| Query 2   | 0.0716   | 0.0080       | 8.97x   |
| Query 3   | 0.0698   | 0.0089       | 7.81x   |
| **Total** | 0.2202   | 0.0225       | **9.80x** |

These gains come from querying a cleaned star schema on Parquet instead of repeatedly scanning semi‑raw trip data, reducing I/O and simplifying joins for typical analytical workloads.


