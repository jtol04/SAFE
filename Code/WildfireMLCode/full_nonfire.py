import ee
import pandas as pd
import numpy as np
import random
from datetime import datetime, timedelta

# initialize earth engine
ee.Initialize(project="aiot-group-2")
print("Earth Engine initialized.")

# file config
FIRE_CSV = "/Users/saha/Documents/aiotwildfire/final/wildfire_clean_2014_2024.csv"
OUTPUT = "/Users/saha/Documents/aiotwildfire/final/nonfire_clean_2014_2024.csv"

# Load fire data
df_fire = pd.read_csv(FIRE_CSV)
print("Fire rows loaded:", len(df_fire))

# match number of fire samples
TARGET = df_fire["incident_id"].nunique() 
print("Target non-fire sample count:", TARGET)

# fire grid
def cell_key(date, lat, lon):
    return (
        date.strftime("%Y-%m-%d"),
        round(float(lat), 2),
        round(float(lon), 2)
    )

# convert ignition_date to datetime
df_fire["sample_time"] = pd.to_datetime(df_fire["sample_time"])

occupied = set(
    cell_key(row.sample_time, row.latitude, row.longitude)
    for _, row in df_fire.iterrows()
)

print("Unique FIRE cells:", len(occupied))


# ee collection
MODIS = ee.ImageCollection("MODIS/061/MOD13Q1")
ERA5  = ee.ImageCollection("ECMWF/ERA5_LAND/HOURLY")

B_SOIL = "volumetric_soil_water_layer_1"
B_TEMP = "temperature_2m"
B_DEW  = "dewpoint_temperature_2m"

# calculate relative humidity
def calc_rh(temp_k, dew_k):
    t = temp_k - 273.15
    d = dew_k - 273.15
    es = 6.11 * np.exp(17.62 * t / (243.12 + t))
    e  = 6.11 * np.exp(17.62 * d / (243.12 + d))
    return max(0.0, min(100.0, (e / es) * 100))


# fetch from ee
def get_env(lat, lon, date_ts):
    pt = ee.Geometry.Point([float(lon), float(lat)])
    date = pd.to_datetime(date_ts)

    # MODIS 16-day window
    t1 = date - pd.Timedelta(days=8)
    t2 = date + pd.Timedelta(days=8)

    img = MODIS.filterBounds(pt).filterDate(str(t1.date()), str(t2.date())).first()

    ndvi_val = None
    evi_val  = None

    if img:
        try:
            ndvi = img.sample(pt, scale=250).first()
            ndvi_val = ee.Number(ndvi.get("NDVI")).getInfo() * 0.0001
        except:
            pass

        try:
            evi = img.sample(pt, scale=250).first()
            evi_val = ee.Number(evi.get("EVI")).getInfo() * 0.0001
        except:
            pass

    # ERA5 same-day mean
    day0 = ee.Date.fromYMD(date.year, date.month, date.day)
    day1 = day0.advance(1, "day")

    img2 = ERA5.filterBounds(pt).filterDate(day0, day1).select([B_SOIL, B_TEMP, B_DEW]).mean()

    soil = None
    temp_c = None
    rh = None

    try:
        f = img2.sample(pt, scale=9000).first()

        soil = float(ee.Number(f.get(B_SOIL)).getInfo())

        t_k  = float(ee.Number(f.get(B_TEMP)).getInfo())
        d_k  = float(ee.Number(f.get(B_DEW)).getInfo())

        temp_c = t_k - 273.15
        rh     = calc_rh(t_k, d_k)

    except:
        pass

    return ndvi_val, evi_val, soil, temp_c, rh


# main loop
data = []
attempts = 0

print("\n[2] Generating NON-fire samples...")

while len(data) < TARGET:
    attempts += 1

    # random CA location
    lat = random.uniform(32, 43)
    lon = random.uniform(-125, -113)

    # random non-fire sampling times
    random_year = random.randint(2014, 2024)   
    random_day = random.randint(1, 365)     
    date = pd.Timestamp(datetime(random_year, 1, 1) + timedelta(days=random_day))

    # skip if in FIRE cell
    if cell_key(date, lat, lon) in occupied:
        continue

    ndvi, evi, soil, temp, hum = get_env(lat, lon, date)

    # must contain something useful
    if ndvi is None or evi is None or soil is None or temp is None or hum is None:
        continue

    data.append({
        "sample_time": date.isoformat(),
        "latitude": lat,
        "longitude": lon,
        "ndvi": ndvi,
        "evi": evi,
        "soil_moisture": soil,
        "temperature": temp,
        "humidity": hum,
        "is_fire": 0
    })

    if len(data) % 200 == 0:
        print(f"Collected {len(data)}/{TARGET} | Attempts={attempts}")

# save output
df_out = pd.DataFrame(data)
df_out.to_csv(OUTPUT, index=False)

print("\n Saved NONFIRE dataset:", OUTPUT)
print(df_out.head())
