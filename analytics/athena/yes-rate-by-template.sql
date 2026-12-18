SELECT q.domain, q.template,
       count(*) AS resolved,
       round(avg(r.outcome), 3) AS yes_rate
FROM questions q
JOIN resolutions r USING (question_id)
GROUP BY q.domain, q.template
ORDER BY q.domain, q.template
