""" Part - C step --1 : K-means segments, profiles, names, and a new_subcriber assigned by hand."""

import os
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

os.makedirs("outputs", exist_ok=True)
FEATURES = ["tenure_months", "hours_watched_per_week", "monthly_recharge_inr"]
CHOSEN_K = 4

subs = pd.read_csv("data/clean/subscribers.csv")
scaler = StandardScaler()
X = scaler.fit_transform(subs[FEATURES])

# inertia and silhouette score
print("K   inertia   silhouette")
for k in range(2, 9):
    km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
    print(f"{k}  {km.inertia_:8.1f}   {silhouette_score(X, km.labels_):.3f}")

# Task 2: fit the chosen k and profile each segment
kmeans=KMeans(n_clusters=CHOSEN_K,n_init=10, random_state=42).fit(X)
subs["segment_id"]=kmeans.labels_
profile=subs.groupby("segment_id").agg(
    size=("subscriber_id", "size"),
    mean_tenure=("tenure_months", "mean"),
    mean_hours=("hours_watched_per_week", "mean"),
    mean_recharge=("monthly_recharge_inr", "mean"),
    churn_rate=("churned", "mean"),      
)

# name the segements with the simple rules
premium = profile["mean_recharge"].idxmax()
at_risk=profile["churn_rate"].idxmax()
others=profile.drop(index=[premium, at_risk]).sort_values("mean_hours", ascending=False).index
names = {premium: "Premium Binge Watchers",
         at_risk: "At-Risk Newcomers",
         others[0]: "Loyal Regular Viewers",
         others[1]: "Light Budget Viewers"}
actions = {"Premium Binge Watchers": "Protect them: priority technician visits and early access to new sports and HD packs.",
           "At-Risk Newcomers": "Onboard them: welcome call in the first months, auto-renew setup and a free add-on trial.",
           "Loyal Regular Viewers": "Reward loyalty: loyalty discount on renewal and suggest an HD upgrade.",
           "Light Budget Viewers": "Keep it cheap and simple: promote the low-cost plans and UPI auto-renew."}
profile["segment_name"] = profile.index.map(names)
subs["segment_name"] = subs["segment_id"].map(names)

print(f"\nProfile for K = {CHOSEN_K} (segment numbers are only labels, they have no order):")
print(profile.round({"mean_tenure": 1, "mean_hours": 1, "mean_recharge": 0, "churn_rate": 3}).to_string())
print("\nRecommended actions:")
for name, action in actions.items():
    print(f"  {name}: {action}")

#assign a new subscriber by hand
new = pd.DataFrame([[4, 15, 520]], columns=FEATURES)
new_scaled = scaler.transform(new)[0]
distances = np.sqrt(((kmeans.cluster_centers_ - new_scaled) ** 2).sum(axis=1))   # Euclidean distance
nearest = int(np.argmin(distances))

print("\nNew subscriber (tenure 4, 15 hours/week, INR 520)")
print("  scaled values:", np.round(new_scaled, 3))
for seg, d in enumerate(distances):
    print(f"  distance to segment {seg} ({names[seg]}): {d:.3f}")
print(f"  nearest by hand    : segment {nearest} ({names[nearest]})")
print(f"  kmeans.predict says: segment {kmeans.predict(scaler.transform(new))[0]}")

# save 
subs[["subscriber_id", "segment_id", "segment_name"]].to_csv("outputs/segments.csv", index=False)
print(f"\nSaved outputs/segments.csv ({len(subs)} rows)")