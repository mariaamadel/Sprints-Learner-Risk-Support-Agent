# Decisions log

**Data**
- City names normalised and mapped to governorates. All 18 values in the file were already valid.
- Scores clipped to 0 to 100. No row needed it; the guard is there because a single keying error
  would otherwise dominate the scaler.
- Missing quiz scores left as missing through the modelling pipeline and flagged with indicators.
  Imputation happens per city and per assessment, fitted on training rows only.

**Models**
- Two hidden layers, 64 then 32, dropout 0.3. Deeper variants overfit 1,400 training rows.
- Threshold chosen on validation to maximise F1 for High Risk, then applied once to test.
- LSTM cell written by hand rather than using `nn.LSTM`, because the report has to show what the
  forget gate learned and the fused kernel does not expose it.
- Missing weeks masked out of the cell state and out of the loss, not filled with zeros.

**NLP**
- Module lexicon mined from the feed, not typed. Curation is a separate reviewed file so the
  selection is auditable.
- spaCy EntityRuler added before the NER component so curriculum spans win.
- Regex date backstop, because the stock model misses bare month-day strings.

**Agent**
- TF-IDF retrieval over 18 documents rather than the Word2Vec vectors: easier to audit at this size
  and keeps gensim off the request path.
- Routing order puts "module recognised" above "nothing recognised" so curriculum traffic leaves
  the human queue even when sentiment is flat.

**Not done**
- The discovery call mp3 has no speech, so it contributes nothing.
- n8n was not running in the build environment. The export is structurally valid and the pipeline
  each node calls was executed over HTTP instead.
