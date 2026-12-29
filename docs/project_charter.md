# Project charter

**Project** Sprints AI-Powered Learner Success and Support Agent
**Client** Sprints (sprints.ai), Tarek Mahmoud, Lead AI Researcher
**Engagement** two week capstone, graduation deliverable
**Author** Mariam Adel

## Problem

Sprints has thousands of learners across Egyptian bootcamps. The AI Pioneers cohort broke two
things at once. Learner success cannot see who is about to leave, because the evidence is scattered
across weekly quizzes, a project score and forum posts. And the support desk spends its day on
questions the curriculum already answers, which pushes the genuinely urgent tickets to the back.

## Scope

In: a relational schema for learners, modules, grades and tickets; a cleaning and imputation pass
over the starter dataset; governorate and timeline drop-out analysis; a supervised risk classifier;
an LSTM over the five week quiz history; NER over forum feedback; Word2Vec and FastText on the
curriculum corpus; an n8n workflow that receives a query, retrieves curriculum context, scores
sentiment and routes the result.

Out: authentication, a production LMS integration, a real language model call, and anything
requiring a syllabus document that the client did not supply.

## Success criteria

1. High Risk F1 of at least 0.82 on held out data, with false negatives weighted heavily.
2. n8n request to routing under 3.5 seconds.
3. Modular Python: database, models and NLP preprocessing in separate modules.
4. A report that explains the LSTM hidden state and the latent space, not just the scores.

## Risks and how they were handled

| Risk | Handling |
|---|---|
| Missing quiz scores are informative | Keep missingness as features; the ablation in notebook 02 measures the cost of not doing so |
| No date column, so no time split | Stratified split, stated in the report as a limitation |
| No labelled gold set for NER | Silver standard plus a manual read of a sample, both reported |
| No LLM key | Deterministic extractive stand-in, labelled in every response |
| Starter repository missing | Built from scratch, recorded in the changelog |

## Assumptions

- One cohort per city, all starting 5 October 2026, because the flat file has no cohort column.
- A learner who left did so at the first week after their last graded quiz.
- Module to sprint mapping follows the Scope of Work tags in the brief.
