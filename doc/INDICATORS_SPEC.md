# Analytical Indicators & Dashboard Technical Specification

This document defines every data cleaning step, analytical indicator, visualization, and Markdown explanation required to fulfill `Final_project.pdf`.

---

## 1. EDA & Preprocessing (`01_eda_and_cleaning_todo.ipynb` / `src/data_loader.py`)
- **Owner:** Louis Le Forestier (`01_eda_and_cleaning_todo.ipynb`)

### Mandatory EDA Outputs `[2 pts]`
For both datasets (`attacks.csv` and `tourism_arrivals.csv`), `summarize_dataset()` must output:
- Dataset dimensions (`n_rows`, `n_cols`).
- Exact column names and `dtypes`.
- Number and percentage of missing values per column.
- Numeric ranges (`min`, `max`, median) and number of unique values for categorical columns.

### Cleaning & Feature Engineering Rules
Every dropped column or filter must be justified in a Markdown cell:
1. **Dropped metadata columns:** `href`, `href formula`, `pdf`, `Case Number.1`, `Case Number.2`, `original order`, `Unnamed: *` (administrative/export artifacts not needed for KDD).
2. **Temporal filter:** Keep modern reliable records (`Year >= 1960` and `Year <= 2023`) for time-series and pattern mining; extract `Month` (1-12) and `Season` (`Summer`, `Autumn`, `Winter`, `Spring`) accounting for Northern vs. Southern hemisphere.
3. **Activity grouping:** Normalize noisy free-text `Activity` strings into clean buckets: `Surfing`, `Swimming`, `Diving/Snorkeling`, `Fishing`, `Wading`, `Boating/Kayaking`, `Other`.
4. **Fatality cleaning:** Standardize `Fatal (Y/N)` to strictly `Y`, `N`, or `Unknown`.
5. **Time-of-day bucketing:** Map raw `Time` strings into `Morning (06-12)`, `Afternoon (12-18)`, `Evening/Night (18-06)`, `Unknown`.
6. **Country normalization (critical for World Bank merge):** Strip whitespace, remove trailing `?`, and apply an explicit mapping dictionary:
   - `USA` -> `United States`
   - `ENGLAND` / `SCOTLAND` / `WALES` / `UNITED KINGDOM` -> `United Kingdom`
   - `BAHAMAS` -> `Bahamas, The`
   - `EGYPT` -> `Egypt, Arab Rep.`
   - `RUSSIA` -> `Russian Federation`
   - `SOUTH KOREA` -> `Korea, Rep.`
   - `IRAN` -> `Iran, Islamic Rep.`
   - `VENEZUELA` -> `Venezuela, RB`
   - `HONG KONG` -> `Hong Kong SAR, China`
   - Standard title case for matching names (`AUSTRALIA` -> `Australia`, `SOUTH AFRICA` -> `South Africa`, `BRAZIL` -> `Brazil`, `MEXICO` -> `Mexico`, `FRANCE` -> `France`, `NEW ZEALAND` -> `New Zealand`).

---

## 2. The Four Analytical Queries `[7 pts]`

> [!IMPORTANT]
> Every indicator below **must** have its own Markdown cell explaining: (1) how it is calculated, (2) what it represents, and (3) how to interpret it. Missing an explanation incurs a **-2 points penalty**.

### Query 1 — Grouping & Aggregation `[1 pt]`
- **Owner:** Baptiste Noailhac (`02_grouping_and_apriori_todo.ipynb`)
- **Calculations:**
  - Total attack counts and share (%) for the **Top 10 Countries**.
  - Attack count and **Fatality Rate (`Fatal %`)** by `Activity_group`.
  - Top shark `Species` (cleaned: Great White, Tiger, Bull, Blacktip, Reef, Nurse, Unidentified) vs. fatality rate.
- **Visualizations:** Plotly horizontal bar chart (Top 10 Countries) and grouped/colored bar chart (Attacks & Fatality Rate by Activity).

