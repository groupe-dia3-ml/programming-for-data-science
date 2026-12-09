# Local Data Installation & Setup Guide

Datasets are **not committed to Git** (they are ignored via `.gitignore`). Every team member must download and place them locally inside `projet/data/` before running any notebook.

---

## 1. Expected Local Folder Layout

After completing the steps below, your local `projet/data/` folder should look like this:

```text
projet/data/
├── .gitkeep
├── README.md
├── attacks.csv                  # Primary dataset (Global Shark Attack - Kaggle mexwell)
├── tourism_arrivals.csv         # External bonus dataset 1 (World Bank ST.INT.ARVL)
├── ocean_temperature.csv        # External bonus dataset 2 (NOAA NCEI Global Ocean Temp Anomalies)
├── noaa_ersst_v5_ltm.nc         # Official NOAA PSL ERSSTv5 1991-2020 Monthly Gridded Ocean SST (2x2 deg)
├── fisheries_capture.csv        # External bonus++ dataset 3a (World Bank / FAO ER.FSH.CAPT.MT)
├── overfished_stocks.csv        # External bonus++ dataset 3b (FAO SOFIA / OWID Overfished Stocks)
├── locations_geocoded.csv       # Generated once by notebook 04 (coastal coordinates cache)
└── countries_shp/               # Optional Natural Earth shapefile (copied from Lab 8)
    ├── ne_110m_admin_0_countries.shp
    ├── ne_110m_admin_0_countries.dbf
    ├── ne_110m_admin_0_countries.shx
    └── ne_110m_admin_0_countries.prj
```

---

## 2. Primary Dataset — Global Shark Attack (Kaggle)

- **Title:** Global Shark Attack (GSAF — Global Shark Attack File)
- **URL:** https://www.kaggle.com/datasets/mexwell/global-shark-attack

### Manual Download (Recommended)
1. Open https://www.kaggle.com/datasets/mexwell/global-shark-attack and sign in to your Kaggle account.
2. Click **Download** to download the archive (`.zip`).
3. Extract the archive and locate the main data file (e.g. `attacks.csv` or `GSAF5.xls` / `global-shark-attack.csv`).
4. Move the file into `projet/data/` and rename it cleanly to **`attacks.csv`** (or keep `GSAF5.xls` if it is an Excel file — `projet/src/data_loader.py` is designed to handle both).

---

## 3. External Bonus Dataset — International Tourism Arrivals (World Bank)

- **Title:** International tourism, number of arrivals (Indicator `ST.INT.ARVL`)
- **Official Page:** https://data.worldbank.org/indicator/ST.INT.ARVL
- **Direct CSV ZIP Download (no login required):** https://api.worldbank.org/v2/en/indicator/ST.INT.ARVL?downloadformat=csv
- **Coverage:** 266 countries and regions, 1995-2020 (26 years).

### Option A — Automatic Download via Python (Fastest, Recommended)

From the root of the repository (with `.venv` activated), run:

```bash
python -c "import requests, zipfile, io, os; os.makedirs('projet/data', exist_ok=True); r = requests.get('https://api.worldbank.org/v2/en/indicator/ST.INT.ARVL?downloadformat=csv', timeout=20); z = zipfile.ZipFile(io.BytesIO(r.content)); name = [n for n in z.namelist() if n.startswith('API_ST.INT.ARVL')][0]; open('projet/data/tourism_arrivals.csv', 'wb').write(z.read(name)); print('Saved projet/data/tourism_arrivals.csv')"
```

### Option B — Manual Download
1. Open https://data.worldbank.org/indicator/ST.INT.ARVL and click **CSV** under the *Download* section (or open the direct ZIP URL above).
2. Extract the downloaded `.zip` archive.
3. Find the file named `API_ST.INT.ARVL_DS2_en_csv_v2_*.csv`.
4. Copy it to `projet/data/` and rename it to **`tourism_arrivals.csv`**.

> [!NOTE]
> The World Bank CSV contains 4 metadata header rows at the top. Always load it with `pd.read_csv("projet/data/tourism_arrivals.csv", skiprows=4)`.

---

## 3b. External Bonus Dataset 2 — Global Ocean Surface Temperature Anomalies (NOAA NCEI)

