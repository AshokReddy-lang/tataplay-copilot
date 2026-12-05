# Tata Play Subscriber Retention & Support Copilot

## Overview

This project is an internal tool for the Tata Play retention and support teams. It is built in four parts that feed into each other. Part A cleans the raw exports and stores them in a SQLite database. Part B predicts which subscribers will cancel next month. Part C groups subscribers into segments and ranks them by revenue at risk. Part D adds language-model tools for support tickets, policy questions and retention briefs.

All data is synthetic and is created by `generate_data.py`. Every language-model call goes through the offline `mock_llm.py`, so no API key or paid service is needed.

## Reproduce

1. 'py -3.11 -m venv .venv'
2. `.venv\Scripts\activate` (on Mac/Linux: `source .venv/bin/activate`)
3. `pip install -r requirements.txt`
4. `python generate_data.py`
5. `python src/a1_audit.py`
6. `python src/a2_clean_subscribers.py`
7. `python src/a3_recharges.py`
8. `python src/a4_database_queries.py`
9. `python src/b1_frame_split_leakage.py`
10. `python src/b2_preprocess_baseline.py`
11. `python src/b3_tune.py`
12. `python src/b4_threshold_test.py`
13. `python src/b5_explain_save.py`
14. `python src/c1_segments.py`
15. `python src/c2_spend_model.py`
16. `python src/c3_revenue_risk.py`

## Part A

The four scripts in `src/` (a1 to a4) audit the raw files, clean them, save the clean tables and build the database. The SQL lives in `sql/queries.sql` and is run from `a4_database_queries.py`.

Files produced: `data/clean/subscribers.csv`, `data/clean/recharges.csv`, `data/clean/plans.csv` and `data/tataplay.db`.

I used Python 3.11 with pandas 3.1.1 and numpy 2.4.6. The full list of versions is in `requirements.txt`.

### Audit of the raw files

**subscribers.csv** has 2,415 rows and 17 columns. Data type and missing values for each column:

- subscriber_id: str, 0 missing (0.00%)
- city: str, 0 missing (0.00%)
- plan_id: str, 0 missing (0.00%)
- tenure_months: int64, 0 missing (0.00%)
- age: float64, 99 missing (4.10%)
- payment_mode: str, 116 missing (4.80%)
- auto_renew: str, 0 missing (0.00%)
- add_on_count: int64, 0 missing (0.00%)
- monthly_recharge_inr: int64, 0 missing (0.00%)
- hours_watched_per_week: float64, 0 missing (0.00%)
- hd_hours_per_week: float64, 0 missing (0.00%)
- sports_hours_per_week: float64, 0 missing (0.00%)
- channels_watched: int64, 0 missing (0.00%)
- support_calls_90d: int64, 0 missing (0.00%)
- closure_request_logged: str, 0 missing (0.00%)
- next_cycle_recharge_inr: float64, 516 missing (21.37%)
- churned: int64, 0 missing (0.00%)

Problems found in subscribers.csv:

- 15 rows are exact duplicates, so there are only 2,400 distinct subscriber IDs.
- 99 ages are blank and 6 more are impossible (outside 10 to 100).
- 116 payment modes are blank.
- City is written in 22 different ways for only 7 real cities.
- auto_renew is written in 6 different ways (Yes, yes, Y, No, no, N).
- next_cycle_recharge_inr is blank for 516 rows. This is expected, because these are the subscribers who left.

**recharges.csv** has 13,055 rows and 6 columns. All six columns (recharge_id, subscriber_id, recharge_date, amount_inr, status, channel) are read as str and none has missing values (0.00%).

Problems found in recharges.csv:

- 60 rows are exact duplicates, leaving 12,995 distinct recharge IDs.
- 366 amounts are not plain numbers (they look like "INR 498").
- status is written in 6 different ways (success, Success, SUCCESS, failed, FAILED, pending).
- 10 rows belong to subscriber IDs that do not exist in subscribers.csv.

### Cleaning rules

Subscribers (`a2_clean_subscribers.py`):

