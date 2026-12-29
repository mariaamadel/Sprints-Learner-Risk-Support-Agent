# SQL query results

Database: database/sprints.db, 14 queries.

## Q1. Cohort health at a glance.

| city | governorate | learners | dropped | dropout_pct | dropout_pct_avg |
|---|---|---|---|---|---|
| Damietta | Damietta | 53 | 16 | 30.19 | 30.19 |
| Beni Suef | Beni Suef | 62 | 17 | 27.42 | 27.42 |
| Ismailia | Ismailia | 67 | 18 | 26.87 | 26.87 |
| Damanhur | Beheira | 27 | 7 | 25.93 | 25.93 |
| Zagazig | Sharqia | 77 | 19 | 24.68 | 24.68 |
| Port Said | Port Said | 74 | 18 | 24.32 | 24.32 |
| Minya | Minya | 80 | 19 | 23.75 | 23.75 |
| Assiut | Assiut | 106 | 25 | 23.58 | 23.58 |
| Alexandria | Alexandria | 216 | 50 | 23.15 | 23.15 |
| Tanta | Gharbia | 89 | 20 | 22.47 | 22.47 |
| Sohag | Sohag | 59 | 13 | 22.03 | 22.03 |
| Giza | Giza | 222 | 46 | 20.72 | 20.72 |

_18 rows, first 12 shown._

## Q2. National baseline, used as the denominator for the city comparison.

| learners | dropped | dropout_pct |
|---|---|---|
| 2000 | 424 | 21.2 |

## Q3. Drop-out across the cohort timeline.

| churn_week | learners | pct_of_all_dropouts |
|---|---|---|
| 2 | 41 | 9.67 |
| 3 | 83 | 19.58 |
| 4 | 113 | 26.65 |
| 5 | 187 | 44.1 |

## Q4. Attrition curve: how much of each city's intake is still engaged at week N.

| city | week_no | intake | sat_the_quiz | engagement_pct |
|---|---|---|---|---|
| Alexandria | 1 | 216 | 209 | 96.76 |
| Alexandria | 2 | 216 | 203 | 93.98 |
| Alexandria | 3 | 216 | 200 | 92.59 |
| Alexandria | 4 | 216 | 182 | 84.26 |
| Alexandria | 5 | 216 | 173 | 80.09 |
| Assiut | 1 | 106 | 101 | 95.28 |
| Assiut | 2 | 106 | 102 | 96.23 |
| Assiut | 3 | 106 | 95 | 89.62 |
| Assiut | 4 | 106 | 91 | 85.85 |
| Assiut | 5 | 106 | 84 | 79.25 |
| Aswan | 1 | 58 | 56 | 96.55 |
| Aswan | 2 | 58 | 57 | 98.28 |

_90 rows, first 12 shown._

## Q5. Module difficulty ranking.

| module_id | module_name | sprint_no | week_no | posts | pct_of_feed | negative_posts | mean_polarity |
|---|---|---|---|---|---|---|---|
| 1 | SQL Advanced joins | 1 | 1 | 147 | 7.35 | 4 | 0.338 |
| 10 | TextBlob sentiment analysis | 4 | 5 | 141 | 7.05 | 6 | 0.176 |
| 4 | PyTorch tensors | 2 | 3 | 135 | 6.75 | 10 | 0.207 |
| 5 | feed-forward neural networks | 2 | 3 | 133 | 6.65 | 10 | 0.151 |
| 11 | Gensim Word2Vec | 4 | 5 | 129 | 6.45 | 18 | 0.161 |
| 6 | gradient descent | 2 | 3 | 128 | 6.4 | 11 | 0.148 |
| 8 | LSTM forget gates | 3 | 4 | 126 | 6.3 | 12 | 0.169 |
| 12 | prompt engineering | 4 | 5 | 126 | 6.3 | 7 | 0.157 |
| 3 | Matplotlib visualization | 1 | 2 | 122 | 6.1 | 4 | 0.185 |
| 7 | backpropagation | 2 | 3 | 119 | 5.95 | 12 | 0.166 |
| 13 | NLTK preprocessing | 4 | 5 | 118 | 5.9 | 13 | 0.159 |
| 14 | n8n automation | 4 | 5 | 117 | 5.85 | 7 | 0.163 |

_16 rows, first 12 shown._

## Q6. Support desk load by routing destination and priority.

| routed_to | priority | tickets | pct_of_desk |
|---|---|---|---|
| ta_queue | normal | 1650 | 82.5 |
| human_operator | urgent | 265 | 13.25 |
| human_operator | high | 79 | 3.95 |
| self_serve | low | 6 | 0.3 |

## Q7. The escalation queue: negative tickets that reached a human.

