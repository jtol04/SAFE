import time
import os
import board
import busio
import wifi
import socketpool
import adafruit_requests
import digitalio
import adafruit_rfm9x
import json
import ssl

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

WIFI_SSID = os.getenv("CIRCUITPY_WIFI_SSID")
WIFI_PASSWORD = os.getenv("CIRCUITPY_WIFI_PASSWORD")

print("Connecting to WiFi...")
try:
    wifi.radio.connect(WIFI_SSID, WIFI_PASSWORD)
    print("Connected!", wifi.radio.ipv4_address)
except Exception as e:
    print("WiFi failed:", e)

# ---------- HTTP/HTTPS SETUP (with relaxed SSL) ----------
pool = socketpool.SocketPool(wifi.radio)

ssl_context = ssl.create_default_context()

# Disable certificate verification (same as your working google.com test)
ssl_context.load_verify_locations(cadata="")
ssl_context.check_hostname = False  # optional, but consistent

requests = adafruit_requests.Session(pool, ssl_context)



def upload_to_supabase(row):
    """
    Upload a single sensor reading row to Supabase.
    """
    headers = {
        "apikey": SUPABASE_KEY,
        "Authorization": f"Bearer {SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=minimal"
    }

    url = SUPABASE_URL + "/rest/v1/sensor_readings"

    try:
        response = requests.post(url, headers=headers, data=json.dumps(row))
        print("Supabase upload status:", response.status_code)
        response.close()
    except Exception as e:
        print("Supabase upload error:", e)


# -------------------------------------------------------
# SETUP LoRa RFM95
# -------------------------------------------------------
# SPI on Pico W (GP10=SCK, GP11=MOSI, GP12=MISO)
spi = busio.SPI(board.GP10, board.GP11, board.GP12)

cs = digitalio.DigitalInOut(board.GP13)
reset = digitalio.DigitalInOut(board.GP14)

print("Initializing LoRa radio...")
try:
    rfm9x = adafruit_rfm9x.RFM9x(spi, cs, reset, 915.0)
    print("LoRa radio initialized.")
except Exception as e:
    print("RFM9x init failed:", e)
    rfm9x = None

print("Ready. Waiting for LoRa packets...\n")

while True:
    if rfm9x is not None:
        packet = rfm9x.receive(timeout=0.5)

        if packet is not None:
            try:
                text = str(packet, "utf-8").strip()
                print("Raw packet:", text)

                if text == "NO_DATA":
                    print("Sender reported no sensor data.\n")
                    continue

                parts = text.split(",")
                readings = {}

                for part in parts:
                    if "=" in part:
                        key, value = part.split("=")
                        readings[key] = value

                db_row = {"device_id": "NODE1"}

                if "T" in readings:
                    db_row["temperature"] = float(readings["T"])
                    print("Temperature:", readings["T"], "°C")

                if "H" in readings:
                    db_row["humidity"] = float(readings["H"])
                    print("Humidity:", readings["H"], "%")

                if "P" in readings:
                    db_row["pressure"] = float(readings["P"])
                    print("Pressure:", readings["P"], "hPa")

                if "L" in readings:
                    db_row["light"] = float(readings["L"])
                    print("Light:", readings["L"], "lux")

                if "ST" in readings:
                    db_row["soil_temp"] = float(readings["ST"])
                    print("Soil Temperature:", readings["ST"], "°C")

                if "SM" in readings:
                    db_row["soil_moisture"] = float(readings["SM"])
                    print("Soil Moisture:", readings["SM"])

                if len(db_row) > 1:
                    upload_to_supabase(db_row)
                else:
                    print("No valid readings to upload")

                print()

            except Exception as e:
                print("Decode error:", e)
    time.sleep(0.1)