1. Removed exact duplicate rows. 15 rows were removed and 2,400 remain.
2. Standardised city. I trimmed spaces, ignored case and mapped the old names (Bangalore to Bengaluru, Bombay to Mumbai, Madras to Chennai, Calcutta to Kolkata, New Delhi to Delhi, Hyd to Hyderabad). This changed 892 values and left exactly 7 cities.
3. Mapped auto_renew to Yes or No. This changed 695 values.
4. Turned every age outside 10 to 100 into a missing value. This affected 6 values.

Recharges (`a3_recharges.py`):

5. Removed exact duplicate rows. 60 rows were removed and 12,995 remain.
6. Removed rows whose subscriber does not exist. 10 rows were removed and 12,985 remain.
7. Lower-cased status. This changed 5,099 values.
8. Converted amount_inr to numbers. Where it could not be converted, I rebuilt it from that subscriber's monthly_recharge_inr. 364 amounts were rebuilt. (The audit found 366, but 2 of them were in rows already removed by rules 5 and 6.)
9. Parsed recharge_date as a date. All 12,985 dates parsed, from 2025-10-01 to 2026-03-28.

Plans: copied unchanged.

**No missing values were filled in Part A.** After cleaning, 104 ages and 114 payment modes are still blank, and I left them that way on purpose. Filling them belongs inside the Part B pipeline, after the train/test split. If I filled them here using the whole dataset, information from the test rows would leak into training.

### Results after cleaning

Subscribers per city: Mumbai 524, Delhi 436, Chennai 391, Bengaluru 386, Hyderabad 262, Pune 245, Kolkata 156.

- auto_renew: 1,355 No and 1,045 Yes.
- Still missing: 104 ages and 114 payment modes.
- 514 subscribers churned, which is 21.42% of 2,400.
- Recharge status: 11,442 success, 1,422 failed, 121 pending.
- Total amount from successful recharges: INR 6,457,573.

### SQL queries

The four queries are in `sql/queries.sql`. They run on `data/tataplay.db` and use only successful recharges.

**Q1: Revenue by plan** (total revenue in INR / average recharge in INR / number of subscribers)

1. Premium: 1,471,199 / 860.35 / 339
2. Standard: 1,323,622 / 492.60 / 559
3. Standard HD: 1,283,471 / 645.61 / 407
4. Premium Plus: 1,262,398 / 1,075.30 / 228
5. Basic: 782,554 / 326.61 / 493
6. Basic Lite: 334,329 / 224.83 / 298

I checked the Premium row with a pandas groupby and got the same answer: revenue 1,471,199, average 860.35 and 339 subscribers.

**Q2: Subscribers who never had a successful recharge**

76 subscribers have no successful recharge, and 68 of them have tenure_months = 0 (they joined too recently to have paid yet).

An INNER JOIN only returns subscribers who have at least one matching successful recharge, so these 76 would simply disappear from the result without any error or warning. A LEFT JOIN keeps every subscriber and puts NULL where there is no recharge, which is how the query can find them with `IS NULL`.

**Q3: Ranking within each city**

Number of subscribers with RANK() = 1 in each city: Bengaluru 10, Chennai 10, Delhi 5, Hyderabad 5, Kolkata 2, Mumbai 6, Pune 4. ROW_NUMBER() = 1 always gives exactly one subscriber per city.

The first four rows for Kolkata (total INR; RANK / DENSE_RANK / ROW_NUMBER):

- TP00074: 6,876; 1 / 1 / 1
- TP00917: 6,876; 1 / 1 / 2
- TP00143: 6,582; 3 / 2 / 3
- TP01355: 6,582; 3 / 2 / 4

For "the top spender per city" I would use RANK() = 1. It keeps everyone who is tied for the highest total, and because it skips numbers after a tie, a "top N" list never has more than N places. ROW_NUMBER() would drop one of two tied top spenders (TP00917 in Kolkata, for example), and DENSE_RANK() does not skip numbers, so its "top N" lists would include extra people.

**Q4: Running total for TP00010**

TP00010 has 5 successful recharges of INR 498 each:

