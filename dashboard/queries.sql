-- name: headline
SELECT COUNT(DISTINCT agent) AS agents,
       SUM(converted = 'Yes') AS converted,
       SUM(converted IN ('Yes', 'No')) AS sales_chances
FROM calls;

-- name: mistakes_by_skill
SELECT skill,
       SUM(result = 'Missed') AS missed,
       SUM(result IN ('Good', 'Missed')) AS chances
FROM scores
GROUP BY skill
ORDER BY missed DESC;

-- name: fix_first
SELECT fix_first AS skill, COUNT(*) AS agents
FROM calls
WHERE fix_first IS NOT NULL
GROUP BY fix_first
ORDER BY agents DESC;

-- name: agents
SELECT c.agent, c.call_id, c.converted, c.fix_first, c.call_reason, c.outcome, c.summary, c.outcome_quote,
       c.outcome_quote_real, SUM(s.result = 'Missed') AS skills_missed
FROM calls c
JOIN scores s ON s.call_id = c.call_id
GROUP BY c.call_id
ORDER BY c.agent;

-- name: scores
SELECT agent, call_id, skill, result, reasoning, quote, quote_real, say_instead
FROM scores;

-- name: transcript
SELECT speaker, text
FROM transcripts
WHERE call_id = :call_id
ORDER BY line;
