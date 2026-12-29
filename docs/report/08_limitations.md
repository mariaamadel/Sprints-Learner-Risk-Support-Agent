## 14. Limitations

These are the things I would want a reviewer to know before trusting any number in this report.

**The n8n workflow was not run inside n8n.** No runtime, no Docker, no starter repository. The export is structurally valid and the pipeline behind it is executed, but the workflow editor has not seen it.

**The dataset is synthetic.** The 0.960 F1 reflects a generated file with a clean relationship between engagement and the label. On a real LMS I would expect something in the 0.75 to 0.85 range, and the feature work would matter more than the architecture.

**There is no time based split.** The file has no date column, so the split is stratified on the target. That means the model has been evaluated on learners drawn from the same generation process, not on a later cohort. A real deployment would need a temporal holdout to catch drift.

**The project score regression is scored on survivors.** 414 of 2,000 learners have no project score and 87.7 percent of them dropped out. The R squared of 0.842 is measured on the 234 test learners who actually sat the project, which is the surviving cohort. For the population the model would face in production, that error is optimistic, and it is the one number in this report I would discount most.

**The NER figures are coverage, not accuracy.** No human labelled gold set exists. Section 10.1 explains what was checked and what was not.

**The generation step is not a language model.** It is extractive and deterministic, and it is labelled as such in every response.

**The retrieval corpus is derived, not official.** Eighteen documents built from the tables, because no syllabus was supplied.

**The lexicon is sixteen modules.** That is what the feed talks about, not necessarily the full curriculum. A module nobody complained about would not appear.

**Governorate comparisons have small samples.** Damanhur has 27 learners. The SQL query flags small samples rather than ranking them.

**The week a learner left is inferred.** Derived from the last week with a recorded score, so learners who left before sitting anything cannot be placed on the timeline.

## 15. What I would do next

Three things, in order of value.

**Get a temporal holdout and a real cohort.** Everything about the modelling improves once the evaluation is "does this predict next month's drop-outs" rather than "does this fit a synthetic file". That is the single change that would tell us whether the approach works.

**Put a model call behind the generation step.** The retrieval, the entity extraction and the routing are already in place. The generator is one function. With a key and a prompt that includes the retrieved passages, the answer quality moves from assembled to composed, and the escalation rate should fall.

**Resolve relative dates against the cohort calendar.** Eighteen of 400 posts gave a weekday or a bare day number and could not be resolved. The cohort schedule is in the database, so this is a lookup, not a modelling problem.

Beyond those, the piece that would make the biggest operational difference is not a model. It is writing the escalation queue back into whatever tool the learner success team already uses, so that the 344 tickets the router flagged arrive somewhere a human is actually looking.

<div class="pagebreak"></div>
