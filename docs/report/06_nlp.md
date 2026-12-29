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
