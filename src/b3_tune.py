""" step 3: tune logistic regeression and random Forest with 5- fold cross validation"""
import os
import joblib
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold

from b_common import CATEGORICAL, NUMERIC, TARGET, build_table, make_pipeline, split

os.makedirs("outputs", exist_ok=True)
train, val, test= split(build_table())
X_train,y_train=train[NUMERIC + CATEGORICAL], train[TARGET]

cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42)


def tune(name, pipeline, grid):
    search=GridSearchCV(pipeline, grid, scoring="f1", cv=cv)
    search.fit(X_train, y_train)
    n_combos= len(search.cv_results_["params"])
    best=search.best_index_
    print(f"\n{name}")
    print(f"  combinations: {n_combos}, model fits: {n_combos * cv.get_n_splits()}")
    print(f"  best parameters: {search.best_params_}")
    print(f"  best mean CV F1: {search.cv_results_['mean_test_score'][best]:.3f} "
          f"(std {search.cv_results_['std_test_score'][best]:.3f})")
    return search

lr_search=tune("Logistic regression", 
               make_pipeline(LogisticRegression(max_iter=1000)),
               {"model__C": [0.01, 0.1, 1, 10, 100]})

for c, m, s in zip([0.01, 0.1, 1, 10, 100], lr_search.cv_results_["mean_test_score"], lr_search.cv_results_["std_test_score"]):
    print(f"    C={c:<6} CV F1 {m:.3f} (std {s:.3f})")

rf_search = tune("Random forest",
                 make_pipeline(RandomForestClassifier(random_state=42)),
                 {"model__n_estimators": [50, 100, 150],
                  "model__max_depth": [3, 4, 5, 6, 8],
                  "model__max_features": [3, 4, 5]})

#GridSearchCV refits the best setting on all training rows; save both for the next step
joblib.dump(lr_search.best_estimator_, "outputs/tuned_lr.joblib")
joblib.dump(rf_search.best_estimator_, "outputs/tuned_rf.joblib")
print("\nSaved outputs/tuned_lr.joblib and outputs/tuned_rf.joblib")

