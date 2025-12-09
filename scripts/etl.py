import duckdb
import pandas as pd
import os
from pathlib import Path

# Setup paths
PROJECT_DIR = Path(__file__).parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"

# Create output directory if it doesn't exist
OUTPUT_DIR.mkdir(exist_ok=True)

# Connect to DuckDB (in-memory for processing)
conn = duckdb.connect(':memory:')

print("Starting ETL Pipeline...")
print("=" * 60)

# STEP 1: Load all parquet files
print("\n1. Loading source data...")
parquet_files = sorted(DATA_DIR.glob("yellow_tripdata_*.parquet"))
print(f"Found {len(parquet_files)} parquet files")

# Create a view that unions all parquet files
file_paths = [str(f) for f in parquet_files]
files_str = ",".join([f"'{f}'" for f in file_paths])

conn.execute(f"""
    CREATE VIEW raw_trips AS
    SELECT * FROM read_parquet([{files_str}])
""")

# Verify data loaded
row_count = conn.execute("SELECT COUNT(*) as count FROM raw_trips").fetchall()[0][0]
print(f"✓ Loaded {row_count:,} total trip records")

# STEP 2: Create DIM_VENDOR
print("\n2. Creating DIM_VENDOR...")
conn.execute("""
    CREATE TABLE dim_vendor AS
    SELECT DISTINCT
        VendorID as vendor_id,
        CASE 
            WHEN VendorID = 1 THEN 'Creative Mobile Technologies'
            WHEN VendorID = 2 THEN 'Lyft'
            ELSE 'Unknown'
        END as vendor_name
    FROM raw_trips
    ORDER BY VendorID
""")
vendor_count = conn.execute("SELECT COUNT(*) FROM dim_vendor").fetchall()[0][0]
print(f"✓ Created {vendor_count} vendor records")

# STEP 3: Create DIM_LOCATION
print("\n3. Creating DIM_LOCATION...")
conn.execute("""
    CREATE TABLE dim_location AS
    SELECT DISTINCT
        location_id,
        CAST(location_id AS VARCHAR) as zone_id,
        'Zone_' || CAST(location_id AS VARCHAR) as zone_name,
        CASE 
            WHEN location_id BETWEEN 1 AND 110 THEN 'Manhattan'
            WHEN location_id BETWEEN 111 AND 200 THEN 'Queens'
            WHEN location_id BETWEEN 201 AND 263 THEN 'Brooklyn'
            ELSE 'Other'
        END as borough
    FROM (
        SELECT DISTINCT PULocationID as location_id FROM raw_trips
        UNION
        SELECT DISTINCT DOLocationID FROM raw_trips
    )
    ORDER BY location_id
""")
location_count = conn.execute("SELECT COUNT(*) FROM dim_location").fetchall()[0][0]
print(f"✓ Created {location_count} location records")

# STEP 4: Create DIM_DATETIME
print("\n4. Creating DIM_DATETIME...")
conn.execute("""
    CREATE TABLE dim_datetime AS
    SELECT
        ROW_NUMBER() OVER (ORDER BY dt) as datetime_id,
        dt as datetime_value,
        CAST(dt AS DATE) as date_val,
        YEAR(dt) as year,
        MONTH(dt) as month,
        DAY(dt) as day,
        HOUR(dt) as hour,
        DAYOFWEEK(dt) - 1 as day_of_week
    FROM (
        SELECT DISTINCT tpep_pickup_datetime as dt FROM raw_trips
        UNION
        SELECT DISTINCT tpep_dropoff_datetime FROM raw_trips
    )
    ORDER BY dt
""")
datetime_count = conn.execute("SELECT COUNT(*) FROM dim_datetime").fetchall()[0][0]
print(f"✓ Created {datetime_count} datetime records")

# STEP 5: Create DIM_PAYMENT_TYPE
print("\n5. Creating DIM_PAYMENT_TYPE...")
conn.execute("""
    CREATE TABLE dim_payment_type AS
    SELECT
        payment_type_id,
        CASE
            WHEN payment_type_id = 1 THEN 'Credit Card'
            WHEN payment_type_id = 2 THEN 'Cash'
            WHEN payment_type_id = 3 THEN 'No Charge'
            WHEN payment_type_id = 4 THEN 'Dispute'
            WHEN payment_type_id = 5 THEN 'Unknown'
            ELSE 'Other'
        END as payment_type_name
    FROM (
        SELECT DISTINCT CAST(payment_type AS INTEGER) as payment_type_id FROM raw_trips
    )
    ORDER BY payment_type_id
""")
payment_count = conn.execute("SELECT COUNT(*) FROM dim_payment_type").fetchall()[0][0]
print(f"✓ Created {payment_count} payment type records")

# STEP 6: Create FACT_TRIPS
print("\n6. Creating FACT_TRIPS...")
conn.execute("""
    CREATE TABLE fact_trips AS
    SELECT
        ROW_NUMBER() OVER (ORDER BY rt.tpep_pickup_datetime) as trip_id,
        dv.vendor_id,
        dpick.datetime_id as pickup_datetime_id,
        ddrop.datetime_id as dropoff_datetime_id,
        dl_pu.location_id as pickup_location_id,
        dl_do.location_id as dropoff_location_id,
        dpt.payment_type_id,
        CAST(rt.passenger_count AS INTEGER) as passenger_count,
        rt.trip_distance,
        rt.fare_amount,
        rt.extra,
        rt.mta_tax,
        rt.tip_amount,
        rt.tolls_amount,
        rt.improvement_surcharge,
        rt.congestion_surcharge,
        COALESCE(rt.airport_fee, 0) as airport_fee,
        rt.total_amount
    FROM raw_trips rt
    LEFT JOIN dim_vendor dv ON rt.VendorID = dv.vendor_id
    LEFT JOIN dim_datetime dpick ON CAST(rt.tpep_pickup_datetime AS DATE) = dpick.date_val
        AND HOUR(rt.tpep_pickup_datetime) = dpick.hour
    LEFT JOIN dim_datetime ddrop ON CAST(rt.tpep_dropoff_datetime AS DATE) = ddrop.date_val
        AND HOUR(rt.tpep_dropoff_datetime) = ddrop.hour
    LEFT JOIN dim_location dl_pu ON rt.PULocationID = dl_pu.location_id
    LEFT JOIN dim_location dl_do ON rt.DOLocationID = dl_do.location_id
    LEFT JOIN dim_payment_type dpt ON CAST(rt.payment_type AS INTEGER) = dpt.payment_type_id
""")
fact_count = conn.execute("SELECT COUNT(*) FROM fact_trips").fetchall()[0][0]
print(f"✓ Created {fact_count:,} fact records")

# STEP 7: Export all tables to Parquet
print("\n7. Exporting tables to Parquet format...")

tables = ["dim_vendor", "dim_location", "dim_datetime", "dim_payment_type", "fact_trips"]
for table in tables:
    output_path = OUTPUT_DIR / f"{table}.parquet"
    conn.execute(f"COPY {table} TO '{output_path}' (FORMAT PARQUET)")
    table_count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchall()[0][0]
    print(f"✓ Exported {table}: {table_count:,} records → {output_path}")

print("\n" + "=" * 60)
print("✅ ETL Pipeline completed successfully!")
print(f"All tables exported to: {OUTPUT_DIR}")
