## 1. The problem, and the shape of the answer

Sprints runs intensive bootcamps across Egypt. The AI Pioneers cohort pushed two existing processes past their limit at the same time.

The first is visibility. A learner who is drifting produces evidence in several places: a quiz score that slips, a week with no submission at all, a project score that never appears, a forum post that says they cannot keep up. No one looks at those together. A learner success officer sees a spreadsheet of grades, and by the time the pattern is obvious the learner has stopped attending.

The second is the support queue. Most incoming questions are about the curriculum, not about the learner's circumstances. Which module, which date, how many attempts, where the submission link is. Those questions have answers that already exist somewhere in the system. They arrive in the same queue as a message from a learner who has lost their laptop and is about to leave the programme, and they compete with it for attention.

The brief asks for one system that addresses both, drawing on all four sprints: a relational schema and SQL analysis, a supervised classifier, a sequence model, and an NLP pipeline that becomes the backbone of a retrieval augmented workflow.

The design follows the split the brief implies. Everything that can be computed offline is computed offline and stored: grades, features, risk scores, embeddings, the curriculum knowledge base. The request path stays thin. When a query arrives, the agent extracts entities, scores sentiment, retrieves curriculum context, composes an answer and makes a routing decision. That is why the latency figure is in milliseconds and not seconds.

## 2. Architecture

![System architecture. Each sprint contributes one block, and the agent request path only touches the four components on the right.](figures/architecture.png)

The request path has seven hops, and each one is a separate endpoint on a local HTTP service so the n8n workflow can call it as a node rather than reimplementing it. The workflow export in n8n_workflows/learner_success_agent.json mirrors the same order: webhook, normalise, extract entities and sentiment, retrieve, generate, route, escalate.

## 3. The relational schema

![Entity relationship diagram. Nine tables.](figures/erd.png)

The starter file is one flat row per learner. The schema is the normalised shape that row implies: a learner sits one or more enrolments, an enrolment belongs to a cohort, a cohort runs a track, a track has modules, a module has assessments, a learner earns grades, and a learner raises tickets and writes forum posts.

Two decisions are worth defending.

The weekly quiz is attached to a week, not to a module, because a week's quiz covers every module taught that week. Forcing a quiz onto a single module would have created a false one to one relation that the data does not support.

The support ticket table is populated by the agent's own routing decisions over the 2,000 real forum posts, not by invented ticket rows. A post becomes a ticket when the router says it needs a queue. Of the 2,000, 344 reached a human operator, 1,650 went to a teaching assistant queue and 6 were answered from the self serve knowledge base. That distribution is a real output of the pipeline and it is reproducible.

Fourteen documented queries are in database/setup_and_queries.sql, and their real output is in docs/sql_query_results.md. They cover the cohort snapshot, the national baseline, the drop-out timeline, an attrition curve by city and week, module pressure, desk load, the escalation queue, a per learner interaction log, week on week movement with a window function, a decline shortlist, escalation reasons by module, entity coverage, the engagement gap between leavers and stayers, and a city benchmark with a small sample flag.

<div class="pagebreak"></div>
