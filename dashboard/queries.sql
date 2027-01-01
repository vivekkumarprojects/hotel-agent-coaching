-- name: headline
SELECT COUNT(DISTINCT agent) AS agents,
       SUM(converted = 'Yes') AS converted,
       SUM(converted IN ('Yes', 'No')) AS sales_chances
FROM calls;

-- name: gaps_by_skill
SELECT skill,
       SUM(result IN ('Missed', 'Partly')) AS gaps,
       SUM(result <> 'Not needed') AS chances
FROM scores
GROUP BY skill
ORDER BY 1.0 * gaps / MAX(chances, 1) DESC;

-- name: missed_actions
SELECT action, skill,
       SUM(done = 0) AS missed,
       COUNT(*) AS chances
FROM actions
GROUP BY skill, action
HAVING missed > 0
ORDER BY 1.0 * missed / chances DESC
LIMIT 7;

-- name: agents
SELECT c.agent, c.call_id, c.converted, c.fix_first, c.call_reason, c.outcome, c.summary,
       c.outcome_quote, c.outcome_quote_real,
       SUM(s.actions_done) AS done, SUM(s.actions_checked) AS checked
FROM calls c
JOIN scores s ON s.call_id = c.call_id
GROUP BY c.call_id
ORDER BY c.agent;

-- name: scores
SELECT agent, call_id, skill, result, customer_said
FROM scores;

-- name: actions
SELECT call_id, skill, action, done, agent_quote, example_line
FROM actions;

-- name: transcript
SELECT speaker, text
FROM transcripts
WHERE call_id = :call_id
ORDER BY line;
