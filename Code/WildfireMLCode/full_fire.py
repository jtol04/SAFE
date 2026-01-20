import os
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

import ee


PROJECT = "aiot-group-2"

try:
    ee.Initialize(project=PROJECT)
    print("Earth Engine initialized")
except Exception:
    raise SystemExit(
        "\n Run `earthengine authenticate`.\n"
    )


BASE = "/Users/saha/Documents/aiotwildfire/final"

csvs = [os.path.join(BASE, f"modis_{year}_United_States.csv") for year in range(2014, 2024+1)]
df = pd.concat([pd.read_csv(f) for f in csvs], ignore_index=True)

RAW_OUT = os.path.join(BASE, "wildfire_2014_2024_CA_env_raw.csv")
CLEAN_OUT = os.path.join(BASE, "wildfire_2014_2024_clean.csv")

# load modis
print("\n[1] Loading MODIS data...")
print("Total rows:", len(df))

# filter by california bounding box
df = df[(df["latitude"].between(32.0, 42.5))& (df["longitude"].between(-125.0, -113.0))].copy()
print("Rows in CA:", len(df))


def parse_time(row):
    t = f"{int(row['acq_time']):04d}"
    return datetime.strptime(f"{row['acq_date']} {t}", "%Y-%m-%d %H%M")

df["acq_dt"] = df.apply(parse_time, axis=1)


print("\n[2] DBSCAN clustering fires...")

# Convert spatial dimensions
lat_rad = np.deg2rad(df["latitude"].values)
lon_rad = np.deg2rad(df["longitude"].values)

# Convert time to hours since 2014-01-01
t0 = datetime(2014, 1, 1)
time_hours = np.array([(dt - t0).total_seconds() / 3600.0 for dt in df["acq_dt"]])

# Build scaled space
R = 6371.0
SPATIAL_KM = 5.0
TIME_HR = 72.0

eps_rad = SPATIAL_KM / R
scale_time = eps_rad / TIME_HR
X = np.vstack([lat_rad, lon_rad, time_hours * scale_time]).T

db = DBSCAN(eps=eps_rad, min_samples=1, metric="euclidean")
df["cluster"] = db.fit_predict(X)

n = df["cluster"].nunique()
print("Unique incidents:", n)

# incident table
incidents = []

for cid, g in df.groupby("cluster"):
    g = g.sort_values("acq_dt")
    first = g.iloc[0]

    ignition = first["acq_dt"]
    sample_dt = ignition - timedelta(days=1)

    incidents.append({
        "incident_id": cid,
        "latitude": first["latitude"],
        "longitude": first["longitude"],
        "ignition_date": ignition.date().isoformat(),
        "sample_time": sample_dt,
        "frp_max": g["frp"].max()
    })

inc = pd.DataFrame(incidents)
print("Incident table size:", len(inc))



# collect from google earth engine
MODIS = ee.ImageCollection("MODIS/061/MOD13Q1")
ERA5  = ee.ImageCollection("ECMWF/ERA5_LAND/HOURLY")

B_SOIL = "volumetric_soil_water_layer_1"
B_TEMP = "temperature_2m"
B_DEW  = "dewpoint_temperature_2m"   


# calculate relative humidity
def calc_rh(temp_k, dew_k):
    #Convert T and Td (Kelvin) to RH (%) using Magnus formula 
    t = temp_k - 273.15
    d = dew_k - 273.15
    es = 6.11 * np.exp(17.62 * t / (243.12 + t))
    e  = 6.11 * np.exp(17.62 * d / (243.12 + d))
    return max(0.0, min(100.0, (e / es) * 100))

def get_env(lat, lon, sample_dt):
    pt = ee.Geometry.Point([lon, lat])

    # ndvi/evi
    start = sample_dt - timedelta(days=8)
    end   = sample_dt + timedelta(days=8)

    img = MODIS.filterDate(start.isoformat(), end.isoformat()).first()

    ndvi = None
    evi  = None

    try:
        f = img.sample(pt, scale=250).first()
        ndvi = ee.Number(f.get("NDVI")).getInfo() * 0.0001
        evi  = ee.Number(f.get("EVI")).getInfo()  * 0.0001
    except:
        pass

    # ERA5 soil + temperature + dewpoint
    d0 = datetime(sample_dt.year, sample_dt.month, sample_dt.day)
    d1 = d0 + timedelta(days=1)

    img = (
        ERA5.filterDate(d0.isoformat(), d1.isoformat())
            .filterBounds(pt)
            .mean()
            .select([B_SOIL, B_TEMP, B_DEW])
    )

    soil = None
    temp = None
    hum  = None

    try:
        f = img.sample(pt, scale=9000).first()
        soil = ee.Number(f.get(B_SOIL)).getInfo()
        t_k  = ee.Number(f.get(B_TEMP)).getInfo()
        d_k  = ee.Number(f.get(B_DEW)).getInfo()

        temp = t_k - 273.15
        hum  = calc_rh(t_k, d_k)

    except:
        pass

    return ndvi, evi, soil, temp, hum


rows = []
print("\n[3] Extracting environmental features...")

for i, r in inc.iterrows():
    if i % 50 == 0:
        print(f"{i}/{len(inc)}")

    ndvi, evi, soil, temp, hum = get_env(
        r["latitude"], r["longitude"], r["sample_time"]
    )

    rows.append({
        "incident_id": r["incident_id"],
        "ignition_date": r["ignition_date"],
        "sample_time": r["sample_time"].isoformat(),
        "latitude": r["latitude"],
        "longitude": r["longitude"],
        "ndvi": ndvi,
        "evi": evi,
        "soil_moisture": soil,
        "temperature": temp,
        "humidity": hum,
        "frp_max": r["frp_max"],
    })

raw = pd.DataFrame(rows)
raw.to_csv(RAW_OUT, index=False)
print("\n Saved raw output:", RAW_OUT)


# clean data

clean = raw.dropna(subset=["ndvi", "evi", "soil_moisture", "temperature", "humidity"])

clean = clean[
    (clean["temperature"].between(-30, 60))
    & (clean["humidity"].between(0, 100))
    & (clean["soil_moisture"].between(0, 1))
]

clean.to_csv(CLEAN_OUT, index=False)
print("Saved cleaned dataset:", CLEAN_OUT)
print(clean.head())

