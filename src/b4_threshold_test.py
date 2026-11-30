"""Part B - Step 4: choose each model's alert threshold by cost on the VALIDATION set,
pick one model by validation cost, and only then evaluate once on the TEST set.
Run from the project root (after b3):  python src/b4_threshold_test.py
Writes: outputs/selected_model.json (which model and threshold were chosen)"""
import json
import joblib
import numpy as np
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from b_common import CATEGORICAL, COST_MISS, COST_OFFER, NUMERIC, TARGET, build_table, cost, split

train, val, test = split(build_table())
FEATURES = NUMERIC + CATEGORICAL
models = {"random_forest": joblib.load("outputs/tuned_rf.joblib"),
          "logistic_regression": joblib.load("outputs/tuned_lr.joblib")}
thresholds = np.round(np.arange(0.10, 0.901, 0.05), 2)

# ---- 1. threshold search on the validation set only
chosen = {}
for name, model in models.items():
    p_val = model.predict_proba(val[FEATURES])[:, 1]
    costs = [cost(val[TARGET], (p_val >= t).astype(int)) for t in thresholds]
    best = int(np.argmin(costs))
    chosen[name] = {"threshold": float(thresholds[best]), "val_cost": costs[best]}
    print(f"\n{name}: validation cost by threshold")
    print("  " + "  ".join(f"{t:.2f}:{c:,}" for t, c in zip(thresholds, costs)))
    print(f"  cheapest threshold {thresholds[best]:.2f}, validation cost INR {costs[best]:,}")

# ---- 2. choose the model by VALIDATION cost (not by the test result)
selected = min(chosen, key=lambda n: chosen[n]["val_cost"])
print(f"\nSelected by validation cost: {selected} "
      f"(threshold {chosen[selected]['threshold']:.2f})")

# ---- 3. only now: evaluate both models once on the test set
n_churn_test = int(test[TARGET].sum())
no_action = COST_MISS * n_churn_test
offer_all = COST_OFFER * (len(test) - n_churn_test)
print(f"\nTest set: {len(test)} rows, {n_churn_test} churners")
print(f"Reference policies: no action INR {no_action:,}, offer everybody INR {offer_all:,}")

for name, model in models.items():
    t = chosen[name]["threshold"]
    pred = (model.predict_proba(test[FEATURES])[:, 1] >= t).astype(int)
    tn, fp, fn, tp = confusion_matrix(test[TARGET], pred).ravel()
    c = cost(test[TARGET], pred)
    chosen[name].update({"test_cost": c, "recall": recall_score(test[TARGET], pred),
                         "f1": f1_score(test[TARGET], pred)})
    print(f"\n{name} at threshold {t:.2f}")
    print(f"  TN {tn}, FP {fp}, FN {fn}, TP {tp}")
    print(f"  precision {precision_score(test[TARGET], pred):.3f}, "
          f"recall {chosen[name]['recall']:.3f}, F1 {chosen[name]['f1']:.3f}")
    print(f"  cost INR {c:,} ({c / no_action * 100:.0f}% of no-action)")

# ---- 4. check the selected model against the three bars
s = chosen[selected]
print(f"\nBars for {selected}:")
print(f"  cost <= INR {0.6 * no_action:,.0f}: {s['test_cost'] <= 0.6 * no_action}")
print(f"  recall >= 0.55           : {s['recall'] >= 0.55}")
print(f"  F1 >= 0.50               : {s['f1'] >= 0.50}")

with open("outputs/selected_model.json", "w") as f:
    json.dump({"model": selected, "threshold": s["threshold"]}, f, indent=2)
print("\nSaved outputs/selected_model.json")