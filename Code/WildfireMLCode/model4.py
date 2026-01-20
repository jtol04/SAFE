import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

import tensorflow as tf
from tensorflow.keras import layers, Model, Input

# file paths
FIRE_CSV = "/Users/saha/Documents/aiotwildfire/final/wildfire_clean_2014_2024.csv"
NONFIRE_CSV = "/Users/saha/Documents/aiotwildfire/final/nonfire_clean_2014_2024.csv"

OUTPUT_MODEL = "/Users/saha/Documents/aiotwildfire/final/wildfire_model.keras"
SCALER_PATH  = "/Users/saha/Documents/aiotwildfire/final/wildfire_feature_scaler.npy"
FEAT_PATH    = "/Users/saha/Documents/aiotwildfire/final/wildfire_features_used.txt"

# features
FEATURES = ["soil_moisture", "temperature", "humidity", "evi"]
LABEL_COL = "is_fire"
FRP_COL   = "frp_max"

# load and clean data
def load_data():

    fire = pd.read_csv(FIRE_CSV)
    nonfire = pd.read_csv(NONFIRE_CSV)

    fire[LABEL_COL] = 1.0
    nonfire[LABEL_COL] = 0.0
    nonfire[FRP_COL] = 0.0

    df = pd.concat([fire, nonfire], ignore_index=True)

    # Drop rows missing required features
    df = df.dropna(subset=FEATURES)

    # Log-transform FRP target
    df["frp_log"] = np.log1p(df[FRP_COL])

    return df

# model
def build_model(nf):

    inp = Input(shape=(nf,), name="inputs")

    x = layers.Dense(64, activation="relu")(inp)
    x = layers.Dense(32, activation="relu")(x)

    # Fire classification (0–1)
    fire_prob = layers.Dense(1, activation="sigmoid", name="fire_prob")(x)

    # FRP regression (log scale)
    frp_out = layers.Dense(1, activation="linear", name="frp_log")(x)

    model = Model(inp, [fire_prob, frp_out])

    model.compile(
        optimizer=tf.keras.optimizers.Adam(0.001),
        loss={
            "fire_prob": "binary_crossentropy",
            "frp_log": "mae"
        },
        metrics={
            "fire_prob": ["accuracy"],
            "frp_log": ["mae"]
        }
    )

    return model

# training
def main():

    df = load_data()

    X = df[FEATURES].values
    y_fire = df[LABEL_COL].values
    y_frp  = df["frp_log"].values   # log-transformed

    scaler = StandardScaler()
    Xs = scaler.fit_transform(X)
    np.save(SCALER_PATH, scaler)

    with open(FEAT_PATH, "w") as f:
        f.write("\n".join(FEATURES))

    Xtr, Xte, yf_tr, yf_te, frp_tr, frp_te = train_test_split(Xs, y_fire, y_frp, test_size=0.2, random_state=42)

    model = build_model(len(FEATURES))
    model.summary()

    history = model.fit(Xtr,{"fire_prob": yf_tr, "frp_log": frp_tr},validation_split=0.2,epochs=30,batch_size=64,verbose=1)

    results = model.evaluate(Xte,{"fire_prob": yf_te, "frp_log": frp_te},verbose=1)

    print("\nResults:")
    print("Fire accuracy:", results[3])
    print("FRP log-MAE  :", results[4])

    model.save(OUTPUT_MODEL)
    print("Model saved:", OUTPUT_MODEL)


if __name__ == "__main__":
    main()
