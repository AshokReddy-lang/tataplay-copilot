# training a simple model
import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score,recall_score
from sklearn.tree import DecisionTreeClassifier

from b_common import CATEGORICAL, NUMERIC, TARGET, build_table, make_pipeline, make_preprocessor,split

table=build_table()
train, val, test=split(table)
FEATURES= NUMERIC + CATEGORICAL
X_train, y_train= train[FEATURES], train[TARGET]
X_val, y_val=val[FEATURES], val[TARGET]

# fit the preprocessor on the training data only
prep=make_preprocessor()
X_train_t=prep.fit_transform(X_train)
X_val_t=prep.transform(X_val)

num_imputer=prep.named_transformers_["num"].named_steps["impute"]
num_imputer = prep.named_transformers_["num"].named_steps["impute"]
num_scaler = prep.named_transformers_["num"].named_steps["scale"]
age_median = num_imputer.statistics_[NUMERIC.index("age")]
tenure_mean_train = num_scaler.mean_[NUMERIC.index("tenure_months")]
tenure_mean_full = table["tenure_months"].mean()

print(f"Output columns after preprocessing : {X_train_t.shape[1]}")
print(f"Median age learned by the imputer  : {age_median:.1f}")
print(f"Scaler mean of tenure_months       : {tenure_mean_train:.2f} (training rows)"
      f" vs {tenure_mean_full:.2f} (all 2,400 rows)")
X_val_dense = X_val_t.toarray() if hasattr(X_val_t, "toarray") else X_val_t
X_train_dense = X_train_t.toarray() if hasattr(X_train_t, "toarray") else X_train_t
print("Missing values left after transform:",
      int(np.isnan(X_train_dense).sum() + np.isnan(X_val_dense).sum()))


def scores(model):
    """Fit on train, return train accuracy and validation metrics for the churn class."""
    model.fit(X_train, y_train)
    p_tr, p_val = model.predict(X_train), model.predict(X_val)
    return {"train_acc": accuracy_score(y_train, p_tr),
            "val_acc": accuracy_score(y_val, p_val),
            "precision": precision_score(y_val, p_val, zero_division=0),
            "recall": recall_score(y_val, p_val),
            "f1": f1_score(y_val, p_val)}

base = scores(make_pipeline(DummyClassifier(strategy="most_frequent")))
print(f"\nBaseline (always 'stays'): accuracy {base['val_acc']:.3f}, churn F1 {base['f1']:.3f}")

lr = scores(make_pipeline(LogisticRegression(max_iter=1000)))
print(f"Logistic regression      : accuracy {lr['val_acc']:.3f}, precision {lr['precision']:.3f}, "
      f"recall {lr['recall']:.3f}, F1 {lr['f1']:.3f}")

dt = scores(make_pipeline(DecisionTreeClassifier(random_state=42)))
rf = scores(make_pipeline(RandomForestClassifier(n_estimators=100, random_state=42)))
print(f"Decision tree (no limit) : train accuracy {dt['train_acc']:.3f}, validation F1 {dt['f1']:.3f}")
print(f"Random forest (default)  : train accuracy {rf['train_acc']:.3f}, validation F1 {rf['f1']:.3f}")

# max_depth sweep for the decision tree
print("\nmax_depth  train_acc  val_F1")
for depth in range(1, 11):
    s = scores(make_pipeline(DecisionTreeClassifier(max_depth=depth, random_state=42)))
    print(f"{depth:9d}  {s['train_acc']:9.3f}  {s['f1']:6.3f}")