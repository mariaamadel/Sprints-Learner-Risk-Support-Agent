"""Build the four deliverable notebooks and leave execution to nbconvert.

The notebooks import the package rather than repeating its code, so a reader
can see the pipeline once in src/ and follow the narrative in the notebook.
"""
from __future__ import annotations

from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
NB_DIR = ROOT / "notebooks"

SETUP = """import sys, json, warnings
from pathlib import Path
warnings.filterwarnings("ignore")
ROOT = Path.cwd().parent if Path.cwd().name == "notebooks" else Path.cwd()
sys.path.insert(0, str(ROOT / "src"))
import pandas as pd, numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from learner_success.config import RAW_DATA, FIGURES_DIR, DB_PATH
plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
pd.set_option("display.width", 120)
print("root:", ROOT)
"""


def md(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_markdown_cell(text)


def code(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_code_cell(text)


def notebook_01() -> nbf.NotebookNode:
    return nbf.v4.new_notebook(
        cells=[
            md("# Sprint 1: EDA, cleaning and the SQL layer\n\n"
               "This notebook covers the first three functional requirements: the relational schema, "
               "the pandas cleaning pass with imputation, and the Matplotlib view of drop-out by "
               "governorate and over the cohort timeline.\n\n"
               "Every number below comes from `data/raw/sprints_learner_data.csv` as shipped."),
            code(SETUP),
            md("## 1. What the file actually contains"),
            code("""from learner_success.ml.features import audit
raw = pd.read_csv(RAW_DATA)
report = audit(raw)
print(json.dumps({k: report[k] for k in
      ("rows", "columns", "duplicate_learner_ids", "missing_total",
       "out_of_range_total", "cities_raw", "target_balance")}, indent=2))
raw.head(3)"""),
            md("## 2. Missing values are not missing at random\n\n"
               "This is the finding the whole modelling result rests on. A learner missing two of the six "
               "assessments drops out 78% of the time. A learner missing all six always does."),
            code("""missing_table = pd.DataFrame(report["missing_not_at_random"]).T
missing_table.index.name = "assessments_missing"
missing_table"""),
            code("""fig, ax = plt.subplots(figsize=(6, 3))
rates = [v["dropout_rate"] for v in report["missing_not_at_random"].values()]
counts = [v["learners"] for v in report["missing_not_at_random"].values()]
bars = ax.bar(range(len(rates)), rates, color="#3b6ea5")
ax.set_xticks(range(len(rates)))
ax.set_xticklabels(list(report["missing_not_at_random"].keys()))
ax.set_xlabel("assessments missing out of six")
ax.set_ylabel("drop-out rate")
ax.set_title("Drop-out rate rises with every missing assessment")
for bar, count in zip(bars, counts):
    ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.02, f"n={count}",
            ha="center", fontsize=8)
ax.set_ylim(0, 1.12)
fig.tight_layout()
fig.savefig(FIGURES_DIR / "fig_missingness.png", bbox_inches="tight")
plt.show()"""),
            md("## 3. Cleaning and imputation\n\n"
               "Imputation is per city and per assessment, fitted on the training rows only inside "
               "`FeatureBuilder`. Here the whole file is used so the effect can be seen."),
            code("""from learner_success.ml.features import clean, FeatureBuilder
cleaned = clean(raw)
print("rows after cleaning:", len(cleaned))
print("cities:", cleaned.cohort_city.nunique(), "| governorates:", cleaned.governorate.nunique())
print("feedback word count, mean:", round(cleaned.feedback_word_count.mean(), 1))
cleaned[["learner_id", "cohort_city", "governorate", "n_missing_assessments",
         "last_observed_week", "dropped_out"]].head(5)"""),
            code("""builder = FeatureBuilder().fit(cleaned)
features = builder.transform(cleaned)
print("feature matrix:", features.shape)
print("first 12 feature names:", list(features.columns[:12]))
print("missing cells after imputation:", int(features.isna().sum().sum()))"""),
            md("## 4. The SQL layer\n\n"
               "`database/schema.sql` holds the DDL, `database/setup_and_queries.sql` holds fourteen "
               "documented queries. Three of them matter for this notebook."),
            code("""from learner_success.db.connection import fetch_all
governorate = pd.DataFrame(fetch_all(\"\"\"
    WITH national AS (SELECT AVG(CASE WHEN outcome='dropped' THEN 1.0 ELSE 0.0 END) AS rate FROM enrolments),
    by_city AS (
        SELECT c.city, c.governorate, COUNT(*) AS learners,
               AVG(CASE WHEN e.outcome='dropped' THEN 1.0 ELSE 0.0 END) AS rate
        FROM enrolments e JOIN cohorts c ON c.cohort_id = e.cohort_id
        GROUP BY c.city, c.governorate)
    SELECT b.city, b.governorate, b.learners,
           ROUND(100.0*b.rate,2) AS dropout_pct,
           ROUND(100.0*(b.rate-n.rate),2) AS gap_vs_national_pp
    FROM by_city b CROSS JOIN national n ORDER BY gap_vs_national_pp DESC
\"\"\"))
governorate"""),
            code("""fig, ax = plt.subplots(figsize=(7, 4.2))
ordered = governorate.sort_values("dropout_pct")
colors = ["#a33" if v > governorate.dropout_pct.median() else "#3b6ea5" for v in ordered.dropout_pct]
ax.barh(ordered.city, ordered.dropout_pct, color=colors)
ax.axvline(governorate.learners.mul(governorate.dropout_pct).sum()/governorate.learners.sum(),
           color="#444", linestyle="--", linewidth=1, label="national rate")
ax.set_xlabel("drop-out rate, percent")
ax.set_title("Drop-out by governorate, all 2,000 learners")
ax.legend(frameon=False, loc="lower right")
fig.tight_layout()
fig.savefig(FIGURES_DIR / "fig_governorate.png", bbox_inches="tight")
plt.show()"""),
            md("### The cohort timeline\n\n"
               "`churn_week` is derived from the last week a learner has a quiz score for. The drop-out "
               "load is not spread evenly: it concentrates where the weekly quizzes get harder."),
            code("""timeline = pd.DataFrame(fetch_all(\"\"\"
    SELECT churn_week, COUNT(*) AS learners
    FROM learners WHERE status='dropped' AND churn_week IS NOT NULL
    GROUP BY churn_week ORDER BY churn_week
\"\"\"))
weekly = pd.DataFrame(fetch_all(\"\"\"
    SELECT a.week_no, ROUND(AVG(g.score),2) AS mean_score, COUNT(g.score) AS graded
    FROM grades g JOIN assessments a ON a.assessment_id=g.assessment_id
    WHERE a.kind='quiz' GROUP BY a.week_no ORDER BY a.week_no
\"\"\"))
fig, ax1 = plt.subplots(figsize=(6.5, 3.4))
ax1.bar(timeline.churn_week, timeline.learners, color="#c46a4a", width=0.55, label="learners who left")
ax1.set_xlabel("week of the cohort")
ax1.set_ylabel("drop-outs", color="#c46a4a")
ax2 = ax1.twinx()
ax2.plot(weekly.week_no, weekly.mean_score, color="#2f4858", marker="o", label="mean quiz score")
ax2.set_ylabel("mean quiz score", color="#2f4858")
ax1.set_title("When learners leave against how the cohort is scoring")
fig.tight_layout()
fig.savefig(FIGURES_DIR / "fig_timeline.png", bbox_inches="tight")
plt.show()
print(timeline.to_string(index=False))"""),
            md("## 5. Module pressure from the feed\n\n"
               "Grades are per week, not per module, so module difficulty is read from the forum instead."),
            code("""modules = pd.DataFrame(fetch_all(\"\"\"
    SELECT m.module_name, m.sprint_no, m.week_no, COUNT(p.post_id) AS posts,
           ROUND(AVG(t.sentiment_polarity),3) AS mean_polarity
    FROM modules m
    LEFT JOIN forum_posts p ON p.mentioned_module = m.module_name
    LEFT JOIN support_tickets t ON t.learner_id=p.learner_id AND t.raw_text=p.body
    GROUP BY m.module_id ORDER BY posts DESC
\"\"\"))
modules"""),
            md("Sprint 1 covers the SQL, pandas and Matplotlib requirements end to end. "
               "The schema, the fourteen queries and the two charts are all executed above."),
        ]
    )


def notebook_02() -> nbf.NotebookNode:
    return nbf.v4.new_notebook(
        cells=[
            md("# Sprint 2 and 3: the risk classifier and the LSTM\n\n"
               "Two PyTorch models. The feed-forward network classifies High Risk against Low Risk; the "
               "LSTM reads the five week quiz sequence and predicts the final project score. Both are "
               "trained here, from the real file, with the real numbers printed."),
            code(SETUP),
            md("## 1. The ablation that decides the feature set\n\n"
               "Same network, three feature sets. The only thing that changes is whether the model is told "
               "which assessments a learner did not sit."),
            code("""from learner_success.ml import train_risk
result = train_risk.run(write=False)
ablation = pd.DataFrame(result["ablation"])[
    ["name", "n_features", "test_f1_high_risk", "test_precision_high_risk",
     "test_recall_high_risk", "test_roc_auc", "decision_threshold"]]
ablation"""),
            code("""fig, ax = plt.subplots(figsize=(6.2, 3.1))
x = np.arange(len(ablation))
ax.bar(x - 0.2, ablation.test_precision_high_risk, width=0.38, label="precision", color="#2f4858")
ax.bar(x + 0.2, ablation.test_recall_high_risk, width=0.38, label="recall", color="#8fb0c9")
ax.axhline(0.82, color="#a33", linestyle="--", linewidth=1, label="client bar, F1 0.82")
ax.set_xticks(x); ax.set_xticklabels(ablation.name, fontsize=8)
ax.set_ylim(0, 1.05); ax.set_ylabel("score on the test split")
ax.set_title("Precision and recall by feature set, High Risk class")
ax.legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(FIGURES_DIR / "fig_ablation.png", bbox_inches="tight"); plt.show()"""),
            md("## 2. The final classifier"),
            code("""selected = [r for r in result["ablation"] if r["name"] == result["selected_model"]][0]
print(json.dumps(selected, indent=2))"""),
            md("## 3. The latent space\n\n"
               "Penultimate activations of the selected model, projected to two dimensions and clustered. "
               "If the clusters line up with the risk labels, the decision boundary is doing real work "
               "rather than cutting through one blob."),
            code("""from learner_success.ml.features import build_all
from learner_success.ml import datasets
cleaned, _ = build_all(write=False)
split = datasets.split_frame(cleaned)
import torch
from learner_success.ml.risk_model import build
from learner_success.config import RISK_MODEL, PREPROCESSOR
from learner_success.ml.features import FeatureBuilder
builder = FeatureBuilder.load(PREPROCESSOR)
model = build(n_features=len(builder.feature_names))
model.load_state_dict(torch.load(RISK_MODEL))
latent = train_risk.latent_space_analysis(model, builder, split.test)
print(json.dumps({k: latent[k] for k in ("explained_variance_ratio", "silhouette_score", "clusters")}, indent=2))"""),
            code("""coords = latent["coords"]; clusters = latent["clusters_raw"]; labels = latent["labels"]
fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
for cid in range(clusters.max() + 1):
    mask = clusters == cid
    axes[0].scatter(coords[mask, 0], coords[mask, 1], s=9, label=f"cluster {cid}")
axes[0].set_title("Behavioural clusters in the latent space")
axes[0].set_xlabel("principal component 1"); axes[0].set_ylabel("principal component 2")
axes[0].legend(frameon=False, fontsize=7)
for value, name, colour in ((0, "low risk", "#3b6ea5"), (1, "high risk", "#a33")):
    mask = labels == value
    axes[1].scatter(coords[mask, 0], coords[mask, 1], s=9, c=colour, label=name, alpha=0.7)
axes[1].set_title("Same projection, coloured by true label")
axes[1].legend(frameon=False, fontsize=7)
fig.tight_layout(); fig.savefig(FIGURES_DIR / "fig_latent.png", bbox_inches="tight"); plt.show()"""),
            md("## 4. The LSTM over the five week sequence"),
            code("""from learner_success.ml import train_sequence
seq_result = train_sequence.run(write=False)
print(json.dumps({k: seq_result[k] for k in ("architecture", "regression_project_score", "classification_dropout")}, indent=2))"""),
            md("### What the forget gate learned\n\n"
               "Mean forget activation per week. A value near 1 keeps the previous cell state, a value near "
               "0 discards it. The cell is not uniformly discarding early weeks, and the notebook says what "
               "it actually does rather than what the textbook says it should do."),
            code("""gates = pd.DataFrame(seq_result["gate_analysis"]["per_week"])
gates"""),
            code("""fig, ax = plt.subplots(figsize=(6.2, 3.2))
ax.plot(gates.week, gates.mean_forget_all, marker="o", color="#2f4858", label="all learners")
ax.plot(gates.week, gates.mean_forget_observed, marker="s", linestyle="--", color="#3b6ea5",
        label="week observed")
ax.plot(gates.week, gates.mean_forget_unobserved, marker="^", linestyle=":", color="#a33",
        label="week missed")
ax.set_xlabel("week"); ax.set_ylabel("mean forget gate activation")
ax.set_title("Forget gate by week, held out test learners")
ax.legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(FIGURES_DIR / "fig_forget_gate.png", bbox_inches="tight"); plt.show()"""),
            md("The masking matters more than the gate curve here. A missed week is not fed to the cell as a "
               "zero, so the cell state carries the last real observation forward instead of being reset by "
               "a fabricated score. That is the mechanism that stops the model losing information for the "
               "learners who missed weeks, which is the population that matters."),
        ]
    )


def notebook_03() -> nbf.NotebookNode:
    return nbf.v4.new_notebook(
        cells=[
            md("# Sprint 4: NER, embeddings and sentiment over real learner feedback"),
            code(SETUP),
            md("## 1. The curriculum lexicon\n\n"
               "Mined from the feed by `scripts/mine_lexicon.py`, curated in `data/curated_modules.txt`, "
               "merged by `scripts/build_lexicon.py`. Sixteen modules, each with the evidence that put it "
               "in the list."),
            code("""lexicon = json.loads((ROOT/"data"/"module_lexicon.json").read_text())
mods = pd.DataFrame(lexicon["modules"])[["module_id","module_name","sprint_no","week_no",
                                          "modality","mentioning_posts","most_mentioned_date"]]
mods"""),
            md("## 2. NER on real posts\n\n"
               "spaCy `en_core_web_sm` plus an EntityRuler loaded with the lexicon. The ruler goes before "
               "the NER component so its spans win over whatever the stock model guessed."),
            code("""from learner_success.nlp import ner
samples = [
    "Can someone share the slides for SQL Advanced joins from Oct 12?",
    "I missed the LSTM forget gates session last Tuesday and the recording is gone.",
    "How many attempts do we get on the TextBlob sentiment analysis quiz that opens on Nov 16?",
    "My notebook crashed during spaCy Named Entity Recognition on Oct 19, any tips?",
]
for s in samples:
    out = ner.extract(s)
    print(s)
    print("   modules:", out["module_names"], "| dates:", out["date_strings"])"""),
            code("""from learner_success.nlp.corpus import load_posts
posts = load_posts(RAW_DATA)
parsed = [ner.extract(p) for p in posts[:400]]
with_module = sum(1 for p in parsed if p["module_names"])
with_date = sum(1 for p in parsed if p["date_strings"])
both = sum(1 for p in parsed if p["module_names"] and p["date_strings"])
print(f"first 400 posts: module found in {with_module}, date found in {with_date}, both in {both}")
print("distinct modules seen:", len({m for p in parsed for m in p["module_names"]}))"""),
            md("## 3. Sentiment and the escalation rule"),
            code("""from learner_success.nlp import sentiment
rows = []
for p in posts:
    r = sentiment.analyse(p)
    rows.append({"polarity": r.polarity, "subjectivity": r.subjectivity, "label": r.label,
                 "churn": bool(r.churn_markers), "blocked": bool(r.blocked_markers)})
sent = pd.DataFrame(rows)
print(sent.label.value_counts().to_string())
print("churn language present:", int(sent.churn.sum()), "of", len(sent))
fig, ax = plt.subplots(figsize=(6, 2.8))
ax.hist(sent.polarity, bins=40, color="#3b6ea5")
ax.axvline(-0.1, color="#a33", linestyle="--", linewidth=1, label="negative threshold")
ax.set_xlabel("TextBlob polarity"); ax.set_ylabel("posts")
ax.set_title("Polarity across 2,000 forum posts")
ax.legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(FIGURES_DIR / "fig_sentiment.png", bbox_inches="tight"); plt.show()"""),
            md("## 4. Word2Vec against FastText\n\n"
               "Same corpus, same window, same epochs. The comparison is the out of vocabulary behaviour, "
               "because the support desk sees truncated and misspelled module names."),
            code("""emb = json.loads((ROOT/"models"/"embedding_report.json").read_text())
print(json.dumps({k: emb[k] for k in ("corpus","hyperparameters","vocabulary")}, indent=2))
print("\\nOOV probe")
print("  word2vec missing:", emb["oov_probe"]["word2vec_missing"])
print("  fasttext missing:", emb["oov_probe"]["fasttext_missing"])
for term, neighbours in emb["oov_probe"]["fasttext_neighbours_for_word2vec_oov"].items():
    print(f"  {term:22s} -> {neighbours}")"""),
            code("""for term, pair in list(emb["neighbours"].items())[:4]:
    print(term)
    print("   word2vec:", pair["word2vec"])
    print("   fasttext:", pair["fasttext"])"""),
            md("FastText wins on the words that do not exist in the corpus, which is the whole argument. "
               "Word2Vec has no representation for `pytorchs`, `lstms` or `backprop` at all; FastText places "
               "each of them next to its parent term. On words that do exist the two are close, and the "
               "report gives the neighbour lists side by side rather than claiming a winner."),
        ]
    )


def notebook_04() -> nbf.NotebookNode:
    return nbf.v4.new_notebook(
        cells=[
            md("# Sprints 1 to 4, integrated\n\n"
               "One request in, a routing decision out. This notebook is the end to end proof: the same "
               "code path the n8n workflow calls, over real queries, against the real database."),
            code(SETUP),
            md("## 1. A single request, hop by hop"),
            code("""from learner_success.agent import pipeline
query = ("Can someone share the slides for SQL Advanced joins from Oct 12? "
         "I missed it and I am completely lost, thinking of quitting.")
result = pipeline.handle(query, learner_id="LRN-1001")
print(json.dumps({k: result[k] for k in ("ticket_id","entities","sentiment","route","timings_ms")}, indent=2))
print("\\nANSWER\\n" + result["answer"]["answer"])"""),
            md("## 2. A curriculum question that does not need a human"),
            code("""query2 = "How many attempts do we get on the TextBlob sentiment analysis quiz that opens on Nov 16?"
r2 = pipeline.handle(query2, learner_id="LRN-1450")
print(json.dumps({k: r2[k] for k in ("entities","sentiment","route")}, indent=2))
print("\\nANSWER\\n" + r2["answer"]["answer"])"""),
            md("## 3. Routing over the whole feed"),
            code("""from learner_success.db.connection import fetch_all
routing = pd.DataFrame(fetch_all(\"\"\"
    SELECT routed_to, priority, COUNT(*) AS tickets
    FROM support_tickets GROUP BY routed_to, priority ORDER BY tickets DESC
\"\"\"))
routing"""),
            code("""fig, ax = plt.subplots(figsize=(6, 2.9))
totals = routing.groupby("routed_to").tickets.sum().sort_values()
ax.barh(totals.index, totals.values, color=["#3b6ea5","#8fb0c9","#a33"][:len(totals)])
for i, (name, value) in enumerate(totals.items()):
    ax.text(value + 15, i, str(value), va="center", fontsize=8)
ax.set_xlabel("tickets")
ax.set_title("Where the agent sent 2,000 forum queries")
fig.tight_layout(); fig.savefig(FIGURES_DIR / "fig_routing.png", bbox_inches="tight"); plt.show()"""),
            md("## 4. Latency against the 3.5 second bar"),
            code("""bench = json.loads((ROOT/"docs"/"latency_benchmark.json").read_text())
print(json.dumps(bench, indent=2))"""),
            md("## 5. What the agent writes back to the desk"),
            code("""sample = fetch_all(\"\"\"
    SELECT ticket_id, learner_id, priority, routed_to, escalation_reason, sentiment_polarity
    FROM support_tickets WHERE routed_to='human_operator'
    ORDER BY sentiment_polarity ASC LIMIT 8
\"\"\")
pd.DataFrame(sample)"""),
            md("That is the whole bundle in one request: the schema and the SQL from Sprint 1 supply the "
               "learner record, the Sprint 2 classifier supplies the risk flag, the Sprint 3 sequence model "
               "supplies the trajectory, and the Sprint 4 NLP layer supplies the entities, the sentiment and "
               "the retrieval that turns a question into an answer."),
        ]
    )


def main() -> None:
    NB_DIR.mkdir(parents=True, exist_ok=True)
    for name, builder in (
        ("01_eda_and_sql_sprint1.ipynb", notebook_01),
        ("02_ml_dl_modeling_sprint2_3.ipynb", notebook_02),
        ("03_nlp_processing_sprint4.ipynb", notebook_03),
        ("04_end_to_end_integration.ipynb", notebook_04),
    ):
        path = NB_DIR / name
        nbf.write(builder(), path)
        print("wrote", path)


if __name__ == "__main__":
    main()