### Query 2 — Frequent Pattern Mining (`Apriori`) `[2 pts]`
- **Owner:** Baptiste Noailhac (`02_grouping_and_apriori_todo.ipynb`)
- **Course reference:** Lab 9 (`mlxtend.frequent_patterns.apriori` & `association_rules`).
- **Calculations:**
  - Build a boolean one-hot transaction table from discretized attributes (`Country_top`, `Activity_group`, `Type`, `Season`, `Time_of_day`, `Fatal`).
  - Run a support sensitivity sweep (e.g. `min_support` from `0.03` to `0.30`) and plot the number of frequent itemsets found.
  - Extract association rules with `metric="lift"` (`min_threshold >= 1.05`) and sort by `lift` and `confidence`.
- **Visualizations:** Support sensitivity curve + Plotly scatter plot (`support` vs. `confidence`, colored by `lift`, with rule labels on hover).

### Query 3 — Temporal Dynamics & Forecasting (`Prophet`) `[2 pts]`
- **Owner:** Romain Thepaut (`03_temporal_forecasting_todo.ipynb`)
- **Course reference:** Lab 7 (`prophet.Prophet`, `plot_plotly`, `plot_components_plotly`).
- **Calculations:**
  - Aggregate monthly/annual shark attack counts from 1960 to the last complete year (`ds`, `y`).
  - Compare monthly seasonality profiles between **Northern Hemisphere** (e.g. USA — peak in July/August) and **Southern Hemisphere** (e.g. Australia / South Africa — peak in December/January/February).
  - Fit `Prophet(interval_width=0.95)` and forecast the next **5 years** (`yhat`, `yhat_lower`, `yhat_upper`).
- **Visualizations:** Hemisphere seasonality comparison plot + Prophet interactive forecast plot with uncertainty intervals and trend changepoints.

### Query 4 — Spatial Analysis & Hotspot Clustering (`GeoPandas` + `OPTICS` / `K-Means`) `[2 pts]`
- **Owner:** Maxime Laurent (`04_spatial_clustering_todo.ipynb`)
- **Course reference:** Lab 8 (`geopandas`, `shapely.geometry.Point`, `sjoin`, `sklearn.cluster.OPTICS`, `KMeans`).
- **Calculations:**
  - Geocode unique `(Area, Country)` coastal zones into `projet/data/locations_geocoded.csv`.
  - Build a `GeoDataFrame` (`EPSG:4326`) and perform spatial join with `ne_110m_admin_0_countries.shp`.
  - Apply **K-Means** (`n_clusters=6`, `random_state=42`) and **OPTICS** on `[['latitude', 'longitude']]` to detect major global coastal hotspots (US East Coast / Florida, Hawaii, East Australia, West Australia, South Africa, Brazil/Caribbean).
  - Summarize each cluster (attack count, dominant activity, fatality rate).
- **Visualizations:** Interactive Plotly `scatter_geo` world map colored by spatial cluster with hover details.

---

## 3. External Dataset Bonus 1 — Tourism Risk Correlation `[+1 pt]`

