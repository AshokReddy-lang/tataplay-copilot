""" Part-B step 1: class balance, modelling table, three way split and leakge experiment"""
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score

from b_common import CATEGORICAL, LEAKY, NUMERIC, TARGET, build_table, make_pipeline, split

table = build_table()

#class balance
n_churn = table[TARGET].sum()
print(f"Class balance: {n_churn} of {len(table)} churned ({n_churn / len(table) * 100:.2f}%)")

#three recharge features
print(f"\nrecency_days missing for {table['recency_days'].isna().sum()} subscribers")
print(f"{len(NUMERIC)} numeric features, {len(CATEGORICAL)} categorical features")
print(table[["n_success_6m", "n_failed_6m", "recency_days"]].describe().round(2))

#split
train, val, test = split(table)
for name, part in [("train", train), ("validation", val), ("test", test)]:
    print(f"{name:10s}: {len(part)} rows, {part[TARGET].sum()} churners")
#leakage experiment
def run(numeric, categorical):
    model = make_pipeline(RandomForestClassifier(n_estimators=100, random_state=42), numeric, categorical)
    model.fit(train[numeric + categorical], train[TARGET])
    pred = model.predict(val[numeric + categorical])
    return accuracy_score(val[TARGET], pred), f1_score(val[TARGET], pred)


acc_leak, f1_leak = run(NUMERIC + ["next_cycle_recharge_inr"], CATEGORICAL + ["closure_request_logged"])
acc_ok, f1_ok = run(NUMERIC, CATEGORICAL)
print("\nLeakage experiment (validation set):")
print(f"  WITH {LEAKY}: accuracy {acc_leak:.3f}, churn F1 {f1_leak:.3f}")
print(f"  WITHOUT them         : accuracy {acc_ok:.3f}, churn F1 {f1_ok:.3f}")