-- ---------------------------------------------------------------------------
-- Sprints Learner Success Agent - SQL query file
--
-- The DDL lives in database/schema.sql and is applied by scripts/build_database.py,
-- which also seeds the tables from data/raw/sprints_learner_data.csv and the
-- agent's own routing decisions. This file is the analytical layer: every query
-- the agent, the notebooks and the report use, with the question it answers in
-- a comment above it.
--
-- Dialect: SQLite 3. Everything here also runs on PostgreSQL except Q11, which
-- uses GROUP_CONCAT (PostgreSQL spells it STRING_AGG).
--
-- Run them all with:  python3 scripts/run_sql_queries.py
-- or one at a time with: sqlite3 database/sprints.db < query.sql
-- ---------------------------------------------------------------------------

-- Q1. Cohort health at a glance.
-- How many learners per city, how many dropped, and how that compares with the
-- national rate. This is the first screen a learner success lead would open.
SELECT
    c.city,
    c.governorate,
    COUNT(*)                                                   AS learners,
    SUM(CASE WHEN e.outcome = 'dropped' THEN 1 ELSE 0 END)      AS dropped,
    ROUND(100.0 * SUM(CASE WHEN e.outcome = 'dropped' THEN 1 ELSE 0 END) / COUNT(*), 2) AS dropout_pct,
    ROUND(100.0 * AVG(CASE WHEN e.outcome = 'dropped' THEN 1.0 ELSE 0.0 END), 2) AS dropout_pct_avg
FROM enrolments e
JOIN cohorts c ON c.cohort_id = e.cohort_id
GROUP BY c.city, c.governorate
ORDER BY dropout_pct DESC;

-- Q2. National baseline, used as the denominator for the city comparison.
SELECT
    COUNT(*) AS learners,
    SUM(CASE WHEN outcome = 'dropped' THEN 1 ELSE 0 END) AS dropped,
    ROUND(100.0 * AVG(CASE WHEN outcome = 'dropped' THEN 1.0 ELSE 0.0 END), 2) AS dropout_pct
FROM enrolments;

-- Q3. Drop-out across the cohort timeline.
-- Which week of the five do learners actually leave in? churn_week is derived
-- from the last week a learner has a quiz score for.
SELECT
    churn_week,
    COUNT(*) AS learners,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM learners WHERE status = 'dropped'), 2) AS pct_of_all_dropouts
FROM learners
WHERE status = 'dropped' AND churn_week IS NOT NULL
GROUP BY churn_week
ORDER BY churn_week;

-- Q4. Attrition curve: how much of each city's intake is still engaged at week N.
WITH weeks(week_no) AS (VALUES (1), (2), (3), (4), (5)),
city_size AS (
    SELECT c.city, COUNT(*) AS intake
    FROM enrolments e JOIN cohorts c ON c.cohort_id = e.cohort_id
    GROUP BY c.city
)
SELECT
    cs.city,
    w.week_no,
    cs.intake,
    SUM(CASE WHEN g.score IS NOT NULL THEN 1 ELSE 0 END) AS sat_the_quiz,
    ROUND(100.0 * SUM(CASE WHEN g.score IS NOT NULL THEN 1 ELSE 0 END) / cs.intake, 2) AS engagement_pct
FROM city_size cs
JOIN cohorts c ON c.city = cs.city
JOIN enrolments e ON e.cohort_id = c.cohort_id
CROSS JOIN weeks w
JOIN assessments a ON a.week_no = w.week_no AND a.kind = 'quiz'
JOIN grades g ON g.learner_id = e.learner_id AND g.assessment_id = a.assessment_id
GROUP BY cs.city, w.week_no, cs.intake
ORDER BY cs.city, w.week_no;

-- Q5. Module difficulty ranking.
-- Average grade is not available per module (the weekly quiz spans the whole
-- week), so difficulty is read from the forum instead: how many posts each
-- module attracts and what share of them are negative.
SELECT
    m.module_id,
    m.module_name,
    m.sprint_no,
    m.week_no,
    COUNT(p.post_id) AS posts,
    ROUND(100.0 * COUNT(p.post_id) / (SELECT COUNT(*) FROM forum_posts), 2) AS pct_of_feed,
    SUM(CASE WHEN t.sentiment_polarity < -0.1 THEN 1 ELSE 0 END) AS negative_posts,
    ROUND(AVG(t.sentiment_polarity), 3) AS mean_polarity
FROM modules m
LEFT JOIN forum_posts p ON p.mentioned_module = m.module_name
LEFT JOIN support_tickets t ON t.learner_id = p.learner_id AND t.raw_text = p.body
GROUP BY m.module_id, m.module_name, m.sprint_no, m.week_no
ORDER BY posts DESC;

-- Q6. Support desk load by routing destination and priority.
SELECT
    routed_to,
    priority,
    COUNT(*) AS tickets,
    ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM support_tickets), 2) AS pct_of_desk
FROM support_tickets
GROUP BY routed_to, priority
ORDER BY tickets DESC;

-- Q7. The escalation queue: negative tickets that reached a human.
SELECT
    t.ticket_id,
    t.learner_id,
    l.display_city,
    m.module_name,
    t.priority,
    t.sentiment_polarity,
    t.escalation_reason,
    SUBSTR(t.raw_text, 1, 70) AS opening
FROM support_tickets t
JOIN learners l ON l.learner_id = t.learner_id
LEFT JOIN modules m ON m.module_id = t.module_id
WHERE t.routed_to = 'human_operator'
ORDER BY t.sentiment_polarity ASC
LIMIT 25;