- **Owner:** Romain Thepaut (`05_tourism_bonus_todo.ipynb`)
- **Join:** Balanced country-year panel on `(Country_clean, Year)` across **1995-2017** (23 complete years; excludes incomplete year 2018 and preserves zero-attack years), paired with the official World Bank `World` (`WLD`) aggregate for unbiased macro trends.
- **Calculations:**
  - Global **Pearson**, **Spearman**, and OLS slope contrasting **Non-Fatal attacks ($r = +0.938$, $R^2 = 88.1\%$)** vs. **Fatal attacks ($r = -0.163$)** against World Tourism (`WLD`).
  - Balanced tourism-normalized risk indicator (`attacks_per_1M_tourists`) reversing raw volume rankings (USA #1 raw -> #9 normalized; New Caledonia / French Polynesia / Australia top relative risk).
  - Per-country & linearly detrended natural-experiment shocks (**Egypt 1995-2017**: $r_{\text{detrended}} = +0.584$; **USA 2006-2017 post-break**: $r_{\text{detrended}} = +0.715$; **Brazil**: $r = -0.534$).
- **Visualizations:** Dual-axis global timeline (Non-Fatal & Fatal vs. `WLD` Tourism) + side-by-side ranking reversal bar chart + 2-panel country shock proof (Egypt & USA).

---

## 3b. External Dataset Bonus 2 — Ocean Surface Temperature & Climate Correlation `[Complementary Bonus]`

- **Notebook:** `06_ocean_temperature_bonus.ipynb` (`projet/src/data_loader.py` + `projet/src/indicators.py`)
- **External Source:** NOAA NCEI Global Ocean Average Temperature Departures (`projet/data/ocean_temperature.csv`, monthly anomalies in degrees Celsius vs. 1901-2000 baseline).
- **Join:** Annual (`Year`) and monthly (`Year`, `Month`) joins across **1960-2017** (58 complete years / 696 monthly observations; excludes incomplete year 2018 in `attacks.csv`).
- **Calculations:**
  - **Pearson ($r$)**, **Spearman ($\rho$)**, **OLS slope per +0.1 C**, and **linearly detrended Pearson** correlations between ocean warming anomalies and all attacks, unprovoked attacks, non-fatal vs. fatal attacks, surfing/recreational activities, and fatality rate (%).
  - **Warming Regime Stratification:** Mean annual attacks across cooler (`< +0.1 C`), moderate (`+0.1 to +0.4 C`), and warmer (`> +0.4 C`) ocean regimes.
  - **Per-country correlation (1960-2017):** Top 8 shark-affected nations including Reunion (absent from World Bank tourism data).
  - **Methodological Rigor Check:** Explicit linear detrending comparison distinguishing secular climate/exposure co-trends from short-term shocks.
- **Visualizations:** Dual-axis ocean warming vs. non-fatal/fatal attacks timeline + warming-regime grouped bar chart + scatter plot with OLS regression trend.

---

## 3c. External Dataset Bonus++ — Coastal Capture Fisheries & Overfishing `[Ecological Synthesis]`

- **Notebook:** `07_fisheries_overfishing_bonus_plus.ipynb` (`projet/src/data_loader.py` + `projet/src/indicators.py`)
- **External Sources:** World Bank / FAO Capture Fisheries (`ER.FSH.CAPT.MT`, 1960-2017) + FAO SOFIA / OWID Overexploited Marine Fish Stocks (%, 1974-2017).
- **Calculations:**
  - Global share of overexploited fish stocks (%) vs. unprovoked ($r = +0.870$, $\rho = +0.910$), surfing ($r = +0.880$), fishing-related ($r = +0.635$), and fatal ($r = +0.436$) shark attacks (1974-2017).
  - Two-era catch ceiling comparison (`1960-1989` industrial expansion vs. `1990-2017` ~92M MT overfishing plateau where shark attacks double from 46.2/yr to 92.6/yr).
  - **Australia Prey-Depletion Case Study (`1990-2017`):** Inverse relationship between declining Australian wild catches and surging shark attacks ($r = -0.670$, $\rho = -0.724$).
  - **3-Driver Synthesis Heatmap (`1995-2017`):** Unified correlation matrix comparing Tourism (`WLD`), Ocean Temp Anomaly (`NOAA`), Overfished Stocks (`FAO`), and Wild Catch (`MT`) against shark attack outcomes.
- **Visualizations:** Overfished stocks dual-axis timeline + two-era catch ceiling chart + Australia prey-depletion chart + 3-driver correlation heatmap.

---

## 4. Interactive Dash Dashboard `[2 pts]`

- **Owner:** Maxime Laurent (`projet/src/dashboard.py`)
- **Mandatory Header Elements:**
  - Project title and all dataset titles (`Global Shark Attack (GSAF)` + `World Bank International Tourism (ST.INT.ARVL)` + `NOAA NCEI Global Ocean Temperature` + `FAO/World Bank Capture Fisheries & Overfishing`).
  - Full names of all 4 team members (`Maxime Laurent`, `Louis Le Forestier`, `Baptiste Noailhac`, `Romain Thepaut`).
- **Layout:** 7 clean tabs (`dcc.Tabs`) matching the 4 queries + Tourism Bonus (corrected) + Ocean Temperature Bonus + Bonus++ Overfishing & Multi-Driver Synthesis.
- **Static Proof Export:** `export_dashboard_html()` saves `rendu/Laurent_dashboard.html` so the instructor has offline proof of all charts (`-2 pts` penalty protection).