- **Title:** Global Ocean Average Temperature Departures (Degrees Celsius vs. 1901-2000 baseline)
- **Official Source:** NOAA National Centers for Environmental Information (NCEI) — Climate at a Glance
- **Direct CSV Download (no login required):** https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series/globe/ocean/1/0/1960-2024/data.csv
- **Coverage:** Monthly global ocean surface temperature anomalies from **1960-01 to 2024-12** (780 monthly rows, full 58-year overlap with GSAF 1960-2017).

### Automatic Download via Python (No Extra Packages Required)

```bash
python -c "import urllib.request, os; os.makedirs('projet/data', exist_ok=True); url = 'https://www.ncei.noaa.gov/access/monitoring/climate-at-a-glance/global/time-series/globe/ocean/1/0/1960-2024/data.csv'; req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}); open('projet/data/ocean_temperature.csv', 'wb').write(urllib.request.urlopen(req, timeout=20).read()); print('Saved projet/data/ocean_temperature.csv')"
```

> [!NOTE]
> The NOAA CSV starts with 3 `#` metadata comment lines. Always load it with `pd.read_csv("projet/data/ocean_temperature.csv", comment="#")`.

---

## 3c. External Bonus++ Datasets — Coastal Capture Fisheries & Overfishing (FAO / World Bank / OWID)

- **Dataset 3a:** Capture fisheries production in metric tons (World Bank / FAO Indicator `ER.FSH.CAPT.MT`, 1960-2022, 266 countries/regions)
  - Direct ZIP URL: https://api.worldbank.org/v2/en/indicator/ER.FSH.CAPT.MT?downloadformat=csv
- **Dataset 3b:** Share of global marine fish stocks overexploited (FAO SOFIA via Our World in Data, 1974-2023)
  - Direct CSV URL: https://ourworldindata.org/grapher/fish-stocks-within-sustainable-levels.csv?v=1&csvType=full&useColumnShortNames=true

### Automatic Download via Python (No Extra Packages Required)

```bash
python -c "import urllib.request, zipfile, io, os; os.makedirs('projet/data', exist_ok=True); req1 = urllib.request.Request('https://api.worldbank.org/v2/en/indicator/ER.FSH.CAPT.MT?downloadformat=csv', headers={'User-Agent': 'Mozilla/5.0'}); z = zipfile.ZipFile(io.BytesIO(urllib.request.urlopen(req1, timeout=30).read())); name = [n for n in z.namelist() if n.startswith('API_ER.FSH.CAPT.MT')][0]; open('projet/data/fisheries_capture.csv', 'wb').write(z.read(name)); req2 = urllib.request.Request('https://ourworldindata.org/grapher/fish-stocks-within-sustainable-levels.csv?v=1&csvType=full&useColumnShortNames=true', headers={'User-Agent': 'Mozilla/5.0'}); open('projet/data/overfished_stocks.csv', 'wb').write(urllib.request.urlopen(req2, timeout=20).read()); print('Saved fisheries_capture.csv and overfished_stocks.csv')"
```

---

## 4. Spatial Auxiliary Files (for Query 4)

1. **Country Shapefile (`projet/data/countries_shp/`):**
   - Copy the `countries_shp/` folder provided in **Lab 8** (`ne_110m_admin_0_countries.*`) into `projet/data/countries_shp/`.
   - Alternatively, download the 110m Admin 0 Countries shapefile from Natural Earth (`https://www.naturalearthdata.com/downloads/110m-cultural-vectors/`).
2. **Geocoded Coastal Zones (`projet/data/locations_geocoded.csv`):**
   - The raw GSAF dataset stores `Country`, `Area`, and `Location` as text without raw `latitude`/`longitude` columns.
   - Running the geocoding cell once in `projet/notebooks/04_spatial_clustering_todo.ipynb` queries OpenStreetMap Nominatim for unique `(Area, Country)` pairs and saves `projet/data/locations_geocoded.csv` locally so every subsequent run is instant and offline.

---

## 5. Verify Your Local Data Setup

Run this quick check from the repository root after placing your files:

```bash
python -c "import os; files = ['projet/data/attacks.csv', 'projet/data/tourism_arrivals.csv', 'projet/data/ocean_temperature.csv', 'projet/data/fisheries_capture.csv', 'projet/data/overfished_stocks.csv']; print({f: os.path.exists(f) for f in files})"
```

All entries should return `True` before you start coding the notebooks.
