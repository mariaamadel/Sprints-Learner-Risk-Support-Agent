# Sprints AI-Powered Learner Success and Support Agent

Capstone build for item 16926, AI and Machine Learning track, intermediate. The client brief is
Tarek Mahmoud's two week engagement for Sprints (sprints.ai): flag learners at risk of dropping out,
and take repetitive curriculum questions off the support desk.

## What runs, and how to run it

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
python -m textblob.download_corpora

python scripts/build_all.py          # cleaning, lexicon, database, both models, embeddings
python scripts/run_sql_queries.py    # all 14 queries, results to docs/sql_query_results.md
python scripts/benchmark_latency.py  # agent latency against the 3.5 second bar
python -m learner_success.agent.service &   # HTTP service the n8n workflow calls
```

The notebooks in `notebooks/` are already executed and carry their real output. To re-run them:

```bash
cd notebooks && PYTHONPATH=../src jupyter nbconvert --to notebook --execute --inplace *.ipynb
```

## Results

| Requirement | Result |
|---|---|
| High Risk F1 on the test split | 0.960, bar was 0.82 |
| Recall on High Risk | 0.952 |
| LSTM project score R2 | 0.842, MAE 4.07 points |
| Agent latency, p95 over HTTP | 12.8 ms, bar was 3500 ms |
| Curriculum modules recognised | 16, mined from the feed |

The one number worth reading carefully is the ablation in `notebooks/02`. With plain median
imputation the classifier reaches 0.832, barely over the bar. Add per assessment missingness flags
and it reaches 0.959. Missing quiz scores are the signal, not noise, and imputing them away is the
mistake this dataset punishes.

## Layout

```
data/            raw csv, cleaned csv, feature matrix, module lexicon, embeddings, corpus
database/        schema.sql, setup_and_queries.sql, schema_design.erd, sprints.db
models/          risk_classifier.pth, sequence_predictor.pth, word2vec.model, fasttext.model
notebooks/       01 Sprint 1, 02 Sprints 2-3, 03 Sprint 4, 04 integration, all executed
n8n_workflows/   learner_success_agent.json, 9 nodes, webhook to routing
src/learner_success/
  db/            connection and build only
  ml/            features, datasets, both model definitions, both trainers
  nlp/           corpus, ner, sentiment, embeddings
  agent/         knowledge, retriever, generator, router, pipeline, service
scripts/         build_all, build_database, train_pytorch, nlp_pipeline, benchmark, sql runner
docs/            model evaluation report, deck, figures, project charter, changelog
```

The split the acceptance criteria ask for is real: `ml/` imports nothing from `nlp/`, `db/` holds
every SQL string, and the model definitions live in their own files next to the trainers that use
them.

## Honest notes

- `sprints_capstone_starter.repo_link` is named in the deck and not attached anywhere, so the code
  is written from scratch.
- The discovery call mp3 that ships with the item contains no speech. Nothing in this repository
  attributes a decision to it.
- No OpenAI key exists, so the RAG generation step is a deterministic extractive stand-in. Every
  response says so in its own payload.
- The n8n workflow is a valid importable export. n8n itself was not running in the build
  environment, so the workflow was verified by structure and by executing the identical pipeline
  over the HTTP service each node calls.
