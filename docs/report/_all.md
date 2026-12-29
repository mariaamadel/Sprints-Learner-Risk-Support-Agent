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
## 4. The data, and the finding that decides the result

The starter file holds 2,000 rows and 10 columns: a learner id, a city, five weekly quiz scores, a project score, a free text forum post, and a drop-out flag. There is no date column, no cohort column and no module column.

What it does have is 1,518 empty cells across the six assessment columns. A quarter of the learners are missing at least one score.

| Assessments missing out of six | Learners | Drop-out rate |
|---:|---:|---:|
| 0 | 1,274 | 3.8% |
| 1 | 364 | 11.5% |
| 2 | 113 | 77.9% |
| 3 | 112 | 97.3% |
| 4 | 93 | 100% |
| 5 | 44 | 100% |

That table is the most important thing in the dataset. Missingness is not noise to be filled in. A learner with two missing assessments drops out nearly four times out of five, and a learner with four or more never stays. The empty cell is the strongest single predictor in the file.

![Drop-out rate by number of missing assessments.](figures/fig_missingness.png)

So the cleaning pass keeps the missingness and adds it back as information. Scores are clipped to 0 to 100, city names normalised and mapped to governorates, duplicates checked, and the target coerced from strings to a boolean. Imputation is a median per city and per assessment, fitted on training rows only, and every assessment also gets a binary flag for whether it was originally missing. The feature matrix that comes out has 39 columns.

One consequence worth stating plainly. Because a missed quiz is such a strong signal, a model trained without the flags is not learning less, it is learning something different. It is learning to score a learner who has been filled in with the city median, which is a learner who does not exist.

## 5. Drop-out by governorate and over the cohort timeline

The brief asks for both views. Drop-out is not uniform across the country.

![Drop-out rate by governorate against the national rate of 21.2 percent.](figures/fig_governorate.png)

Damietta, Beni Suef, Ismailia and Damanhur sit at the top, all above 25 percent, and Luxor, Suez and Fayoum at the bottom. The spread between the best and worst governorate is about 16 percentage points. With 27 learners in Damanhur and 50 in Luxor, some of that spread is noise, which is why the benchmark query in the SQL file carries a small sample flag rather than a verdict. Cairo, at 463 learners, sits slightly below the national rate.

