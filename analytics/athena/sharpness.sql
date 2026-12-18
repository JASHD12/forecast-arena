SELECT forecaster_id,
       count(*) AS forecasts,
       round(avg(abs(probability - 0.5)), 3) AS mean_distance_from_50,
       round(avg(probability), 3) AS mean_probability
FROM forecasts
GROUP BY forecaster_id
ORDER BY mean_distance_from_50 DESC, forecaster_id