| ticket_id | learner_id | display_city | module_name | priority | sentiment_polarity | escalation_reason | opening |
|---|---|---|---|---|---|---|---|
| TCK-00019 | LRN-1019 | Alexandria | None | urgent | -1.0 | churn_signal:none of the code | This is the worst experience, none of the code from the notebook works |
| TCK-00044 | LRN-1044 | Beni Suef | Matplotlib visualization | urgent | -0.445 | churn_signal:failed the quiz | The Matplotlib visualization session is very confusing and I failed th |
| TCK-00057 | LRN-1057 | Cairo | feed-forward neural networks | urgent | -0.445 | churn_signal:failed the quiz | Feed-forward neural networks is very confusing and I failed the quiz o |
| TCK-00064 | LRN-1064 | Sohag | RNN sequence modeling | urgent | -0.445 | churn_signal:failed the quiz | The RNN sequence modeling week is very confusing and I failed the quiz |
| TCK-00089 | LRN-1089 | Cairo | LSTM forget gates | urgent | -0.445 | churn_signal:failed the quiz | LSTM forget gates is very confusing and I failed the quiz on Nov 9. |
| TCK-00114 | LRN-1114 | Assiut | Gensim Word2Vec | urgent | -0.445 | churn_signal:failed the quiz | Gensim Word2Vec is very confusing and I failed the quiz on Nov 16. |
| TCK-00243 | LRN-1243 | Cairo | backpropagation | urgent | -0.445 | churn_signal:failed the quiz | The backpropagation lecture is very confusing and I failed the quiz on |
| TCK-00392 | LRN-1392 | Cairo | n8n automation | urgent | -0.445 | churn_signal:failed the quiz | The n8n automation workshop is very confusing and I failed the quiz on |
| TCK-00394 | LRN-1394 | Ismailia | n8n automation | urgent | -0.445 | churn_signal:failed the quiz | The n8n automation workshop is very confusing and I failed the quiz on |
| TCK-00431 | LRN-1431 | Damanhur | NLTK preprocessing | urgent | -0.445 | churn_signal:failed the quiz | The NLTK preprocessing module is very confusing and I failed the quiz  |
| TCK-00437 | LRN-1437 | Sohag | Retrieval-Augmented Generation | urgent | -0.445 | churn_signal:failed the quiz | The Retrieval-Augmented Generation session is very confusing and I fai |
| TCK-00453 | LRN-1453 | Minya | feed-forward neural networks | urgent | -0.445 | churn_signal:failed the quiz | Feed-forward neural networks is very confusing and I failed the quiz o |

_25 rows, first 12 shown._

## Q8. The historical interaction log for one learner.

| occurred_at | source | module_name | polarity | routed_to | body_preview |
|---|---|---|---|---|---|
| None | forum | PyTorch tensors | None | None | I am struggling a bit with PyTorch tensors. The module on Oct 12 was too fast for me. |
| 2026-11-11 09:07:00 | ticket | PyTorch tensors | 0.2 | human_operator | I am struggling a bit with PyTorch tensors. The module on Oct 12 was too fast for me. |

## Q9. Week-on-week score movement with a window function.

| learner_id | week_no | previous_score | score | delta | declined |
|---|---|---|---|---|---|
| LRN-1001 | 2 | 85.0 | 80.0 | -5.0 | 1 |
| LRN-1001 | 3 | 80.0 | 75.0 | -5.0 | 1 |
| LRN-1001 | 4 | 75.0 | 70.0 | -5.0 | 1 |
| LRN-1001 | 5 | 70.0 | 60.0 | -10.0 | 1 |
| LRN-1002 | 2 | 95.0 | 92.0 | -3.0 | 1 |
| LRN-1002 | 3 | 92.0 | 98.0 | 6.0 | 0 |
| LRN-1002 | 4 | 98.0 | 95.0 | -3.0 | 1 |
| LRN-1002 | 5 | 95.0 | 100.0 | 5.0 | 0 |
| LRN-1003 | 2 | 40.0 | 30.0 | -10.0 | 1 |
| LRN-1003 | 3 | 30.0 | None | None | 0 |
| LRN-1004 | 2 | 78.0 | None | None | 0 |
| LRN-1004 | 4 | 82.0 | 79.0 | -3.0 | 1 |

_30 rows, first 12 shown._

## Q10. Learners in decline, ranked. The operational shortlist.

