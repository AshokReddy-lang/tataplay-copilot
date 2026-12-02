""" Step : 2 -->> 
   check the multi collinearity, a spend model with Linear / Ridge / Lasso and a stability test """

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import Lasso, LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV , cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

subs=pd.read_csv("data/clean/subscribers.csv")
# correlation columns
VIEW = ["hours_watched_per_week", "hd_hours_per_week", "sports_hours_per_week", "channels_watched"]
corr=subs[VIEW].corr()
print("Correlation matrix:")
print(corr.round(3).to_string())
print("\nPairs with | correlation| > 0.9:")

for i in range(len(VIEW)):
    for j in range(i + 1, len(VIEW)):
        r=corr.iloc[i,j]
        flag = "  <- above 0.9" if abs(r) > 0.9 else ""
        print(f"  {VIEW[i]} - {VIEW[j]}: {r:.3f}{flag}")

# predict next_cycle recharge for subscribers who stayed
FEATURES = ["monthly_recharge_inr", "tenure_months", "hours_watched_per_week", "hd_hours_per_week",
            "sports_hours_per_week", "channels_watched", "support_calls_90d"]
TARGET="next_cycle_recharge_inr"
stayed=subs[subs["churned"]==0]
X_train, X_test, y_train, y_test=train_test_split(stayed[FEATURES], stayed[TARGET], test_size=0.2, random_state=42)
print(f"\nStayed subscribers: {len(stayed)} -> train {len(X_train)}, test {len(X_test)}")

ALPHAS = [0.001, 0.01, 0.1, 0.5, 1, 2, 3, 10, 30, 100]

def pipe(model):
    return Pipeline([("scale", StandardScaler()), ("model", model)])
linear=pipe(LinearRegression()).fit(X_train,y_train)
linear_cv=cross_val_score(pipe(LinearRegression()), X_train, y_train, cv=5, scoring="r2").mean()

ridge_search = GridSearchCV(pipe(Ridge()), {"model__alpha": ALPHAS}, cv=5, scoring="r2").fit(X_train, y_train)
lasso_search = GridSearchCV(pipe(Lasso(max_iter=10000)), {"model__alpha": ALPHAS}, cv=5,
                            scoring="r2").fit(X_train, y_train)

results = [("LinearRegression", "-", linear_cv, linear),
           ("Ridge", ridge_search.best_params_["model__alpha"], ridge_search.best_score_, ridge_search.best_estimator_),
           ("Lasso", lasso_search.best_params_["model__alpha"], lasso_search.best_score_, lasso_search.best_estimator_)]

print("\nmodel             best_alpha  CV_R2   test_R2  MAE    RMSE")
for name, alpha, cv_r2, model in results:
    pred = model.predict(X_test)
    rmse = np.sqrt(mean_squared_error(y_test, pred))
    print(f"{name:17s} {str(alpha):10s}  {cv_r2:.3f}   {r2_score(y_test, pred):.3f}    "
          f"{mean_absolute_error(y_test, pred):5.2f}  {rmse:5.2f}")

#which cofficients did lasso set to exactly set to exactly zero?
lasso_coef = pd.Series(lasso_search.best_estimator_.named_steps["model"].coef_, index=FEATURES)
print("\nLasso coefficients (standardised features):")
print(lasso_coef.round(3).to_string())
print("Exactly zero:", list(lasso_coef[lasso_coef == 0].index))

#stability : cofficient of hours_watched_per_week over five 80% samples
HOURS = FEATURES.index("hours_watched_per_week")
lin_coefs, ridge_coefs = [], []
for k in range(5):
    Xs = X_train.sample(frac=0.8, random_state=k)
    ys = y_train.loc[Xs.index]
    lin_coefs.append(pipe(LinearRegression()).fit(Xs, ys).named_steps["model"].coef_[HOURS])
    ridge_coefs.append(pipe(Ridge(alpha=30)).fit(Xs, ys).named_steps["model"].coef_[HOURS])

print("\nhours_watched_per_week coefficient across five 80% subsamples:")
print("  LinearRegression:", np.round(lin_coefs, 2))
print("  Ridge(alpha=30)  :", np.round(ridge_coefs, 2))
print(f"  std (ddof=0): linear {np.std(lin_coefs):.2f}, ridge {np.std(ridge_coefs):.2f}")

#save the best Ridge pipeline for the revenue-at-risk step
joblib.dump(ridge_search.best_estimator_, "outputs/spend_ridge.joblib")
print("\nSaved outputs/spend_ridge.joblib")
