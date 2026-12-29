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