- R000053 on 2025-10-15: running total 498
- R000055 on 2025-12-15: running total 996
- R000056 on 2026-01-15: running total 1,494
- R000057 on 2026-02-15: running total 1,992
- R000058 on 2026-03-13: running total 2,490

The running total ends at INR 2,490.

## Part B

The Part B scripts are `src/b1_frame_split_leakage.py` to `src/b5_explain_save.py`. They share one helper file, `src/b_common.py`, which builds the modelling table, makes the split and defines the preprocessing, so every script works on exactly the same rows. Part B reads `data/clean/subscribers.csv` and `data/clean/recharges.csv` from Part A. I used scikit-learn 1.9.1 and joblib 1.6.0.

Files produced: `outputs/churn_model.joblib` and `outputs/test_scores.csv`. Two helper files are also written along the way: `outputs/tuned_lr.joblib` and `outputs/tuned_rf.joblib` (the two tuned models from b3), and `outputs/selected_model.json` (the chosen model and its threshold from b4).

### Framing the problem

| Question | Answer |
|---|---|
| What decision does the prediction drive? | Which subscribers the retention desk should contact with a retention offer before April 2026. |
| Who acts, and what do they do differently? | The retention desk. Instead of waiting for closure requests, they call the flagged subscribers first and offer a deal. |
| What is the exact target column? | `churned` (1 if the subscriber cancelled in April 2026, otherwise 0). |
| Is the target a number, a category or absent? | A category with two classes (churn / stay), so this is binary classification. |
| What does a wrong prediction cost? | Missing a subscriber who then leaves costs INR 1,200 in lost revenue. Offering a deal to someone who would have stayed costs INR 300. |

Class balance: 514 of the 2,400 subscribers churned, which is 21.42%. Because only about one in five leaves, accuracy on its own is misleading, so I report the churn-class F1 and the money cost.

### Modelling table and split

I added three features from the clean recharges, all counted as of 2026-03-31:

- `n_success_6m`: number of successful recharges
- `n_failed_6m`: number of failed recharges
- `recency_days`: days from 2026-03-31 back to the last successful recharge

Subscribers with no recharge rows get 0 for both counts. `recency_days` is left missing when there was never a successful recharge, which happens for 76 subscribers (the same 76 found in Part A, Q2).

The model uses 12 numeric features (tenure_months, age, add_on_count, monthly_recharge_inr, hours_watched_per_week, hd_hours_per_week, sports_hours_per_week, channels_watched, support_calls_90d, n_success_6m, n_failed_6m, recency_days) and 4 categorical features (city, plan_id, payment_mode, auto_renew).

I split the data three ways with stratification and random_state=42:

- Train: 1,440 rows, 308 churners
- Validation: 480 rows, 103 churners
- Test: 480 rows, 103 churners

The training set is for fitting models and the preprocessing, the validation set is for comparing models and choosing the alert threshold, and the test set is used only once, at the very end, to report the final result of the model I had already chosen.

### Leakage

Two columns would not exist on 2026-03-31, when the prediction is made: `closure_request_logged` (it is recorded while the subscriber is already leaving in April) and `next_cycle_recharge_inr` (it is only known after the next cycle has finished). Neither of them is used as a feature in any model.

To show the damage, I trained the same random forest (100 trees, random_state=42) twice and scored it on the validation set:

- With the two leaky columns: accuracy 0.983, churn F1 0.961
- Without them: accuracy 0.823, churn F1 0.514

The leaky model looks almost perfect only because those columns already contain the answer: a closure request or a blank next-cycle amount simply records that the subscriber left. On 2026-03-31 neither value exists yet, so the model could not be used in practice, and by the time a closure request appears it is too late for the retention desk to act.

### Preprocessing without leakage

One ColumnTransformer handles all the preparation. Numeric columns are filled with the median and then scaled with StandardScaler. Categorical columns are filled with the most frequent value and then one-hot encoded (unknown categories are ignored). It is fitted on the training rows only, and every model below is a Pipeline that contains it, so each fit learns its statistics only from the rows it is trained on.

