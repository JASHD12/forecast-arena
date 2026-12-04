SELECT forecaster_id, reason_code, count(*) AS skips
FROM skips
GROUP BY forecaster_id, reason_code
ORDER BY skips DESC, forecaster_id, reason_code
