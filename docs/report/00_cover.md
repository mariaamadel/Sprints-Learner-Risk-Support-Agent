# Sprints AI-Powered Learner Success and Support Agent

<div class="lede">Model evaluation report</div>

<div class="meta">
Client: Sprints (sprints.ai), Tarek Mahmoud, Lead AI Researcher<br>
Engagement: two week capstone, graduation deliverable, item 16926<br>
Track: AI and Machine Learning, intermediate, Sprint 4 NLP and Generative AI<br>
Author: Mariam Adel<br>
Date: 29 December 2026
</div>

<div class="rule"></div>

## Summary

Two problems came in the brief. Learner success cannot see who is about to leave, and the support desk spends its day answering questions the curriculum already answers. This build addresses both, and the numbers below are from the real starter dataset, not from an estimate.

The risk classifier reaches an F1 of 0.960 for High Risk learners on a held out test split, against the 0.82 bar in the client deck. The figure that explains more than the score is the ablation behind it. With ordinary median imputation the same network gets 0.832, which is barely over the bar. Adding a flag per missed assessment takes it to 0.959. Missing quiz scores in this dataset are the drop-out signal itself, and the most obvious way to clean them throws that signal away.

The LSTM over the five week quiz history predicts the final project score with an R squared of 0.842 and a mean absolute error of 4.07 points. The agent answers a query and routes it in 12.4 milliseconds at the 95th percentile, measured over HTTP on 120 real forum questions, against a 3.5 second budget.

Three things did not work out as planned and are reported as they are. The n8n workflow could not be executed inside n8n because no n8n runtime or Docker daemon existed in the build environment. The generated answer step is a deterministic extractive stand-in, because no language model key was supplied. And there is no human labelled gold set for the entity extraction, so the NER figures are coverage rather than accuracy.

<div class="small">
Figures referenced in this report are in docs/figures/. Every number quoted here was produced by a script in this repository and can be regenerated with scripts/build_all.py.
</div>

<div class="pagebreak"></div>
