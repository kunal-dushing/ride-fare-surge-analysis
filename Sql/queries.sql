-- Total rides
SELECT COUNT(*) AS total_rides
FROM rides;

-- Average surge by hour
SELECT hour, AVG(surge_multiplier) AS avg_surge
FROM rides
GROUP BY hour
ORDER BY hour;

-- Average fare by cab type
SELECT cab_type, AVG(price) AS avg_price
FROM rides
GROUP BY cab_type;

-- Top pickup locations by surge
SELECT source, AVG(surge_multiplier) AS avg_surge
FROM rides
GROUP BY source
ORDER BY avg_surge DESC
LIMIT 10;

-- Surge vs non-surge ride count
SELECT is_surge, COUNT(*) AS ride_count
FROM rides
GROUP BY is_surge;