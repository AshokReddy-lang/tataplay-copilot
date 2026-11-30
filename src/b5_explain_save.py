"""Step -5 : explain both models, save the selected pipeline, write the scores
"""

import json
import joblib
import numpy as np
import pandas as pd

from b_common  import CATEGORICAL,NUMERIC, TARGET, build_table, split

train, val, test=split(build_table())
FEATURES= NUMERIC + CATEGORICAL
rf=joblib.load("outputs/tuned_rf.joblib")
lr=joblib.load("outputs/tuned_lr.joblib")

# random forest importances and logistic-regression signs
rf_names=rf.named_steps["prep"].get_feature_names_out()
importances=pd.Series(rf.named_steps["model"].feature_importances_,index=rf_names)
print("Top 5 random-forest features:")
print(importances.sort_values(ascending=False).head(5).round(3).to_string())

lr_names = lr.named_steps["prep"].get_feature_names_out()
coefs = pd.Series(lr.named_steps["model"].coef_[0], index=lr_names)
print("\nLogistic-regression coefficients (selected features):")
print(coefs[["num__support_calls_90d", "num__tenure_months", "num__n_failed_6m",
             "num__recency_days"]].round(2).to_string())

#save the selected pipeline reload it, check predicitons are identical
with open("outputs/selected_model.json") as f:
    selection = json.load(f)
model = rf if selection["model"] == "random_forest" else lr
threshold = selection["threshold"]

before = (model.predict_proba(test[FEATURES])[:, 1] >= threshold).astype(int)
joblib.dump(model, "outputs/churn_model.joblib")
reloaded = joblib.load("outputs/churn_model.joblib")
proba = reloaded.predict_proba(test[FEATURES])[:, 1]
after = (proba >= threshold).astype(int)
print(f"\nSaved outputs/churn_model.joblib ({selection['model']}, threshold {threshold})")
print("Reloaded model reproduces the test predictions exactly:", bool(np.array_equal(before, after)))

# ---- (c) one row per test subscriber
scores = pd.DataFrame({"subscriber_id": test["subscriber_id"].values,
                       "churn_probability": proba.round(4),
                       "churned": test[TARGET].values})
scores.to_csv("outputs/test_scores.csv", index=False)
print(f"Saved outputs/test_scores.csv: {len(scores)} rows, columns {list(scores.columns)}")