-- Q8. The historical interaction log for one learner.
-- This is the query the agent calls when a ticket arrives and it needs to know
-- what else is going on with that person.
SELECT
    occurred_at,
    source,
    module_name,
    polarity,
    routed_to,
    SUBSTR(body, 1, 90) AS body_preview
FROM v_interaction_log
WHERE learner_id = 'LRN-1001'
ORDER BY occurred_at;

-- Q9. Week-on-week score movement with a window function.
-- Flags learners whose score fell in each of the last two weeks, which is the
-- pattern the LSTM is meant to catch before the project deadline.
WITH weekly AS (
    SELECT
        g.learner_id,
        a.week_no,
        g.score,
        LAG(g.score) OVER (PARTITION BY g.learner_id ORDER BY a.week_no) AS previous_score
    FROM grades g
    JOIN assessments a ON a.assessment_id = g.assessment_id
    WHERE a.kind = 'quiz'
)
SELECT
    learner_id,
    week_no,
    previous_score,
    score,
    ROUND(score - previous_score, 1) AS delta,
    CASE WHEN score < previous_score THEN 1 ELSE 0 END AS declined
FROM weekly
WHERE previous_score IS NOT NULL
ORDER BY learner_id, week_no
LIMIT 30;

-- Q10. Learners in decline, ranked. The operational shortlist.
WITH weekly AS (
    SELECT
        g.learner_id,
        a.week_no,
        g.score,
        LAG(g.score) OVER (PARTITION BY g.learner_id ORDER BY a.week_no) AS previous_score
    FROM grades g
    JOIN assessments a ON a.assessment_id = g.assessment_id
    WHERE a.kind = 'quiz'
),
declines AS (
    SELECT learner_id, SUM(CASE WHEN score < previous_score THEN 1 ELSE 0 END) AS decline_weeks,
           MIN(score) AS worst_score
    FROM weekly WHERE previous_score IS NOT NULL GROUP BY learner_id
)
SELECT
    d.learner_id,
    l.display_city,
    d.decline_weeks,
    d.worst_score,
    l.status,
    (SELECT COUNT(*) FROM support_tickets t WHERE t.learner_id = d.learner_id AND t.routed_to = 'human_operator') AS escalations
FROM declines d
JOIN learners l ON l.learner_id = d.learner_id
WHERE d.decline_weeks >= 3
ORDER BY d.decline_weeks DESC, d.worst_score ASC
LIMIT 25;

-- Q11. Which modules generate the escalation-worthy language.
-- Groups the phrases the router escalated on, so curriculum owners can see
-- which module to rewrite first.
SELECT
    COALESCE(m.module_name, 'unattributed') AS module_name,
    GROUP_CONCAT(DISTINCT t.escalation_reason) AS reasons,
    COUNT(*) AS escalated_tickets
FROM support_tickets t
LEFT JOIN modules m ON m.module_id = t.module_id
WHERE t.routed_to = 'human_operator'
GROUP BY COALESCE(m.module_name, 'unattributed')
ORDER BY escalated_tickets DESC;

-- Q12. Entity coverage from the NLP layer.
-- How many tickets carry a module and a date, which is the input the RAG
-- retrieval step needs to answer a question about a specific session.
SELECT
    COUNT(*) AS tickets,
    SUM(CASE WHEN has_module = 1 THEN 1 ELSE 0 END) AS with_module,
    SUM(CASE WHEN has_date = 1 THEN 1 ELSE 0 END) AS with_date,
    SUM(CASE WHEN has_module = 1 AND has_date = 1 THEN 1 ELSE 0 END) AS with_both
FROM (
    SELECT
        t.ticket_id,
        MAX(CASE WHEN e.entity_label = 'CURRICULUM_MODULE' THEN 1 ELSE 0 END) AS has_module,
        MAX(CASE WHEN e.entity_label = 'DATE' THEN 1 ELSE 0 END) AS has_date
    FROM support_tickets t
    LEFT JOIN ticket_entities e ON e.ticket_id = t.ticket_id
    GROUP BY t.ticket_id
);

-- Q13. Engagement gap between learners who left and learners who stayed.
SELECT
    l.status,
    COUNT(DISTINCT l.learner_id) AS learners,
    ROUND(AVG(CASE WHEN g.score IS NOT NULL THEN g.score END), 2) AS mean_score,
    ROUND(AVG(CASE WHEN g.score IS NULL THEN 1.0 ELSE 0.0 END) * 100, 2) AS pct_assessments_missed
FROM learners l
JOIN grades g ON g.learner_id = l.learner_id
JOIN assessments a ON a.assessment_id = g.assessment_id AND a.kind = 'quiz'
GROUP BY l.status;

-- Q14. City benchmark against the national rate, with a variance flag.
WITH national AS (
    SELECT AVG(CASE WHEN outcome = 'dropped' THEN 1.0 ELSE 0.0 END) AS rate FROM enrolments
),
by_city AS (
    SELECT c.city, c.governorate, COUNT(*) AS learners,
           AVG(CASE WHEN e.outcome = 'dropped' THEN 1.0 ELSE 0.0 END) AS rate
    FROM enrolments e JOIN cohorts c ON c.cohort_id = e.cohort_id
    GROUP BY c.city, c.governorate
)
SELECT
    b.city,
    b.governorate,
    b.learners,
    ROUND(100.0 * b.rate, 2) AS dropout_pct,
    ROUND(100.0 * (b.rate - n.rate), 2) AS gap_vs_national_pp,
    CASE
        WHEN b.learners < 60 THEN 'small sample'
        WHEN b.rate - n.rate > 0.05 THEN 'above national'
        WHEN n.rate - b.rate > 0.05 THEN 'below national'
        ELSE 'in line'
    END AS verdict
FROM by_city b CROSS JOIN national n
ORDER BY gap_vs_national_pp DESC;