- Output columns after the transform: 31
- Median age learned by the imputer: 38.0
- Mean of tenure_months learned by the scaler: 22.65 (training rows) compared with 22.46 (all 2,400 rows)
- Missing values left after the transform: 0 (checked in code)

The two means differ because the scaler only ever saw the 1,440 training rows. That is exactly what we want, since the validation and test rows must not influence anything the model learns.

### Baseline, simple models and overfitting

All scores are on the validation set.

- Majority-class baseline (always predicts "stays"): accuracy 0.785, churn F1 0.000. It looks accurate but never catches a single churner.
- Logistic regression (max_iter=1000): accuracy 0.833, precision 0.646, recall 0.495, F1 0.560.
- Decision tree with no depth limit: training accuracy 1.000, validation F1 0.459.
- Random forest (100 trees): training accuracy 1.000, validation F1 0.514.

Decision tree depth sweep (training accuracy / validation churn F1):

- Depth 1: 0.815 / 0.434
- Depth 2: 0.832 / 0.413
- Depth 3: 0.839 / 0.408
- Depth 4: 0.844 / 0.422
- Depth 5: 0.863 / 0.529
- Depth 6: 0.883 / 0.545 (best)
- Depth 7: 0.908 / 0.488
- Depth 8: 0.924 / 0.489
- Depth 9: 0.944 / 0.468
- Depth 10: 0.957 / 0.440

As the tree gets deeper, the training accuracy keeps going up while the validation F1 peaks at depth 6 and then drops, so the growing gap shows the tree memorising the training rows rather than learning patterns that carry over to new subscribers. A tree grows greedily, picking the best split at each step with no look-ahead, so if it is allowed to keep going it ends up splitting on noise until almost every training row has its own leaf.

### Tuning with cross-validation

Both searches use StratifiedKFold (5 folds, shuffle, random_state=42) and GridSearchCV with scoring="f1", on the training rows only.

Logistic regression, C in {0.01, 0.1, 1, 10, 100}: 5 combinations and 25 model fits. The best was C=100, with a mean CV F1 of 0.507 (std 0.035). Every C from 0.1 upwards was within 0.01 of the best (C=0.1: 0.500, C=1: 0.503, C=10: 0.505), and only C=0.01 was clearly worse (0.415).

Random forest, n_estimators in {50, 100, 150}, max_depth in {3, 4, 5, 6, 8} and max_features in {3, 4, 5}: 45 combinations, and with 5 folds that is 225 model fits behind the scenes. The best was max_depth=8, max_features=5 and n_estimators=100, with a mean CV F1 of 0.439 (std 0.061).

Logistic regression is the more consistent model: its F1 varies about half as much from fold to fold (std 0.035 against 0.061). That matters because a steadier score is more likely to hold up on subscribers the model has never seen, while a model with a wide spread can do well on one slice of data and noticeably worse on the next.

### Choosing the alert threshold by cost

For each tuned model I took the churn probabilities on the validation set and tried every threshold from 0.10 to 0.90 in steps of 0.05. The cost of a threshold is 1,200 × (missed churners) + 300 × (needless offers).

- Random forest: the cheapest threshold is 0.30, with a validation cost of INR 53,100.
- Logistic regression: the cheapest threshold is 0.20, with a validation cost of INR 56,400.

Both thresholds are well below the default 0.5, because missing a churner costs four times as much as a needless offer, so it pays to flag more people.

### Model choice

I chose the random forest at threshold 0.30, because it had the lower cost on the validation set (INR 53,100 against INR 56,400), and I made this choice before looking at the test set. The logistic regression is easier to explain to the retention desk, since each coefficient says directly whether a feature pushes risk up or down, and it was also more stable across folds. However, the random forest's feature importances still tell a clear story (support calls, time since the last payment and tenure matter most), which the desk can follow without seeing the maths. Because the goal is to save money, I went with the model that was cheaper on data it had not been trained on, and I keep the logistic regression as an explainable cross-check.

### Final result on the test set (used once)

Reference policies on the test set (480 subscribers, 103 churners):

