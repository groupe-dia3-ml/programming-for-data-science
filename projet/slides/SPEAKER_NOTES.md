# 10-Minute Group Presentation Script & Speaker Notes

This guide structures the **10-minute group oral defense** for all **6 team members** using [`rendu/slides.pdf`](../../rendu/slides.pdf). Every member has a balanced speaking slot (~1:30 to 2:00) and clearly presents both their KDD module and how the team split the work.

---

## Time Budget Summary (10:00 Total)

| Order | Speaker | Slides | Target Time | Core Focus |
| :---: | --- | :---: | :---: | --- |
| 1 | **Maxime Laurent** | Slides 1–3 | **2:00** | Introduction, research question, 6-member work split, EDA & data cleaning |
| 2 | **Baptiste Noailhac** | Slide 4 | **1:40** | Query 1 (Grouping & fatality rates) and Query 2 (Apriori association rules) |
| 3 | **Romain Thepaut** | Slide 5 | **1:35** | Query 3 (Hemisphere seasonality & 5-year Prophet forecast) |
| 4 | **Louis Le Forestier** | Slide 6 | **1:40** | Query 4 (GeoPandas spatial join, K-Means & OPTICS coastal hotspots) |
| 5 | **Fabien Ramel** | Slide 7 | **1:35** | External Bonus Dataset (World Bank Tourism `ST.INT.ARVL`, rates per 1M & correlation) |
| 6 | **Rayan Iguercha** | Slides 8–9 | **1:30** | Interactive Dash prototype, QA validation, key takeaways, limitations & demo transition |

---

## Slide-by-Slide Speaking Points

### Slide 1 — Cover: Global Shark Attack Reports (Maxime Laurent | 0:30)
- Greet the instructor and introduce the team of six: **Maxime Laurent, Louis Le Forestier, Baptiste Noailhac, Romain Thepaut, Fabien Ramel, and Rayan Iguercha**.
- State the project topic: an end-to-end Knowledge Discovery in Databases (KDD) analysis of the **Global Shark Attack File (GSAF)** enriched with **World Bank International Tourism Arrivals (`ST.INT.ARVL`)**.

### Slide 2 — Research Scope & Team Work Distribution (Maxime Laurent | 0:45)
- State the core multidimensional question: *How are global shark attacks distributed across time, seasons, activities, and coastal hotspots, and does the historical rise reflect higher risk or growing international tourism?*
- Highlight the three required dimensions: **When** (1960–2018), **Where** (coastal geocoding & country polygons), and **What** (activity, species, fatality).
- Briefly walk through the **6-member work distribution** so the jury sees everyone's concrete contribution:
  - **Maxime** built the EDA and cleaning pipeline (`data_loader.py`) and coordinated deliverables.
  - **Baptiste** built Query 1 (grouping/fatality) and Query 2 (Apriori rules).
  - **Romain** built Query 3 (seasonality & Prophet forecasting) and led slide design.
  - **Louis** designed the repo architecture, Query 4 (GeoPandas/K-Means/OPTICS), and the Dash dashboard (`dashboard.py`).
  - **Fabien** led the World Bank Tourism bonus analysis and exposure normalization.
  - **Rayan** led end-to-end notebook QA validation, dashboard walkthrough, and synthesis.

### Slide 3 — Step 1: Data Profiling & Cleaning (Maxime Laurent | 0:45)
- Raw `attacks.csv` has **25,723 rows and 24 columns**, including over 17,000 blank trailing rows. After cleaning and restricting to the modern reporting window (**1960–2018**), we retain **4,033 incidents**.
- Explain the 4 preprocessing decisions (all documented in Markdown inside `notebook.ipynb`):
  1. Dropped administrative/artifact columns (`href`, `pdf`, `Unnamed: 22/23`, `Investigator or Source`, etc.).
  2. Parsed `Month`, `Time_of_day`, and hemisphere-aware `Season`.
  3. Standardized `Country_clean` to World Bank names, grouped 7 activities and shark species, and cleaned `Fatal_clean`.
  4. Mapped coastal areas to coordinates (**76.0%** area-level coverage; 790 country-only rows excluded from clustering).
- **Transition:** *"With a clean, standardized table in place, I hand over to Baptiste for Queries 1 and 2."*

### Slide 4 — Queries 1 & 2: Grouping, Lethality & Apriori Rules (Baptiste Noailhac | 1:40)
- **Query 1 (Grouping):** The **United States** dominates raw reports (**1,756**), yet has a relatively low fatality rate (**3.59%**), compared with **Australia** (**704**, **10.80%**) and **South Africa** (**432**, **11.11%**). **Brazil** has fewer reports (**103**) but a striking **30.10%** fatality rate.
- By activity, **Surfing** leads volume (**1,257**, **5.25%** fatal), whereas **Swimming** (**22.15%**) and **Diving/Snorkeling** (**15.74%**) are much deadlier. By species, **Tiger Sharks (22.27%)** and **White Sharks (18.00%)** contrast sharply with **Reef/Nurse Sharks (0.00%)**.
- **Query 2 (Apriori):** Using `mlxtend` at **3% minimum support** and **lift >= 1.05**, we extracted **417 frequent itemsets** and **2,262 rules** (580 itemsets at 2% support).
- Point out the top rules: `Other Country + Unprovoked -> Fatal (Y)` has **lift = 2.96** (almost 3x baseline fatality), revealing a reporting bias where minor incidents are under-reported outside the top 3 countries; meanwhile `Wading + Non-Fatal -> US + Summer + Unprovoked` has **lift = 2.24** and **42.0% confidence**.
- **Transition:** *"Now that we know what characterizes reported incidents, Romain will present their seasonal timing and 5-year forecast."*

