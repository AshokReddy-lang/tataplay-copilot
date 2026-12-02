""" Step -3 : Revenue at risk for te 480 part B test subscribers, top 15 priority list"""
import joblib
import pandas as pd

FEATURES= ["monthly_recharge_inr", "tenure_months", "hours_watched_per_week", "hd_hours_per_week",
            "sports_hours_per_week", "channels_watched", "support_calls_90d"]

scores= pd.read_csv("outputs/test_scores.csv")
subs=pd.read_csv("data/clean/subscribers.csv")
segments=pd.read_csv("outputs/segments.csv")
ridge=joblib.load("outputs/spend_ridge.joblib")

table=scores.merge(subs[["subscriber_id"] + FEATURES], on="subscriber_id")
table=table.merge(segments[["subscriber_id","segment_name"]],on="subscriber_id")

#predicted spend for every test subscriber (including those who left), the money at risk
table["predicted_next_recharge_inr"] = ridge.predict(table[FEATURES]).round(2)
table["revenue_at_risk_inr"] = (table["churn_probability"] * table["predicted_next_recharge_inr"]).round(2)

top = table.sort_values("revenue_at_risk_inr", ascending=False).head(15)
top = top[["subscriber_id", "churn_probability", "predicted_next_recharge_inr",
           "revenue_at_risk_inr", "segment_name", "churned"]]
top.to_csv("outputs/retention_priority.csv", index=False)

print(top.to_string(index=False))
print(f"\nTest subscribers scored         : {len(table)}")
print(f"Total revenue at risk (top 15)  : INR {top['revenue_at_risk_inr'].sum():,.2f}")
print(f"Actually churned in the top 15  : {int(top['churned'].sum())} of 15")
print("Saved outputs/retention_priority.csv")