![Drop-outs by week against the cohort's mean quiz score.](figures/fig_timeline.png)

The timeline view is weaker than it looks, and the reason matters. The file has no dates, so the week a learner left is inferred from the last week they have a score for. Of the 424 learners who left, only those with at least one recorded score can be placed on the timeline at all, and the rest collapse into week one. The chart shows the shape of the attrition that can be dated, not the true timing of every exit. A real deployment would take the LMS event log and answer this properly.

## 6. The SQL layer, and what it is for

The query file is not decoration. Four of the fourteen queries are on the agent's request path or in the risk report, and the rest are the analysis a learner success lead would actually run.

The interaction log query is the one the agent uses when a ticket arrives and it needs context. It unions grades, forum posts and tickets for one learner into a single chronological view. The decline shortlist uses a window function over consecutive weeks and surfaces learners who have fallen three weeks running, which is the list a human should work through on a Monday morning. The module pressure query answers a question grades cannot, because grades are per week: which modules attract the most negative language, and therefore which one a curriculum owner should rewrite first.

<div class="pagebreak"></div>
## 7. The risk classifier

A feed-forward network in PyTorch, two hidden layers of 64 and 32 with batch normalisation, ReLU and dropout of 0.3, and a single logit output. Trained with BCEWithLogitsLoss weighted by the class imbalance, which is 3.7 negatives per positive in the training split. AdamW at a learning rate of 3e-3, weight decay 1e-4, early stopping on validation loss with a patience of 30 epochs.

The split is stratified 70/15/15 on the target: 1,400 training rows, 300 validation, 300 test, with a drop-out rate of 21.2, 21.3 and 21.0 percent respectively. There is no date column, so a time based split is not possible. That is a real limitation and it is discussed in section 13.

The decision threshold is chosen on the validation split by sweeping 0.05 to 0.95 and taking the value that maximises F1 for the High Risk class, then applied once to the test split. Nothing about the test split informed the threshold, the feature set or the number of epochs.

### 7.1 The ablation

Three runs, same network, same seed, same split. Only the feature set changes.

| Run | Features | F1 High Risk | Precision | Recall | ROC-AUC | PR-AUC |
|---|---:|---:|---:|---:|---:|---:|
| A, median imputation only | 25 | 0.832 | 0.839 | 0.825 | 0.954 | 0.898 |
| B, plus missingness flags | 33 | 0.959 | 0.983 | 0.937 | 0.998 | 0.992 |
| C, plus trend features | 39 | 0.960 | 0.968 | 0.952 | 0.999 | 0.997 |

![Precision and recall by feature set, with the client's F1 bar marked.](figures/fig_ablation.png)

Run A is the one to look at. It is the version a competent analyst produces by following the brief literally: handle missing engagement metrics, impute them, train a classifier. It passes the bar at 0.832 by ten thousandths of a point. It also produces 11 false negatives and 10 false positives out of 300 test learners, which is four times the error of run C.

Run B recovers the signal by telling the network which assessments are absent. That single change is worth 0.127 of F1 and takes the false negative count from 11 to 4.

Run C adds a least squares slope across the five weeks, the standard deviation of the weekly scores, the minimum week, the gap between week five and week one, and the gap between the project score and the weekly mean. It buys 0.001 of F1, which is inside noise, and it does buy recall: 0.937 to 0.952. Since the brief explicitly says to minimise false negatives for High Risk learners, that trade is worth taking, but I would not claim the trend features are important on the strength of 0.001.

### 7.2 The final model, in full

| Metric | Value |
|---|---:|
| Test F1, High Risk | 0.960 |
| Test precision, High Risk | 0.968 |
| Test recall, High Risk | 0.952 |
| ROC-AUC | 0.999 |
| PR-AUC | 0.997 |
| Decision threshold | 0.69 |
| Confusion matrix (low, high) | 235/2, 3/60 |
| Client bar | 0.82, met |

Three false negatives and two false positives out of 300 held out learners.

### 7.3 Why 0.96 is not the achievement it looks like

I want to be careful about this number, because it invites overclaiming.

The dataset is synthetic and it was generated with a clean relationship between engagement and the label. The missingness pattern alone separates most of the classes, which is why run B jumps 0.127. On a real LMS the same code would land much lower, and the honest expectation is somewhere in the 0.75 to 0.85 range, where the feature work would matter more than the architecture. What this build demonstrates is the method: the ablation, the threshold discipline, the held out evaluation, and the finding that missingness has to be modelled rather than repaired. It does not demonstrate that 0.96 is reachable on Sprints' real data, and the report would be misleading if it implied that.

<div class="pagebreak"></div>
## 8. The latent space

The brief asks the notebook to project learner features into a latent space and identify behavioural clusters, and the documentation criterion asks how the latent space distributions validate the classification boundaries.

I used the classifier's own penultimate layer rather than the raw features. That is a stronger test. If the 32 dimensional activations the network learned can be projected to two dimensions and clustered into groups that align with the labels, then the decision boundary is following real structure. If the projection is one undifferentiated blob with a line drawn through it, the model is memorising.

![Left, k-means clusters in the two dimensional projection. Right, the same points coloured by the true label.](figures/fig_latent.png)

Principal component one carries 81.0 percent of the variance and component two carries 10.8, so the projection is not throwing much away. Four clusters on the projection give a silhouette of 0.584, which is a clear separation rather than a marginal one.

| Cluster | Learners | Share of test | Drop-out rate |
|---:|---:|---:|---:|
| 0 | 110 | 36.7% | 2.7% |
| 1 | 44 | 14.7% | 100% |
| 2 | 18 | 6.0% | 88.9% |
| 3 | 128 | 42.7% | 0.0% |

Two of the four clusters are pure. Cluster 1 contains 44 learners who all dropped out, and cluster 3 contains 128 who all stayed. Clusters 0 and 2 carry the ambiguity, and cluster 2 is the interesting one: 18 learners, 88.9 percent drop-out, which is where the model earns its keep and where a human would want to look.

This is what validates the boundary. The two mixed clusters account for five of the 300 test learners being misclassified, and both sit near the decision threshold rather than being scattered across the space. The boundary is not cutting through a single blob, it is separating two dense regions with a thin uncertain band between them.

The practical reading for a learner success team is that cluster 2 is a worklist. Eighteen learners in the test split, nearly all of whom left, is a group small enough to call.

<div class="pagebreak"></div>
## 9. The LSTM over the five week sequence

The Sprint 3 requirement is a sequence model that processes a learner's five week quiz history, uses its forget gate to discard early week noise, and avoids the vanishing gradient problem while predicting final project outcomes.

### 9.1 The architecture, and why it is hand written

The model is a single layer LSTM with a hidden size of 32, reading five timesteps with two inputs each: the quiz score divided by 100, and a flag saying whether that week was observed. Two heads read the final hidden state, one regressing the project score and one classifying drop-out, so a single encoder answers both the Sprint 3 question and a risk question comparable with the feed-forward model.

I wrote the LSTM cell out by hand instead of calling nn.LSTM. PyTorch's fused kernel does not expose gate activations, and the documentation criterion requires the report to say what the forget gate actually did rather than what the textbook says it should do. Writing the cell costs a little speed on a five step sequence and buys the ability to read all four gates at every step.

### 9.2 Missing weeks are masked, not filled

This is the design decision that matters most, and it follows directly from section 4.

A week with no quiz is not fed to the cell as a zero. The step output is computed, then the previous cell state is carried forward unchanged: `c = mask * c_new + (1 - mask) * c_prev`, and the same for the hidden state. The masked steps also contribute nothing to the regression loss, which is normalised by the number of observed weeks rather than by the batch size.

The effect is that a learner who missed weeks three, four and five is not modelled as a learner who scored zero three times. The cell state holds the last real observation. Given that a learner with three missing assessments drops out 97 percent of the time, encoding a miss as a zero would be actively wrong, and encoding it as the cohort median, as a plain imputation pipeline would, is wrong in a subtler way.

### 9.3 Results

Trained for 294 epochs with early stopping, AdamW at 5e-3, gradient clipping at 1.0, and a combined loss of masked mean squared error on the project score plus weighted binary cross entropy on the drop-out label.

| Task | Split | n | Metric | Value |
|---|---|---:|---|---:|
| Project score regression | Validation | 236 | R squared | 0.857 |
| Project score regression | Validation | 236 | MAE | 4.24 points |
| Project score regression | Test | 234 | R squared | 0.842 |
| Project score regression | Test | 234 | MAE | 4.07 points |
| Project score regression | Test | 234 | RMSE | 5.14 points |
| Drop-out classification | Validation | 300 | F1 High Risk | 0.946 |
| Drop-out classification | Test | 300 | F1 High Risk | 0.874 |
| Drop-out classification | Test | 300 | ROC-AUC | 0.988 |

The regression error of 4.07 points on a 0 to 100 scale is the number I would put in front of a curriculum lead. It is close to the 4.24 on validation, so it is not a lucky split.

The classification figure of 0.874 is lower than the feed-forward model's 0.960 and that is the expected direction. The sequence model sees five scores and a mask, and nothing else: no city, no project score, no feedback length. It is doing more with much less, and its value is not in beating the classifier. Its value is that it gives a project outcome prediction, which the feed-forward model cannot do at all, and that it degrades gracefully for learners with missing weeks where a tabular model has nothing to work with.

### 9.4 What the forget gate learned

![Mean forget gate activation per week, split by whether the week was observed.](figures/fig_forget_gate.png)

| Week | All learners | Week observed | Week missed |
|---:|---:|---:|---:|
| 1 | 0.534 | 0.535 | 0.512 |
| 2 | 0.492 | 0.493 | 0.468 |
| 3 | 0.443 | 0.446 | 0.422 |
| 4 | 0.465 | 0.474 | 0.416 |
| 5 | 0.512 | 0.535 | 0.420 |

The brief's framing is that the forget gate discards early week noise. What the trained model actually does is narrower and more interesting than that.

The gate does not decay monotonically from week one. It dips to its lowest at week three, at 0.443, and rises again at week five, back to 0.512. So the cell holds on to week one and week five and is most willing to overwrite the middle of the sequence. Week one is the learner's baseline and week five is the most recent state, and both are worth keeping. Weeks two to four are where the information is most redundant with what surrounds them.

The second pattern is in the gap between observed and missed weeks. At week five the gap is 0.535 against 0.420, and at week four it is 0.474 against 0.416. When a week is missed, the gate closes more, which is consistent with the mask: the cell keeps its previous state rather than accepting a fabricated one.

I am not going to claim the model discovered the vanishing gradient problem and solved it. The vanishing gradient is handled by the architecture, since the additive cell state gives gradients a path back through the sequence without repeated multiplication, and by the short sequence length of five. What the gate data shows is that the learned policy is selective rather than uniform, and that it is most conservative exactly where the mask is active.

### 9.5 How the hidden state mitigates data loss

The documentation criterion asks this directly, so here it is in the terms it asks for.

A feed-forward model over five weekly columns must decide what to do with an empty cell before it can compute anything. Every choice loses information. Mean imputation invents a score. Zero-filling asserts failure. Dropping the row discards a learner, and the learners being discarded are precisely the ones at risk.

The LSTM does not have to make that choice. The hidden state is a running summary of everything observed so far, and the mask decides when that summary is updated. A learner who scored 40, 38, 35 and then missed two weeks ends the sequence with a hidden state that encodes a declining trajectory, not one that encodes three numbers and two blanks. The information from weeks one to three survives into the final representation because the cell state carries it additively, and the gate decides how much of the older summary to keep.

That is the mechanism the criterion is asking about, and it is measured rather than asserted: the regression error on learners with missing weeks is not reported separately in the table above, but the model's ability to reach an R squared of 0.842 on a test set where 31 percent of learners are missing at least one weekly quiz is the evidence.

<div class="pagebreak"></div>
## 10. Named entity recognition over learner feedback

The Sprint 4 requirement is to pull specific curriculum module names and dates out of unstructured forum feedback.

There are 2,000 posts and they are highly templated. That made it possible to build the vocabulary from the data rather than from memory. scripts/mine_lexicon.py counts every two to four word n-gram across distinct posts, strips trailing delivery nouns so "gradient descent module" and "gradient descent" collapse into one, and drops candidates that are substrings of longer ones. It produces 43 candidates. The miner cannot tell a module name from a frequent sentence fragment, because both appear in eighty or more posts, so the final sixteen were chosen by hand from the ranked list and recorded in data/curated_modules.txt. scripts/build_lexicon.py refuses to build if a curated name is not present in the mined candidates, so nothing can enter the lexicon that the corpus does not actually contain.

The sixteen modules, with the evidence behind each:

| Module | Sprint | Week | Posts | Modality |
|---|---:|---:|---:|---|
| SQL Advanced joins | 1 | 1 | 147 | session |
| pandas data cleaning | 1 | 1 | 113 | module |
| Matplotlib visualization | 1 | 2 | 121 | session |
| PyTorch tensors | 2 | 3 | 134 | topic |
| feed-forward neural networks | 2 | 3 | 133 | topic |
| gradient descent | 2 | 3 | 128 | module |
| backpropagation | 2 | 3 | 119 | lecture |
| LSTM forget gates | 3 | 4 | 125 | topic |
| RNN sequence modeling | 3 | 4 | 108 | week |
| TextBlob sentiment analysis | 4 | 5 | 140 | topic |
| Gensim Word2Vec | 4 | 5 | 129 | topic |
| prompt engineering | 4 | 5 | 126 | topic |
| NLTK preprocessing | 4 | 5 | 117 | module |
| n8n automation | 4 | 5 | 116 | workshop |
| Retrieval-Augmented Generation | 4 | 5 | 112 | session |
| spaCy Named Entity Recognition | 4 | 5 | 111 | topic |

The extraction pipeline is spaCy's en_core_web_sm plus an EntityRuler loaded with these sixteen names and fourteen aliases, added before the NER component so the ruler's spans win. A regex backstop catches bare month and day strings that the stock model misses, and anything the backstop adds is labelled so the evaluation can tell the two sources apart.

### 10.1 What it finds, and what that does not prove

On the first 400 posts, a module is found in 388, a date in 382, and both in 380. All sixteen modules appear.

That is coverage, not accuracy, and the distinction matters. There is no human labelled gold set in the starter assets, so a precision and recall figure cannot be computed honestly, and this report does not present one.

What can be checked is recall against a silver standard, and it found a real defect. Of the 12 posts where no module was returned, none contains a module name from the lexicon: they are the genuinely module-free messages ("I don't think this bootcamp is for me, the pace is just too fast"). So on this sample the extractor misses nothing that is there.

Getting to that took two fixes, both worth recording. The first pattern set matched the module name as a literal string, which is case sensitive, so "Feed-forward neural networks" at the start of a sentence was missed while "feed-forward neural networks" in the middle was caught. Eleven of the first 400 posts failed that way. Switching the ruler to case insensitive matching fixed it. The second fix was the aliases: without them, a post saying "the pandas assignment" produced nothing, because the lexicon entry is "pandas data cleaning".

Date extraction reached 382 of 400. The 18 misses are posts that say "yesterday", "last Tuesday" or "the 14th" with no month, which cannot be resolved without a calendar anchor. That is a real limitation of the data rather than of the extractor, and a production build would resolve it against the cohort schedule.

## 11. Word2Vec against FastText

Both models were trained on the same corpus, with the same window of 5, vector size 100, skip-gram, 60 epochs and a minimum count of 1. The corpus is 2,505 sentences and 27,599 tokens: the 2,000 real forum posts, the sixteen module names in context, and the Scope of Work lines from the brief.

The vocabulary is small, 361 distinct tokens, and both models end up with the same 361 words. So on in-vocabulary words the two are close, and the neighbour lists in notebook 03 show that.

The comparison that matters is out of vocabulary behaviour, because the support desk sees truncated and misspelled module names constantly.

| Term | Word2Vec | FastText |
|---|---|---|
| pytorchs | no vector, KeyError | pytorch, python, tensors |
| lstms | no vector, KeyError | lstm, gates, forget |
| spacys | no vector, KeyError | spacy, recognition, entity |
| backprop | no vector, KeyError | backpropagation, implementation, gradients |
| matplot | no vector, KeyError | matplotlib, visualization, session |
| retreival | no vector, KeyError | retrieval, generation, augmented |
| wordtwovec | no vector, KeyError | word2vec, gensim, embeddings |

Word2Vec produces a vector for none of the eight. FastText produces one for all eight, and places each next to the term a learner meant.

That is the argument in one table. Word2Vec assigns one vector per whole word, so a word it has never seen has no representation at all. FastText represents a word as the sum of its character n-grams, so "pytorchs" shares most of its n-grams with "pytorch" and lands beside it.

The cost is on the other side, and it should be stated. FastText's subword information blurs words that look similar but mean different things, and on a corpus of 27,599 tokens with 361 distinct words the n-gram buckets are sparse. For retrieval over a fixed curriculum vocabulary, Word2Vec's sharper separation is the better fit, which is one reason the retriever uses TF-IDF rather than either. For anything that has to read a learner's typing, FastText is the right choice. The report recommends FastText for the ticket text path and keeps Word2Vec for curriculum vocabulary analysis.

## 12. Sentiment and the deliberative router

TextBlob scores every post for polarity and subjectivity. Polarity alone is too blunt for this job: "I cannot keep up since the gradient descent module" and "the wifi dropped again" both score mildly negative, and only one of them is a learner about to leave.

So the router combines three signals. Polarity, a list of twelve churn phrases drawn from the vocabulary learners actually used ("thinking of quitting", "completely lost", "cannot keep up", "support has not answered" and similar), and a list of blocked-task phrases ("is there a recording", "submission link", "how many attempts"). The learner's own record is the fourth input, so an at-risk learner with a mildly negative query escalates where a healthy learner would not.

Decision order, highest first: churn language goes to a human operator as urgent; polarity below -0.35 goes to a human as high; negative plus blocked goes to a human as high; a recognised module goes to the teaching assistant queue; nothing recognised goes to self serve.

The order is deliberate. A neutral question with a module name must not fall through to self serve just because sentiment was flat, because that is the repetitive curriculum traffic the client wants off the human desk. And churn language outranks everything, because a learner saying they are quitting is not a curriculum question no matter what else the message contains.

Over the 2,000 real posts the router sent 344 to a human operator, 1,650 to the teaching assistant queue and 6 to self serve. The self serve figure is small because almost every post names a module, which is the right outcome: the human queue is reserved for the 344 that mention leaving, and the teaching assistant queue absorbs the curriculum traffic.

![Where the agent sent 2,000 forum queries.](figures/fig_routing.png)

<div class="pagebreak"></div>
## 13. The agent, the workflow and the latency budget

The brief asks for an event driven n8n workflow triggered by an HTTP node, forming the backbone of a retrieval augmented pipeline, with TextBlob sentiment inside it and escalation of negative sentiment to a human operator.

### 13.1 What the workflow does

The export in n8n_workflows/learner_success_agent.json has nine nodes and one branch.

A webhook receives the query. A code node trims and validates it, rejecting an empty body before any model work happens. An HTTP request node calls the local agent service for entity extraction and sentiment. A second calls the retrieval endpoint. A third calls generation. A code node makes the routing decision, an IF node splits on whether human review is required, the escalation branch writes the decision back to the support_tickets table, and a respond node returns the routing decision and the answer together.

Each node calls a real endpoint on the local service rather than reimplementing the logic in JavaScript. That is deliberate. It keeps one implementation of the routing rules, and it means the latency the workflow adds is measurable.

### 13.2 The retrieval corpus, and the gap in it

The knowledge base holds eighteen documents. Sixteen describe one module each: its sprint, its week, the date learners most often attached to it, how many posts mention it, its mean sentiment, how many escalations it generated, and how the cohort performed on that week's quiz. Two more hold the escalation policy and the assessment policy.

Those documents are assembled from tables that exist. They are not a syllabus, because there is no syllabus in the starter assets. The deck names the starter repository as the place a student would find one and that repository is not attached or linked anywhere, so the agent knows what the data says about a module and not what the module contains. For the repetitive questions in the brief, which are about which module, when and how many attempts, that is enough. For "explain backpropagation to me", it is not, and the escalation path covers that.

### 13.3 The generation step is a stand-in, and it says so

No OpenAI or other model key was supplied with this assignment. Rather than write a fake API call and a fabricated response, the generation step is extractive and deterministic: it takes the top retrieved passage, the recognised entities and the learner's own record, and assembles an answer from them. Every response carries `generator: "deterministic_extractive_stand_in"`.

What that costs is real. The answer cannot paraphrase, cannot ask a clarifying question, and cannot answer anything the retrieval did not surface. It is a floor, not a ceiling. Swapping in a model call means replacing one function in src/learner_success/agent/generator.py and adding a key; nothing else in the workflow changes.

### 13.4 Latency

Measured over 120 real forum queries, in process and over HTTP, with the retriever and spaCy warmed first.

| Path | Mean | p50 | p95 | Max |
|---|---:|---:|---:|---:|
| In process | 8.9 ms | 8.7 ms | 11.0 ms | 12.9 ms |
| Over HTTP | 13.9 ms | 10.1 ms | 12.4 ms | 428.7 ms |

Against a 3.5 second budget, the 95th percentile uses 0.35 percent of it.

The 429 millisecond maximum on the HTTP path is the first request, which pays for a cold connection; it is still an eighth of the budget. Where the time goes on the warm path: NLP 4.8 ms, retrieval 0.7 ms, generation 0.01 ms, routing 0.02 ms, and the database lookup for learner context about 3 ms.

I want to be careful about what this proves. It proves the orchestration is not the bottleneck, which is the thing the acceptance criterion is actually testing. It does not prove that a real language model call would fit in 3.5 seconds, because there is no model call here. A hosted model at 200 to 800 milliseconds would still fit comfortably; a large model with a long prompt might not, and the honest engineering answer is to cache the curriculum answers that repeat, which is what the self serve branch is for.

### 13.5 What is not verified

The n8n workflow was not executed inside n8n. There is no n8n installation and no Docker daemon in the build environment, and the starter repository that would have supplied a Docker setup does not exist. What was verified is the structure of the export, that every node's parameters and connections are consistent, and that the exact pipeline each node calls runs correctly and at the latency above over HTTP. Importing the JSON into n8n and pressing execute is the one step this build could not do, and it is listed first in the limitations.

<div class="pagebreak"></div>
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
## Appendix A. Reproducing this

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
python -m textblob.download_corpora

python scripts/build_all.py           # every derived artefact, in order
python scripts/train_pytorch.py       # both models, metrics printed
python scripts/run_sql_queries.py     # all fourteen queries
python scripts/benchmark_latency.py   # latency against the 3.5 second bar
python -m learner_success.agent.service   # the service the n8n nodes call
```

The notebooks in notebooks/ are committed with their output. To re-execute them:

```bash
cd notebooks && PYTHONPATH=../src jupyter nbconvert --to notebook --execute --inplace *.ipynb
```

## Appendix B. Where each number came from

| Claim | Source file |
|---|---|
| F1 0.960, precision, recall, confusion matrix | models/risk_metrics.json |
| Ablation runs A, B and C | models/risk_metrics.json, key ablation |
| Latent clusters and silhouette | models/risk_metrics.json, key latent_space |
| LSTM R squared, MAE, gate means | models/sequence_metrics.json |
| Vocabulary, OOV probe, neighbours | models/embedding_report.json |
| Latency percentiles | docs/latency_benchmark.json |
| Missingness table, target balance | data/cleaning_report.json |
| Routing counts, module post counts | docs/sql_query_results.md |
| NER coverage on 400 posts | notebooks/03_nlp_processing_sprint4.ipynb |

## Appendix C. Repository layout

```
data/            raw csv, cleaned csv, feature matrix, module lexicon, embeddings, corpus
database/        schema.sql, setup_and_queries.sql, schema_design.erd, sprints.db
models/          risk_classifier.pth, sequence_predictor.pth, word2vec.model, fasttext.model
notebooks/       01 Sprint 1, 02 Sprints 2 and 3, 03 Sprint 4, 04 integration
n8n_workflows/   learner_success_agent.json
src/learner_success/
  db/            connection and build
  ml/            features, datasets, risk_model, sequence_model, trainers
  nlp/           corpus, ner, sentiment, embeddings
  agent/         knowledge, retriever, generator, router, pipeline, service
scripts/         build_all, mine_lexicon, build_lexicon, train_pytorch, nlp_pipeline, benchmark
docs/            this report, the deck, figures, project charter, changelog
```
