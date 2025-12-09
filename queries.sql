-- Query 1: Top 10 pickup locations by total revenue
SELECT 
    pickup_location_id,
    COUNT(*) as trip_count,
    ROUND(SUM(total_amount), 2) as total_revenue,
    ROUND(AVG(total_amount), 2) as avg_fare
FROM fact_trips
GROUP BY pickup_location_id
ORDER BY total_revenue DESC
LIMIT 10;

-- Query 2: Revenue comparison by vendor
SELECT 
    vendor_id,
    COUNT(*) as trip_count,
    ROUND(SUM(total_amount), 2) as total_revenue,
    ROUND(AVG(tip_amount), 2) as avg_tip
FROM fact_trips
GROUP BY vendor_id
ORDER BY total_revenue DESC;

-- Query 3: Payment type analysis
SELECT 
    payment_type_id,
    COUNT(*) as trip_count,
    ROUND(AVG(trip_distance), 2) as avg_distance,
    ROUND(SUM(fare_amount), 2) as total_fare,
    ROUND(AVG(fare_amount), 2) as avg_fare
FROM fact_trips
GROUP BY payment_type_id
ORDER BY trip_count DESC;
