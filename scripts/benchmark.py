import duckdb
import time
from pathlib import Path

PROJECT_DIR = Path(__file__).parent.parent
DATA_DIR = PROJECT_DIR / "data"
OUTPUT_DIR = PROJECT_DIR / "output"

print("\n" + "=" * 70)
print("BENCHMARKING: Raw Parquet vs Star Schema Warehouse")
print("=" * 70)

# Queries with original column names for raw data
raw_queries = [
    """SELECT PULocationID, COUNT(*) as trip_count,
       ROUND(SUM(total_amount), 2) as total_revenue
       FROM raw_data GROUP BY PULocationID
       ORDER BY total_revenue DESC LIMIT 10""",
    
    """SELECT VendorID, COUNT(*) as trip_count,
       ROUND(SUM(total_amount), 2) as total_revenue
       FROM raw_data GROUP BY VendorID
       ORDER BY total_revenue DESC""",
    
    """SELECT payment_type, COUNT(*) as trip_count,
       ROUND(AVG(trip_distance), 2) as avg_distance
       FROM raw_data GROUP BY payment_type
       ORDER BY trip_count DESC"""
]

# Queries with warehouse column names
warehouse_queries = [
    """SELECT pickup_location_id, COUNT(*) as trip_count,
       ROUND(SUM(total_amount), 2) as total_revenue
       FROM fact_trips GROUP BY pickup_location_id
       ORDER BY total_revenue DESC LIMIT 10""",
    
    """SELECT vendor_id, COUNT(*) as trip_count,
       ROUND(SUM(total_amount), 2) as total_revenue
       FROM fact_trips GROUP BY vendor_id
       ORDER BY total_revenue DESC""",
    
    """SELECT payment_type_id, COUNT(*) as trip_count,
       ROUND(AVG(trip_distance), 2) as avg_distance
       FROM fact_trips GROUP BY payment_type_id
       ORDER BY trip_count DESC"""
]

# Test 1: Raw Parquet
print("\n📊 TEST 1: Raw Parquet Files")
print("-" * 70)
conn_raw = duckdb.connect(':memory:')
parquet_files = sorted(DATA_DIR.glob("yellow_tripdata_*.parquet"))
files_str = ",".join([f"'{str(f)}'" for f in parquet_files])
conn_raw.execute(f"CREATE VIEW raw_data AS SELECT * FROM read_parquet([{files_str}])")

raw_times = []
for i, q in enumerate(raw_queries, 1):
    start = time.time()
    result = conn_raw.execute(q).fetchall()
    elapsed = time.time() - start
    raw_times.append(elapsed)
    print(f"✓ Query {i}: {elapsed:.4f}s ({len(result)} rows)")

# Test 2: Warehouse
print("\n📊 TEST 2: Star Schema Warehouse (Parquet)")
print("-" * 70)
conn_wh = duckdb.connect(':memory:')
conn_wh.execute(f"CREATE TABLE fact_trips AS SELECT * FROM read_parquet('{OUTPUT_DIR}/fact_trips.parquet')")

warehouse_times = []
for i, q in enumerate(warehouse_queries, 1):
    start = time.time()
    result = conn_wh.execute(q).fetchall()
    elapsed = time.time() - start
    warehouse_times.append(elapsed)
    print(f"✓ Query {i}: {elapsed:.4f}s ({len(result)} rows)")

# Summary
print("\n" + "=" * 70)
print("PERFORMANCE COMPARISON")
print("=" * 70)
print(f"{'Query':<10} {'Raw (s)':<12} {'Warehouse (s)':<15} {'Speedup':<10}")
print("-" * 70)

for i, (r, w) in enumerate(zip(raw_times, warehouse_times), 1):
    speedup = r / w if w > 0 else 0
    print(f"Query {i:<4} {r:<12.4f} {w:<15.4f} {speedup:.2f}x")

total_raw = sum(raw_times)
total_warehouse = sum(warehouse_times)
print("-" * 70)
print(f"{'TOTAL':<10} {total_raw:<12.4f} {total_warehouse:<15.4f} {total_raw/total_warehouse:.2f}x")
print("=" * 70 + "\n")

