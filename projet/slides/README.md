# Presentation Slides Guide (10-Minute Group Presentation + Live Demo + Q&A)

The 9-slide presentation is available as [`rendu/slides.pdf`](../../rendu/slides.pdf). Edit [`slides.html`](slides.html) to update content or styling, and follow [`SPEAKER_NOTES.md`](SPEAKER_NOTES.md) for the 6-member speaking script.

## Build Instructions

Rebuild `rendu/slides.pdf` from the repository root using Python and Chrome or Edge headless (no LaTeX installation required):

```bash
python projet/slides/build_slides.py
```

The cover illustration (`shark-cover.jpg`), vector/raster coastal map (`coastal-clusters.pdf` / `coastal-clusters.png`), and dashboard screenshot (`dashboard-preview.png`) live in `projet/slides/assets/`.

## 9-Slide Structure & 6-Member Speaking Split (10:00 Total + Q&A)

| Slide | Title | Speaker | Target Time | Key Content |
| :---: | --- | --- | :---: | --- |
| **1** | Global Shark Attack Reports (Cover) | Maxime Laurent | 0:30 | Project title, ESILV A4 DIA3, all 6 team members, GSAF + World Bank Tourism datasets. |
| **2** | Research Scope & Team Ownership | Maxime Laurent | 0:45 | Multidimensional problem statement (When / Where / What) and 6-member KDD work distribution. |
| **3** | Step 1: Data Profiling & Cleaning | Maxime Laurent | 0:45 | 25,723 raw rows to 4,033 cleaned incidents (1960–2018), dropped columns justification, country normalization, 76.0% area geocoding. |
| **4** | Queries 1 & 2: Grouping & Apriori | Baptiste Noailhac | 1:40 | Top 5 countries & fatality rates, activity/species contrast, 417 itemsets, 2,262 rules, top 3 Apriori rules (lift up to 2.96). |
| **5** | Query 3: Seasonality & Prophet Forecast | Romain Thepaut | 1:35 | Northern vs. Southern hemisphere inverted summer peaks (Aug 14.51% vs. Jan 15.80%) and 5-year Prophet forecast (2018–2022, 95% CI). |
| **6** | Query 4: Spatial Analysis & Coastal Clusters | Louis Le Forestier | 1:40 | GeoPandas `sjoin` (2,434 matches), 6 K-Means coastal basins map & summary table, OPTICS density hotspot comparison. |
| **7** | Bonus (+1 pt): World Bank Tourism | Fabien Ramel | 1:35 | Complete 1995–2017 panel (1,365 country-years, 64 countries), raw reports vs. reports per 1M arrivals (New Caledonia 12.09 vs. US 0.41), Pearson `r = 0.384`. |
| **8** | Interactive Dash Dashboard & QA | Rayan Iguercha | 0:50 | Visual preview of `rendu/dashboard.html` (12 Plotly charts, 6-member header), live filters, and notebook QA validation. |
| **9** | Key Takeaways & Live Demo Transition | Rayan Iguercha | 0:40 | Answers to the research question, data limitations, public GitHub URL, and live transition to `notebook.ipynb` + Dash demo. |

## Important Reminder

The oral defense is a **10-minute group presentation with Q&A** where all 6 team members present together. All 6 team members must attend (`-8 pts` penalty if anyone is absent) and be able to answer questions on `rendu/notebook.ipynb`.
