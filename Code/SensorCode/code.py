# interrupt based sensor gathering info

import time
import board
import busio
import digitalio

from adafruit_bme280 import basic as adafruit_bme280
import adafruit_bh1750
from adafruit_seesaw.seesaw import Seesaw
import adafruit_rfm9x

# --- SMALL STARTUP DELAY ---
# Give sensors time to power up after reset.
time.sleep(0.5)

# --- I2C SETUP ---
# On Feather ESP32 V2, board.I2C() uses SDA/SCL pins.
i2c = board.I2C()  # same as: busio.I2C(board.SCL, board.SDA)

# Wait until the I2C bus is ready and then scan
print("Scanning I2C bus...")
while not i2c.try_lock():
    pass
addresses = i2c.scan()
i2c.unlock()

print("I2C addresses found:", [hex(a) for a in addresses])

# --- CONDITIONAL SENSOR SETUP ---
bme280 = None
lightsensor = None
ss = None

# BME280: temperature / humidity / pressure at 0x77
if 0x77 in addresses:
    try:
        print("Initializing BME280 at 0x77...")
        bme280 = adafruit_bme280.Adafruit_BME280_I2C(i2c, address=0x77)
        print("BME280 initialized.")
    except Exception as e:
        print("Failed to init BME280:", e)
else:
    print("No BME280 found at 0x77. Skipping.")

# BH1750: light sensor at 0x23
if 0x23 in addresses:
    try:
        print("Initializing BH1750 at 0x23...")
        lightsensor = adafruit_bh1750.BH1750(i2c, address=0x23)
        print("BH1750 initialized.")
    except Exception as e:
        print("Failed to init BH1750:", e)
else:
    print("No BH1750 found at 0x23. Skipping.")

# Seesaw soil sensor at 0x36
if 0x36 in addresses:
    try:
        print("Initializing Seesaw at 0x36...")
        ss = Seesaw(i2c, addr=0x36)
        print("Seesaw initialized.")
    except Exception as e:
        print("Failed to init Seesaw:", e)
else:
    print("No Seesaw found at 0x36. Skipping.")


# --- SPI + RFM9x SETUP ---
spi = board.SPI()

cs = digitalio.DigitalInOut(board.D14)      # change if wired differently
reset = digitalio.DigitalInOut(board.D32)   # change if wired differently

rfm9x = None
try:
    print("Initializing RFM9x (LoRa) radio...")
    rfm9x = adafruit_rfm9x.RFM9x(spi, cs, reset, 915.0)  # 915 MHz region
    print("RFM9x initialized.")
except Exception as e:
    print("Failed to init RFM9x:", e)
    rfm9x = None

print("Setup complete. Entering main loop.\n")

# --- MAIN LOOP ---
# --- MAIN LOOP ---
while True:
    print("-----")

    # We'll store readings here to reuse for printing and for LoRa payload
    temperature = None
    humidity = None
    pressure = None
    light = None
    soil_temp = None
    soil_moisture = None

    # BME280 readings
    if bme280 is not None:
        try:
            temperature = bme280.temperature
            humidity = bme280.humidity
            pressure = bme280.pressure

            print("Temperature: {:.1f} C".format(temperature))
            print("Humidity:    {:.1f} %".format(humidity))
            print("Pressure:    {:.1f} hPa".format(pressure))
        except Exception as e:
            print("Error reading BME280:", e)
    else:
        print("BME280 not initialized / not found.")

    # Light sensor
    if lightsensor is not None:
        try:
            light = lightsensor.lux
            print("Light:       {:.2f} lux".format(light))
        except Exception as e:
            print("Error reading BH1750:", e)
    else:
        print("BH1750 not initialized / not found.")

    # Soil moisture / temp from Seesaw
    if ss is not None:
        try:
            soil_moisture = ss.moisture_read()
            soil_temp = ss.get_temp()
            print("Soil temp:   {:.1f} C  moisture: {}".format(soil_temp, soil_moisture))
        except Exception as e:
            print("Error reading Seesaw:", e)
    else:
        print("Seesaw not initialized / not found.")

    # --- Build LoRa payload string ---
    # Only include values that we actually read successfully.
    fields = []

    if temperature is not None:
        fields.append("T={:.1f}".format(temperature))
    if humidity is not None:
        fields.append("H={:.1f}".format(humidity))
    if pressure is not None:
        fields.append("P={:.1f}".format(pressure))
    if light is not None:
        fields.append("L={:.2f}".format(light))
    if soil_temp is not None:
        fields.append("ST={:.1f}".format(soil_temp))
    if soil_moisture is not None:
        fields.append("SM={}".format(soil_moisture))

    if len(fields) == 0:
        payload_str = "NO_DATA"
    else:
        payload_str = ",".join(fields)

    print("LoRa payload:", payload_str)

    # Send LoRa packet if radio is available
    if rfm9x is not None:
        try:
            rfm9x.send(payload_str.encode("utf-8"))
            print("Sent LoRa packet.")
        except Exception as e:
            print("Error sending LoRa packet:", e)
    else:
        print("RFM9x not initialized / not found; skipping send.")

    time.sleep(3)