### Slide 5 — Query 3: Seasonality & Prophet Forecast (Romain Thepaut | 1:35)
- **Left chart (Seasonality):** Comparing monthly incident shares across hemispheres shows an exact **6-month inversion**: the **United States** peaks in **August (14.51%)**, while **Australia and South Africa** peak in **January (15.80%)**. This confirms that local summer beach attendance drives encounter volume.
- **Right table (Prophet Forecast):** Trained an annual `Prophet(interval_width=0.95)` model on complete years (**1960–2017**), plus monthly trend/seasonality decomposition.
- The 5-year forecast projects a gradual baseline increase from **111.9 reports in 2018** to **117.8 in 2022**, with wide 95% uncertainty bounds (**~64 to 165**), reflecting real year-to-year variability.
- **Transition:** *"Having analyzed when incidents occur, Louis will now show where they cluster spatially."*

### Slide 6 — Query 4: Spatial Analysis & Coastal Clusters (Louis Le Forestier | 1:40)
- Explain the spatial pipeline: **76.0%** area-level geocoding coverage, **2,434** spatial join (`sjoin`) matches against Natural Earth polygons in `GeoPandas`, and **790** country-only records excluded so centroids do not distort clustering.
- **K-Means (`k = 6`):** Partitions incidents into 6 oceanic coastal basins — led by **US Atlantic/Florida/Caribbean (1,294 reports, 3.17% fatal)**, **Australia & SW Pacific (760, 10.79%)**, and **Southern Africa (434, 12.44%)**, while **South America/Brazil (86)** stands out at **32.56% fatality**.
- **OPTICS comparison:** Unlike K-Means, OPTICS detects ultra-dense local hotspots (such as Florida, New South Wales, and KwaZulu-Natal) while isolating sparse coastlines as noise (`-1`).
- **Transition:** *"Does the US lead simply because of massive tourism volume? Fabien will answer this with our World Bank bonus dataset."*

### Slide 7 — Bonus (+1 pt): World Bank Tourism Normalization (Fabien Ramel | 1:35)
- We joined GSAF with **World Bank `ST.INT.ARVL`** over complete years **1995–2017**, yielding **1,365 matched country-years** across **64 countries** (including zero-incident years to avoid survivorship bias).
- **Key reversal:** The **United States** has the most raw reports (**1,170**) across 2.87B arrivals, giving only **0.41 reports per 1M arrivals**. Once normalized, **New Caledonia** jumps to **12.09 per 1M arrivals** (nearly **30x** the US rate) and **Australia** reaches **3.19** (~8x the US rate).
- **Correlation:** Across the pooled panel, Pearson **r = 0.384** (`p = 3.15e-49`) and Spearman **rho = 0.165** show a statistically significant positive link, though arrivals alone do not explain all regional risk differences (reports cover both residents and visitors).
- **Transition:** *"To bring all of these findings together interactively, Rayan will present our Dash prototype, QA checks, and conclusion."*

### Slide 8 — Interactive Dash Dashboard & QA Validation (Rayan Iguercha | 0:50)
- Show the live dashboard preview (`rendu/dashboard.html`): displays all **6 team member names**, both dataset titles, 4 top-level KPI cards, and **12 interactive Plotly charts** organized across all 4 queries + Tourism Bonus.
- Highlight that `projet/src/dashboard.py` provides live Dash filtering by year, country, and activity, while `rendu/dashboard.html` serves as a 100% self-contained offline proof.
- Confirm QA checks: `rendu/notebook.ipynb` executes cleanly top-to-bottom with 23 modular functions (`# Function / # Input / # Output`) and dedicated Markdown explanations for every indicator.

### Slide 9 — Conclusion, Limitations & Demo Transition (Rayan Iguercha | 0:40)
- Summarize the answer to the research question in two crisp points: local summer drives seasonal peaks in both hemispheres, and tourism growth partially tracks raw reports (`r = 0.384`) while exposure-adjusted rates completely reverse country rankings.
- Acknowledge data limitations transparently: reporting bias across countries, area-level geocoding, and lack of resident-vs-tourist beach-hour exposure.
- Transition smoothly to the live demo of `rendu/notebook.ipynb`, `rendu/dashboard.html`, and open Q&A with all 6 members.

---

## Likely Q&A Questions & Short Answers

1. **Why did you filter to 1960–2018?**
   Historical records before 1960 suffer from sparse reporting and missing dates; the Kaggle GSAF snapshot ends in 2018, and 1960–2017 provides complete annual series for Prophet.
2. **Why exclude 790 rows from spatial clustering?**
   Those records only had a country name without a coastal area; placing them at a country centroid would create artificial inland clusters.
3. **Why use both K-Means and OPTICS?**
   K-Means cleanly partitions all coastal records into 6 interpretable regional basins, while OPTICS validates which sub-regions are genuinely dense hotspots versus isolated noise (`-1`).
4. **Why is the US fatality rate (3.59%) so much lower than Brazil (30.10%) or "Other Countries"?**
   Two factors: (a) high reporting completeness in the US captures many minor non-fatal surfer/wader bites, whereas other countries disproportionately report severe or fatal events; (b) local species mix and emergency response access differ.
5. **Can the notebook run on any machine without manual data setup?**
   Yes — `rendu/notebook.ipynb` loads local files from `projet/data/` when present and automatically falls back to downloading the datasets if missing.
