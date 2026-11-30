# Part -B
# This file is imported by later on scripts.

import numpy as np 
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler,OneHotEncoder

# when customer recharged last time
SNAPSHOT=pd.Timestamp("2026-03-31")  # the day we make the prediction


NUMERIC=["tenure_months","age","add_on_count","monthly_recharge_inr","hours_watched_per_week","hd_hours_per_week","sports_hours_per_week",
         "channels_watched","support_calls_90d",
         "n_success_6m", "n_failed_6m", "recency_days"]

CATEGORICAL=["city","plan_id","payment_mode","auto_renew"]
LEAKY=["closure_request_logged","next_cycle_recharge_inr"]
TARGET="churned"

COST_MISS=1200 # cost of missing a customer from tataplay , 
# the customer is likely to churn 
COST_OFFER=300 # cost  of providing the retention offer to a customer. 


def build_table():
    subs = pd.read_csv("data/clean/subscribers.csv")
    rech = pd.read_csv("data/clean/recharges.csv", parse_dates=["recharge_date"])
    rech = rech[rech["recharge_date"] <= SNAPSHOT]

    success = rech[rech["status"] == "success"]
    failed = rech[rech["status"] == "failed"]

#caluclates the when the customer recharged last time 
# current date - recharged date
# snapshot - last_sucess_date when the customer recharged
    n_success = success.groupby("subscriber_id").size().rename("n_success_6m")
    n_failed = failed.groupby("subscriber_id").size().rename("n_failed_6m")
    last_success = success.groupby("subscriber_id")["recharge_date"].max()
    recency = (SNAPSHOT - last_success).dt.days.rename("recency_days")
    
    table=subs.merge(n_success,on="subscriber_id",how="left")
    table=table.merge(n_failed,on="subscriber_id",how="left")
    table=table.merge(recency,on="subscriber_id",how="left")
    
    table["n_success_6m"] = table["n_success_6m"].fillna(0).astype(int)
    table["n_failed_6m"] = table["n_failed_6m"].fillna(0).astype(int)
    return table
    

def split(table):
    """ Train 60 / validation 20 / test 20 """
    rest, test = train_test_split(table, test_size=0.2,
                                  stratify=table[TARGET], random_state=42)
    train, val = train_test_split(rest, test_size=0.25,
                                  stratify=rest[TARGET], random_state=42)
    return train, val, test


def make_preprocessor(numeric=NUMERIC, categorical=CATEGORICAL):
    "Numbers: median + scale.  Categories: most-frequent fill + one-hot"
    num = Pipeline([("impute", SimpleImputer(strategy="median")),
                    ("scale", StandardScaler())])
    cat = Pipeline([("impute", SimpleImputer(strategy="most_frequent")),
                    ("onehot", OneHotEncoder(handle_unknown="ignore"))])
    return ColumnTransformer([("num", num, numeric), ("cat", cat, categorical)])


def make_pipeline(model, numeric=NUMERIC, categorical=CATEGORICAL):
    """Preprocessing + model in one object, so .fit() only ever learns from the rows it is given."""
    return Pipeline([("prep", make_preprocessor(numeric, categorical)), ("model", model)])

# the fucntion evaluates the model based on the business cost. not by predictionor accuracy.
def cost(y_true, y_pred):
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    missed = ((y_true == 1) & (y_pred == 0)).sum()
    needless = ((y_true == 0) & (y_pred == 1)).sum()
    return int(COST_MISS * missed + COST_OFFER * needless)
