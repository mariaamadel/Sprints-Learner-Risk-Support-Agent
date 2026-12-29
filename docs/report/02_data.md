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