- No action: 103 × 1,200 = INR 123,600
- Offer everybody: 377 × 300 = INR 113,100

Random forest at threshold 0.30 (the selected model):

- True negatives 310, false positives 67, false negatives 29, true positives 74
- Precision 0.525, recall 0.718, F1 0.607
- Cost INR 54,900, which is 44% of the no-action cost

Logistic regression at threshold 0.20 (for comparison):

- True negatives 275, false positives 102, false negatives 17, true positives 86
- Precision 0.457, recall 0.835, F1 0.591
- Cost INR 51,000, which is 41% of the no-action cost

The selected random forest passes all three bars: its cost (INR 54,900) is below 60% of the no-action cost (INR 74,160), its recall is 0.718 (at least 0.55), and its F1 is 0.607 (at least 0.50). The logistic regression happened to be slightly cheaper on the test set, but I did not switch models because of that, since choosing by the test result would turn the test set into another validation set.

### What drives churn

Top five random-forest features by importance:

1. support_calls_90d: 0.196
2. recency_days: 0.091
3. tenure_months: 0.082
4. n_success_6m: 0.079
5. hd_hours_per_week: 0.067

Signs of the logistic-regression coefficients, with a business reading:

- support_calls_90d is positive (+1.07): subscribers who keep calling support have unresolved problems and are much more likely to leave.
- tenure_months is negative (−0.51): long-standing subscribers are more loyal and less likely to cancel.
- n_failed_6m is positive (+0.21): failed recharges interrupt the service and push people towards leaving.
- recency_days is positive (+0.27): the longer it has been since the last successful payment, the more likely the subscriber is already drifting away.

### Saving and scoring

The selected pipeline (preprocessing plus the random forest) is saved with joblib to `outputs/churn_model.joblib`. I reloaded it with joblib.load and checked that it gives exactly the same test predictions as before saving, which it does.

`outputs/test_scores.csv` has one row for each of the 480 test subscribers, with the columns subscriber_id, churn_probability and churned. Part C uses this file.

### How the three sets were used

No imputer, scaler, encoder or threshold search ever saw the test rows. The sets were used in this order:

1. Training set (1,440 rows): fitting the preprocessing and every model, and all cross-validation for the grid searches.
2. Validation set (480 rows): the leakage experiment, the baseline and simple-model comparison, the depth sweep, the threshold search and the choice of model.
3. Test set (480 rows): used once, after the model and threshold were fixed, to report the final counts, precision, recall, F1 and cost.

## Part C

The Part C scripts are `src/c1_segments.py`, `src/c2_spend_model.py` and `src/c3_revenue_risk.py`. They read `data/clean/subscribers.csv` from Part A and `outputs/test_scores.csv` from Part B.

Files produced: `outputs/segments.csv` (2,400 rows) and `outputs/retention_priority.csv` (15 rows). A helper file, `outputs/spend_ridge.joblib` (the best Ridge pipeline from c2), is also saved so that c3 can use it.

### Segments with K-means

I clustered all 2,400 subscribers on three columns, tenure_months, hours_watched_per_week and monthly_recharge_inr, after standardising them with StandardScaler so that no column dominates the distances just because its numbers are bigger. For each K I fitted KMeans(n_clusters=K, n_init=10, random_state=42).

Inertia / silhouette score for each K:

- K=2: 3728.2 / 0.420
- K=3: 2813.0 / 0.346
- K=4: 2193.9 / 0.340
- K=5: 1781.1 / 0.343
- K=6: 1502.5 / 0.344
- K=7: 1292.8 / 0.364
- K=8: 1191.4 / 0.336

Inertia drops steeply up to K=4 (by about 915 and then 619) and after that each extra cluster saves less and less, so the elbow is around K=4. Between K=3, 4 and 5 the silhouette scores are almost the same (0.346, 0.340, 0.343), so they do not separate the choices. I chose K=4 because it sits at the elbow and gives four groups that are easy to explain to the business: a premium group, a budget group, a loyal middle group and a group of new subscribers who leave often.