| learner_id | display_city | decline_weeks | worst_score | status | escalations |
|---|---|---|---|---|---|
| LRN-1957 | Minya | 4 | 2.0 | dropped | 1 |
| LRN-2151 | Fayoum | 4 | 25.0 | dropped | 1 |
| LRN-2778 | Alexandria | 4 | 25.0 | dropped | 1 |
| LRN-2450 | Tanta | 4 | 27.0 | dropped | 1 |
| LRN-1180 | Cairo | 4 | 29.0 | dropped | 1 |
| LRN-2150 | Beni Suef | 4 | 34.0 | dropped | 0 |
| LRN-1005 | Assiut | 4 | 35.0 | dropped | 1 |
| LRN-2843 | Suez | 4 | 37.0 | dropped | 1 |
| LRN-1686 | Alexandria | 4 | 38.0 | dropped | 1 |
| LRN-2871 | Damietta | 4 | 39.0 | dropped | 0 |
| LRN-1214 | Assiut | 4 | 43.0 | dropped | 1 |
| LRN-2085 | Mansoura | 4 | 44.0 | dropped | 1 |

_25 rows, first 12 shown._

## Q11. Which modules generate the escalation-worthy language.

| module_name | reasons | escalated_tickets |
|---|---|---|
| Gensim Word2Vec | churn_signal:failed the quiz,churn_signal:none of the code,churn_signal:thinking of quitting,churn_signal:completely lost,negative_and_blocked | 34 |
| backpropagation | negative_and_blocked,churn_signal:thinking of quitting,churn_signal:failed the quiz,churn_signal:completely lost,churn_signal:none of the code | 27 |
| gradient descent | churn_signal:completely lost,negative_and_blocked,churn_signal:none of the code,churn_signal:thinking of quitting,churn_signal:failed the quiz | 26 |
| feed-forward neural networks | churn_signal:failed the quiz,churn_signal:thinking of quitting,churn_signal:completely lost,negative_and_blocked,churn_signal:none of the code | 25 |
| NLTK preprocessing | negative_and_blocked,churn_signal:none of the code,churn_signal:failed the quiz,churn_signal:thinking of quitting,churn_signal:completely lost | 24 |
| n8n automation | churn_signal:none of the code,churn_signal:thinking of quitting,churn_signal:failed the quiz,negative_and_blocked,churn_signal:completely lost | 22 |
| SQL Advanced joins | churn_signal:completely lost,churn_signal:thinking of quitting,churn_signal:none of the code,churn_signal:failed the quiz | 20 |
| RNN sequence modeling | churn_signal:failed the quiz,negative_and_blocked,churn_signal:completely lost,churn_signal:none of the code,churn_signal:thinking of quitting | 20 |
| Matplotlib visualization | churn_signal:completely lost,churn_signal:failed the quiz,churn_signal:thinking of quitting,churn_signal:none of the code,negative_and_blocked | 20 |
| spaCy Named Entity Recognition | churn_signal:none of the code,churn_signal:thinking of quitting,churn_signal:completely lost,churn_signal:failed the quiz,negative_and_blocked | 19 |
| pandas data cleaning | negative_and_blocked,churn_signal:none of the code,churn_signal:completely lost,churn_signal:failed the quiz,churn_signal:thinking of quitting | 18 |
| TextBlob sentiment analysis | negative_and_blocked,churn_signal:completely lost,churn_signal:none of the code,churn_signal:failed the quiz,churn_signal:thinking of quitting | 17 |

_17 rows, first 12 shown._

## Q12. Entity coverage from the NLP layer.

| tickets | with_module | with_date | with_both |
|---|---|---|---|
| 2000 | 1988 | 1982 | 1980 |

## Q13. Engagement gap between learners who left and learners who stayed.

| status | learners | mean_score | pct_assessments_missed |
|---|---|---|---|
| completed | 1576 | 79.06 | 4.19 |
| dropped | 424 | 51.68 | 36.51 |

## Q14. City benchmark against the national rate, with a variance flag.

| city | governorate | learners | dropout_pct | gap_vs_national_pp | verdict |
|---|---|---|---|---|---|
| Damietta | Damietta | 53 | 30.19 | 8.99 | small sample |
| Beni Suef | Beni Suef | 62 | 27.42 | 6.22 | above national |
| Ismailia | Ismailia | 67 | 26.87 | 5.67 | above national |
| Damanhur | Beheira | 27 | 25.93 | 4.73 | small sample |
| Zagazig | Sharqia | 77 | 24.68 | 3.48 | in line |
| Port Said | Port Said | 74 | 24.32 | 3.12 | in line |
| Minya | Minya | 80 | 23.75 | 2.55 | in line |
| Assiut | Assiut | 106 | 23.58 | 2.38 | in line |
| Alexandria | Alexandria | 216 | 23.15 | 1.95 | in line |
| Tanta | Gharbia | 89 | 22.47 | 1.27 | in line |
| Sohag | Sohag | 59 | 22.03 | 0.83 | small sample |
| Giza | Giza | 222 | 20.72 | -0.48 | in line |

_18 rows, first 12 shown._
