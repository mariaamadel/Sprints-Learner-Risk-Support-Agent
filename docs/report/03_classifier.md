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