K=8 always has lower inertia than K=2 because every extra centroid can only bring points closer to their nearest centre, so inertia keeps falling as K grows and would reach zero with one cluster per subscriber. K=2 has the best silhouette here because splitting the data into two big halves gives very clearly separated groups, but two groups are too coarse to act on. So neither number alone picks K: inertia always prefers more clusters and silhouette here prefers the fewest, which is why I combined the elbow, the silhouette and whether the groups make business sense.

### Segment profiles (K=4)

The segment numbers are only labels and have no order. The churn label was used only to describe the segments after they were built, never to build them.

- **Segment 2: Premium Binge Watchers.** 480 subscribers, mean tenure 34.2 months, 33.6 hours a week, mean monthly recharge INR 942, churn 10.6%. Highest spend, so this is the Premium segment. Action: protect them with priority technician visits and early access to new sports and HD packs.
- **Segment 1: Loyal Regular Viewers.** 543 subscribers, mean tenure 34.2 months, 22.2 hours a week, mean monthly recharge INR 560, churn 13.4%. Action: reward loyalty with a renewal discount and suggest an HD upgrade.
- **Segment 0: Light Budget Viewers.** 593 subscribers, mean tenure 23.6 months, 7.1 hours a week, mean monthly recharge INR 301, churn 22.4%. Action: keep it cheap and simple by promoting the low-cost plans and UPI auto-renew.
- **Segment 3: At-Risk Newcomers.** 784 subscribers, mean tenure 6.3 months, 14.9 hours a week, mean monthly recharge INR 514, churn 32.8%. Highest churn, so this is the At-Risk segment. Action: onboard them with a welcome call in the first months, auto-renew setup and a free add-on trial.

### Assigning a new subscriber by hand

New subscriber: tenure 4 months, 15 hours a week, monthly recharge INR 520. I scaled it with the fitted scaler (giving −1.206, −0.323, −0.143) and computed the Euclidean distance to each of the four centroids:

- Segment 0 (Light Budget Viewers): 1.708
- Segment 1 (Loyal Regular Viewers): 2.094
- Segment 2 (Premium Binge Watchers): 3.117
- Segment 3 (At-Risk Newcomers): 0.153

The nearest centroid is segment 3, At-Risk Newcomers, at distance 0.153, with the next nearest at 1.708. kmeans.predict also returns segment 3, so the hand calculation agrees.

`outputs/segments.csv` holds subscriber_id, segment_id and segment_name for all 2,400 subscribers.

### Collinearity

Correlations between the four viewing columns:

- hours_watched_per_week and hd_hours_per_week: 0.979
- hours_watched_per_week and sports_hours_per_week: 0.947
- hours_watched_per_week and channels_watched: 0.938
- hd_hours_per_week and sports_hours_per_week: 0.927
- hd_hours_per_week and channels_watched: 0.921
- sports_hours_per_week and channels_watched: 0.891 (below the 0.9 line)

The first five pairs are above 0.9, so these columns carry almost the same information.

### Spend model: Linear, Ridge and Lasso

I used only the 1,886 subscribers with churned = 0 (leavers have no next-cycle amount) and predicted next_cycle_recharge_inr from seven features: monthly_recharge_inr, tenure_months, hours_watched_per_week, hd_hours_per_week, sports_hours_per_week, channels_watched and support_calls_90d. With train_test_split(test_size=0.2, random_state=42) this gave 1,508 training rows and 378 test rows. Each model is a pipeline of StandardScaler then the model, and the alpha for Ridge and Lasso was chosen with GridSearchCV(cv=5, scoring="r2") on the training rows over {0.001, 0.01, 0.1, 0.5, 1, 2, 3, 10, 30, 100}.

Results (best alpha; CV R²; test R²; test MAE; test RMSE):

- LinearRegression: no alpha; 0.994; 0.993; INR 20.16; INR 24.70
- Ridge: alpha 0.01; 0.994; 0.993; INR 20.16; INR 24.70
- Lasso (max_iter=10000): alpha 0.1; 0.994; 0.993; INR 20.11; INR 24.65

All three models explain about 99.3% of the variation in next-cycle spend and are off by about INR 20 on average, so for prediction they are equally good.

