import os
import time
import math
import numpy as np
import tensorflow as tf
from datetime import datetime, timezone
from supabase import create_client
from dotenv import load_dotenv

# file config

MODEL_PATH   = "wildfire_model.keras"
SCALER_FILE  = "wildfire_feature_scaler.npy"
FEATURE_FILE = "wildfire_features_used.txt"

POLL_INTERVAL = 5
MAX_LUX       = 65535.0

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

model  = tf.keras.models.load_model(MODEL_PATH, safe_mode=False)
scaler = np.load(SCALER_FILE, allow_pickle=True).item()

with open(FEATURE_FILE, "r") as f:
    FEATURES = [x.strip() for x in f.readlines()]

print("Loaded features:", FEATURES)

START_TIME = datetime.now(timezone.utc).isoformat()
print(f"Processing rows created AFTER: {START_TIME}")

# light to evi conversion
def light_to_evi(lux):
    try:
        lux = float(lux)
    except:
        lux = 0.0

    raw = 1.0 - (math.log(lux + 1.0) / math.log(MAX_LUX + 1.0))
    evi = raw ** 2
    evi = max(0.0, min(1.0, evi))
    return evi, raw

# preprocessing inputs
def preprocess(row):
    x = []
    evi_raw = 0.0

    for feat in FEATURES:

        if feat == "evi":
            evi_val, evi_raw = light_to_evi(row.get("light", 0))
            x.append(evi_val)

        elif feat == "soil_moisture":
            try:
                sm = float(row.get("soil_moisture", 0)) / 4095.0
            except:
                sm = 0.0
            x.append(sm)

        elif feat == "frp_max":
            x.append(0.0)

        else:
            try:
                x.append(float(row.get(feat, 0)))
            except:
                x.append(0.0)

    X = np.array(x, dtype=float).reshape(1, -1)
    Xs = scaler.transform(X)
    return Xs, evi_raw, x

# inference
def infer(row):
    Xs, evi_raw, x_raw = preprocess(row)
    y = model.predict(Xs, verbose=0)

    # Fire risk probability (0–1)
    fire_prob = float(y[0][0])
    fire_risk = fire_prob * 100.0  # convert to 0–100 scale

    # FRP regression
    frp_log = float(y[1][0])
    frp_est = np.expm1(frp_log)

    return fire_risk, frp_est, evi_raw, x_raw

# main loop
print("Continuous wildfire inference started.\n")

last_seen_time = START_TIME

while True:
    try:
        rows = (
            supabase.table("sensor_readings")
            .select("*")
            .gt("created_at", last_seen_time)
            .order("created_at")
            .limit(100)
            .execute()
            .data or []
        )

        if not rows:
            print("Waiting...")
            time.sleep(POLL_INTERVAL)
            continue

        print(f"New rows: {len(rows)}")

        for row in rows:

            lux = float(row.get("light", 0))
            risk, frp_est, evi_raw, x_raw = infer(row)

            print(
                f" {row['id']} | Lux={lux:.2f}"
                f" | EVI_raw={evi_raw:.3f}"
                f" | Risk={risk:.2f}"
                f" | FRP_est={frp_est:.4f}"
                f" | Features={x_raw}"
                f" | Time={row['created_at']}"
            )

            supabase.table("fire_risk_predictions").insert({
                "reading_id": row["id"],
                "fire_risk": risk,
                "frp_est":   frp_est,
                "created_at": row["created_at"]
            }).execute()

            last_seen_time = row["created_at"]

    except Exception as e:
        print("ERROR:", e)

    time.sleep(POLL_INTERVAL)
