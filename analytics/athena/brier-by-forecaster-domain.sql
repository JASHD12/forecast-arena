SELECT q.domain, f.forecaster_id,
       count(*) AS n,
       round(avg(power(least(greatest(f.probability, 0.01), 0.99)
                       - r.outcome, 2)), 4) AS brier
FROM forecasts f
JOIN resolutions r USING (question_id)
JOIN questions q USING (question_id)
GROUP BY q.domain, f.forecaster_id
ORDER BY q.domain, brier, f.forecaster_id