### What Lasso removes

Lasso set three coefficients to exactly zero: tenure_months, hours_watched_per_week and channels_watched. The remaining coefficients (on standardised data) are monthly_recharge_inr 269.6, hd_hours_per_week 31.0, sports_hours_per_week 23.9 and support_calls_90d −0.9.

When two features carry nearly the same information, Lasso's penalty makes it cheaper to keep one of them with a larger weight than to keep both with smaller weights, so it pushes the redundant one to zero. Total hours and channels watched are almost fully explained by HD and sports hours (correlations above 0.92), so they add nothing new and are the ones dropped, and tenure has almost no effect on next month's spend once the current recharge is known.

### Stability experiment

I took five random 80% subsamples of the training rows (X_train.sample(frac=0.8, random_state=k) for k = 0 to 4), refitted a StandardScaler + LinearRegression pipeline and a StandardScaler + Ridge(alpha=30) pipeline on each, and recorded the coefficient of hours_watched_per_week.

- LinearRegression: −5.73, −1.71, −4.84, −7.74, −4.73; population standard deviation (np.std, ddof=0) 1.95
- Ridge(alpha=30): 13.26, 15.55, 13.58, 13.02, 13.79; population standard deviation (np.std, ddof=0) 0.90

The Ridge coefficient varies less than half as much. When features are strongly correlated, plain linear regression can shift weight between them almost freely, so the coefficient of any single feature changes a lot from one sample to the next and can even have a misleading sign. Individual coefficients should therefore not be read as "the effect" of one feature in that situation, and Ridge's penalty makes them much steadier, even though the predictions of both models are equally good.

### Revenue at risk

For the 480 test subscribers from Part B, I predicted next-cycle recharge with the best Ridge pipeline (for every test subscriber, including those who left) and computed revenue_at_risk_inr = churn_probability × predicted_next_recharge_inr. The 15 subscribers with the highest revenue at risk are written to `outputs/retention_priority.csv` with the columns subscriber_id, churn_probability, predicted_next_recharge_inr, revenue_at_risk_inr, segment_name and churned.

The top 15 (churn probability; predicted next recharge INR; revenue at risk INR; segment; churned):

1. TP00798: 0.8176; 973.55; 795.97; Premium Binge Watchers; 1
2. TP02346: 0.7270; 1,012.06; 735.77; Premium Binge Watchers; 1
3. TP02228: 0.5828; 1,194.10; 695.92; Premium Binge Watchers; 1
4. TP00923: 0.5319; 1,298.76; 690.81; Premium Binge Watchers; 1
5. TP00986: 0.7046; 908.66; 640.24; At-Risk Newcomers; 1
6. TP00453: 0.5758; 1,037.07; 597.14; At-Risk Newcomers; 1
7. TP00061: 0.6887; 866.39; 596.68; At-Risk Newcomers; 1
8. TP01620: 0.6533; 893.39; 583.65; At-Risk Newcomers; 1
9. TP00188: 0.6572; 784.09; 515.30; Loyal Regular Viewers; 1
10. TP02317: 0.4429; 1,116.04; 494.29; Premium Binge Watchers; 1
11. TP01548: 0.3662; 1,320.75; 483.66; Premium Binge Watchers; 0
12. TP01015: 0.4021; 1,195.13; 480.56; Premium Binge Watchers; 0
13. TP00834: 0.6513; 726.82; 473.38; At-Risk Newcomers; 1
14. TP00447: 0.4435; 1,059.25; 469.78; At-Risk Newcomers; 0
15. TP02113: 0.7454; 621.59; 463.33; Loyal Regular Viewers; 1

The total revenue at risk across these 15 subscribers is INR 8,716.48, and 12 of the 15 actually churned, far above the 21% base rate. Ranking by money at risk rather than probability alone puts high-spending Premium subscribers near the top even when their churn probability is moderate.

This list is built from test-set subscribers whose outcome is already known, so it illustrates the method and is not a forward-looking evaluation.

## Part D

## Limitations and Next Steps
