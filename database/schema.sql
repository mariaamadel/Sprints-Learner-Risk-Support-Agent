-- ---------------------------------------------------------------------------
-- Sprints Learner Success Agent - relational schema
-- Engine: SQLite 3 (see docs/report for why). Written in portable ANSI style
-- so it moves to PostgreSQL with only the AUTOINCREMENT / TEXT types changed.
--
-- The starter dataset carries one flat row per learner. The schema below is
-- the normalised shape that row implies: a learner belongs to a cohort, a
-- cohort runs a track, a track has modules, a module has assessments, a
-- learner earns grades on those assessments, and a learner can raise support
-- tickets or write forum posts. Support tickets and forum posts are the
-- "interaction logs" the brief asks the query file to extract.
-- ---------------------------------------------------------------------------

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS ticket_entities;
DROP TABLE IF EXISTS support_tickets;
DROP TABLE IF EXISTS forum_posts;
DROP TABLE IF EXISTS grades;
DROP TABLE IF EXISTS assessments;
DROP TABLE IF EXISTS enrolments;
DROP TABLE IF EXISTS modules;
DROP TABLE IF EXISTS tracks;
DROP TABLE IF EXISTS cohorts;
DROP TABLE IF EXISTS learners;

-- A learner is a person, independent of the cohort they sit in.
CREATE TABLE learners (
    learner_id      TEXT PRIMARY KEY,
    display_city    TEXT NOT NULL,
    enrolled_on     DATE NOT NULL,
    status          TEXT NOT NULL CHECK (status IN ('active', 'completed', 'dropped')),
    churn_week      INTEGER,           -- NULL unless status = 'dropped'
    is_synthetic    INTEGER NOT NULL DEFAULT 1
);

-- A cohort is one delivery of a track in one city.
CREATE TABLE cohorts (
    cohort_id       TEXT PRIMARY KEY,
    city            TEXT NOT NULL,
    governorate     TEXT NOT NULL,
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    track_id        TEXT NOT NULL REFERENCES tracks (track_id)
);

CREATE TABLE tracks (
    track_id        TEXT PRIMARY KEY,
    track_name      TEXT NOT NULL,
    sprint_count    INTEGER NOT NULL
);

-- Curriculum modules. Names come from the vocabulary learners actually used
-- in the forum feed; see data/module_lexicon.json for provenance.
CREATE TABLE modules (
    module_id       INTEGER PRIMARY KEY,
    module_name     TEXT NOT NULL UNIQUE,
    sprint_no       INTEGER NOT NULL CHECK (sprint_no BETWEEN 1 AND 4),
    week_no         INTEGER NOT NULL CHECK (week_no BETWEEN 1 AND 5),
    first_taught_on DATE,
    modality        TEXT NOT NULL CHECK (modality IN ('session', 'workshop', 'module', 'lecture', 'week', 'topic'))
);

-- One row per learner sitting one cohort.
CREATE TABLE enrolments (
    enrolment_id    INTEGER PRIMARY KEY,
    learner_id      TEXT NOT NULL REFERENCES learners (learner_id),
    cohort_id       TEXT NOT NULL REFERENCES cohorts (cohort_id),
    joined_on       DATE NOT NULL,
    outcome         TEXT NOT NULL CHECK (outcome IN ('active', 'completed', 'dropped')),
    UNIQUE (learner_id, cohort_id)
);

-- Graded instruments. A quiz is attached to a week, the project closes the
-- track. module_id stays NULL on the weekly quizzes because the weekly quiz
-- covers every module taught that week, not one module.
CREATE TABLE assessments (
    assessment_id   INTEGER PRIMARY KEY,
    assessment_name TEXT NOT NULL,
    kind            TEXT NOT NULL CHECK (kind IN ('quiz', 'project')),
    week_no         INTEGER NOT NULL CHECK (week_no BETWEEN 1 AND 5),
    module_id       INTEGER REFERENCES modules (module_id),
    max_score       INTEGER NOT NULL DEFAULT 100,
    opens_on        DATE
);

