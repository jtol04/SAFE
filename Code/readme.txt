Instructions
WildfireMLCode Folder
1. Create virtual environment and activate
2. Install dependencies (numpy pandas scikit-learn tensorflow==2.13.0 earthengine-api supabase supabase-py python-dotenv tqdm rich)
3. earthengine authenticate (account needed)
4. Download MODIS Active Fire CSV Data files from NASA FIRMS (https://firms.modaps.eosdis.nasa.gov/country/) for desired years and country (e.g. United States, 2014-2024)
5. Run full_fire.py
6. Run full_nonfire.py
7. Run model4.py
8. Add SUPABASE_URL and SUPABASE_KEY to environment
9. Run supa12.py


BaseStationCode Folder
- code.py
Put code.py in the Raspberry Pi Pico; no other commands needed

SensorCode Folder
- code.py
Put code.py in the ESP32; no other commands needed

dashboard.sql
Each separate command was used to generate a graph in metabase.
Those commands would produce the data in such graphs, but not the visualizations themselves.