CREATE TABLE grades (
    grade_id        INTEGER PRIMARY KEY,
    learner_id      TEXT NOT NULL REFERENCES learners (learner_id),
    assessment_id   INTEGER NOT NULL REFERENCES assessments (assessment_id),
    score           REAL CHECK (score IS NULL OR (score >= 0 AND score <= 100)),
    submitted_on    DATE,
    attempt_no      INTEGER NOT NULL DEFAULT 1,
    UNIQUE (learner_id, assessment_id, attempt_no)
);

-- The support desk. raw_text is the learner's own words; the sentiment and
-- priority columns are written by the agent, not by a human.
CREATE TABLE support_tickets (
    ticket_id           TEXT PRIMARY KEY,
    learner_id          TEXT NOT NULL REFERENCES learners (learner_id),
    module_id           INTEGER REFERENCES modules (module_id),
    channel             TEXT NOT NULL CHECK (channel IN ('forum', 'email', 'chat', 'phone')),
    opened_at           TIMESTAMP NOT NULL,
    closed_at           TIMESTAMP,
    raw_text            TEXT NOT NULL,
    sentiment_polarity  REAL,
    sentiment_subjectivity REAL,
    priority            TEXT CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
    routed_to           TEXT CHECK (routed_to IN ('self_serve', 'ta_queue', 'human_operator')),
    escalation_reason   TEXT,
    status              TEXT NOT NULL CHECK (status IN ('open', 'in_progress', 'closed'))
);

-- Named entities the NLP pipeline pulled out of a ticket body.
CREATE TABLE ticket_entities (
    entity_id       INTEGER PRIMARY KEY,
    ticket_id       TEXT NOT NULL REFERENCES support_tickets (ticket_id),
    entity_text     TEXT NOT NULL,
    entity_label    TEXT NOT NULL,
    start_char      INTEGER,
    end_char        INTEGER
);

-- The raw forum feed, kept separate from the ticket table so the feed can be
-- re-processed without touching operational ticket state.
CREATE TABLE forum_posts (
    post_id         INTEGER PRIMARY KEY,
    learner_id      TEXT NOT NULL REFERENCES learners (learner_id),
    posted_on       DATE,
    body            TEXT NOT NULL,
    mentioned_module TEXT
);

CREATE INDEX idx_grades_learner ON grades (learner_id);
CREATE INDEX idx_grades_assessment ON grades (assessment_id);
CREATE INDEX idx_tickets_learner ON support_tickets (learner_id);
CREATE INDEX idx_tickets_status ON support_tickets (status);
CREATE INDEX idx_tickets_opened ON support_tickets (opened_at);
CREATE INDEX idx_posts_learner ON forum_posts (learner_id);
CREATE INDEX idx_posts_module ON forum_posts (mentioned_module);
CREATE INDEX idx_enrolments_cohort ON enrolments (cohort_id);

-- Convenience view: one row per learner per week, which is what the modelling
-- notebooks and the risk snapshot query both want.
DROP VIEW IF EXISTS v_learner_week_scores;
CREATE VIEW v_learner_week_scores AS
SELECT
    g.learner_id,
    a.week_no,
    a.kind,
    g.score,
    g.submitted_on,
    CASE WHEN g.score IS NULL THEN 1 ELSE 0 END AS is_missing
FROM grades g
JOIN assessments a ON a.assessment_id = g.assessment_id;

-- Convenience view: the learner-level interaction log, used by the agent and
-- by the "historical interaction logs" query.
DROP VIEW IF EXISTS v_interaction_log;
CREATE VIEW v_interaction_log AS
SELECT
    t.learner_id,
    'ticket'   AS source,
    t.opened_at AS occurred_at,
    t.raw_text  AS body,
    m.module_name AS module_name,
    t.sentiment_polarity AS polarity,
    t.routed_to AS routed_to
FROM support_tickets t
LEFT JOIN modules m ON m.module_id = t.module_id
UNION ALL
SELECT
    p.learner_id,
    'forum'    AS source,
    CAST(p.posted_on AS TIMESTAMP) AS occurred_at,
    p.body      AS body,
    p.mentioned_module AS module_name,
    NULL        AS polarity,
    NULL        AS routed_to
FROM forum_posts p;
