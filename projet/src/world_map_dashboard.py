# -*- coding: utf-8 -*-
# Interactive Full-Screen World Map Video Dashboard for Global Shark Attacks & Correlations
# Supports two auto-playing video modes:
#   1. Seasonal Video (Jan - Dec, Default): Hemisphere ocean temperatures sweep North/South
#      month by month while red shark attack dots follow the warm summer hemisphere.
#   2. Annual Video (1960 - 2017): Long-term ocean warming, coastal tourism, and overfishing.

import json
import math
import os
import socket
import threading
import webbrowser

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import dash
from dash import dcc, html, Input, Output, State

PROJECT_TITLE = "Global Shark Observatory: Seasonal Ocean Warming, Tourism & Fisheries"
DATASET_SUBTITLE = (
    "GSAF Shark Attacks | NOAA Ocean Temp | "
    "World Bank Tourism (ST.INT.ARVL) | FAO Fisheries & Overfishing"
)
TEAM_MEMBERS = "Maxime Laurent | Louis Le Forestier | Baptiste Noailhac | Romain Thepaut"

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
]
MONTH_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

# Function for loading official NOAA PSL ERSSTv5 1991-2020 Monthly Gridded Ocean SST (NetCDF)
# Input: nc_path (str) - path to projet/data/noaa_ersst_v5_ltm.nc
# Output: dictionary with lon (-180..180), lat (-88..88), sst (12, 89, 180) in C, and real North/South monthly means
def load_noaa_ersst_grid(nc_path):
    from scipy.io import netcdf_file

    if not os.path.exists(nc_path):
        raise FileNotFoundError(
            f"NOAA ERSSTv5 grid not found at '{nc_path}'. "
            "Download from https://downloads.psl.noaa.gov/Datasets/noaa.ersst.v5/sst.mon.ltm.1991-2020.nc"
        )

    with netcdf_file(nc_path, "r", mmap=False) as f:
        lat = f.variables["lat"].data.astype(float).copy()
        lon_raw = f.variables["lon"].data.astype(float).copy()
        sst_raw = f.variables["sst"].data.astype(float).copy()

    # Mask NetCDF missing/land fill values (NOAA uses ~-9.96921e+36 for land)
    sst_clean = np.where((sst_raw < -5.0) | (sst_raw > 45.0), np.nan, sst_raw)

    # Convert longitude from [0, 358] to [-180, 180] and sort ascending
    lon_shifted = np.where(lon_raw > 180.0, lon_raw - 360.0, lon_raw)
    order = np.argsort(lon_shifted)
    lon = lon_shifted[order]
    sst = sst_clean[:, :, order]

    # Sort latitude ascending (-88 to +88)
    if lat[0] > lat[-1]:
        lat = lat[::-1]
        sst = sst[:, ::-1, :]

    # Compute REAL monthly mean ocean SST across shark-affected subtropical/temperate belts (15-45 deg N & S)
    north_mask = (lat >= 15.0) & (lat <= 45.0)
    south_mask = (lat >= -45.0) & (lat <= -15.0)
    north_monthly_sst = [round(float(np.nanmean(sst[m, north_mask, :])), 2) for m in range(12)]
    south_monthly_sst = [round(float(np.nanmean(sst[m, south_mask, :])), 2) for m in range(12)]

    return {
        "lat": lat,
        "lon": lon,
        "sst": sst,
        "north_monthly_sst": north_monthly_sst,
        "south_monthly_sst": south_monthly_sst,
    }

# Built-in coastal centroid fallback for countries not present in locations_geocoded.csv
COUNTRY_COAST_FALLBACK = {
    "Italy": (41.2, 13.5), "Philippines": (12.8, 122.0), "Hong Kong SAR, China": (22.25, 114.2),
    "French Polynesia": (-17.65, -149.45), "United Kingdom": (50.6, -3.5), "Tonga": (-21.15, -175.2),
    "Panama": (8.6, -79.8), "Vanuatu": (-16.5, 167.5), "Indonesia": (-8.4, 115.2),
    "Spain": (39.5, 2.6), "Greece": (37.5, 24.0), "Japan": (33.5, 135.5),
    "Cuba": (22.5, -80.5), "Jamaica": (18.1, -77.3), "Costa Rica": (9.7, -84.8),
    "Chile": (-33.0, -71.7), "Thailand": (8.0, 98.4), "India": (15.4, 73.8),
    "Sri Lanka": (6.2, 80.5), "Israel": (32.1, 34.75), "Ecuador": (-1.5, -80.8),
    "Senegal": (14.7, -17.45), "Kenya": (-4.05, 39.7), "Madagascar": (-18.15, 49.4),
    "Mauritius": (-20.2, 57.5), "Seychelles": (-4.65, 55.45), "Solomon Islands": (-9.4, 160.0),
    "Samoa": (-13.8, -172.0), "Marshall Islands": (7.1, 171.2), "China": (22.5, 114.5),
    "Croatia": (43.5, 16.4), "Portugal": (38.7, -9.3), "France": (43.3, 5.4),
    "Iran, Islamic Rep.": (27.1, 56.2), "Venezuela, RB": (10.6, -66.9), "Colombia": (10.4, -75.5),
    "Dominican Republic": (18.6, -68.4), "Bermuda": (32.3, -64.8), "Turks & Caicos": (21.8, -72.2),
    "Cayman Islands": (19.3, -81.3), "Puerto Rico": (18.45, -66.1), "Mozambique": (-25.9, 32.7),
    "Papua New Guinea": (-9.45, 147.2), "Fiji": (-17.8, 177.9), "New Caledonia": (-22.25, 166.45),
    "Reunion": (-21.1, 55.3), "Bahamas, The": (25.05, -77.35), "Egypt, Arab Rep.": (27.85, 34.3),
    "Mexico": (20.6, -87.1), "Brazil": (-8.05, -34.85), "New Zealand": (-36.85, 174.8),
    "South Africa": (-33.95, 25.6), "Australia": (-28.0, 153.45), "United States": (28.5, -80.6),
    "Viet Nam": (12.25, 109.2), "Korea, Rep.": (35.1, 129.1), "Malaysia": (5.4, 100.3),
    "Maldives": (4.17, 73.5), "Tanzania": (-6.8, 39.3), "Somalia": (2.05, 45.35),
    "Yemen, Rep.": (12.8, 45.0), "Oman": (23.6, 58.6), "United Arab Emirates": (25.2, 55.25),
    "Saudi Arabia": (21.5, 39.1), "Turkiye": (36.8, 30.7), "Canada": (44.6, -63.5),
    "Argentina": (-38.0, -57.5), "Uruguay": (-34.9, -54.9), "Peru": (-12.1, -77.1),
    "Belize": (17.5, -88.2), "Honduras": (16.3, -86.5), "Nicaragua": (11.2, -85.8),
    "El Salvador": (13.5, -89.3), "Trinidad and Tobago": (10.7, -61.5), "Barbados": (13.1, -59.6),
    "St. Martin (French part)": (18.07, -63.05), "Russian Federation": (43.1, 131.9), "Taiwan": (23.7, 121.6),
}

WB_AGGREGATE_CODES = {
    "WLD", "AFE", "AFW", "ARB", "CEB", "CSS", "EAP", "EAR", "EAS", "ECA", "ECS",
    "EMU", "EUU", "FCS", "HIC", "HPC", "IBD", "IBT", "IDA", "IDB", "IDX", "INX",
    "LAC", "LCN", "LDC", "LIC", "LMC", "LMY", "LTE", "MEA", "MIC", "MNA", "NAC",
    "OED", "OSS", "PRE", "PSS", "PST", "SAS", "SSA", "SSF", "SST", "TEA", "TEC",
    "TLA", "TMN", "TSA", "TSS", "UMC",
}


# Function for interpolating an RGB color across a cool-blue to warm-coral thermal scale
# Input: t (float in [0, 1]), alpha (float or None)
# Output: hex color string (if alpha is None) or rgba() string
def _thermal_color(t, alpha=None):
    t = max(0.0, min(1.0, float(t)))
    stops = [
        (0.00, (96, 165, 235)),
        (0.35, (147, 206, 232)),
        (0.68, (245, 194, 140)),
        (1.00, (239, 118, 86)),
    ]
    r, g, b = stops[-1][1]
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t <= t1:
            local = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            r = int(round(c0[0] + (c1[0] - c0[0]) * local))
            g = int(round(c0[1] + (c1[1] - c0[1]) * local))
            b = int(round(c0[2] + (c1[2] - c0[2]) * local))
            break
    if alpha is not None:
        return f"rgba({r},{g},{b},{alpha:.2f})"
    return f"#{r:02X}{g:02X}{b:02X}"


# Function for mapping an annual NOAA ocean anomaly (C) to an ocean hex color
# Input: anomaly (float) - NOAA global ocean temperature departure in degrees Celsius
# Output: hex color string
def anomaly_to_ocean_color(anomaly):
    if anomaly is None or pd.isna(anomaly):
        return "#B8DDF5"
    t = (float(anomaly) - (-0.10)) / 0.80
    return _thermal_color(t)


# Major global ocean currents with realistic curved trajectories (lat, lon) and thermal profiles
# Each current shifts color and intensity dynamically by month/season and climate anomaly
OCEAN_CURRENTS = [
    {
        "name": "Gulf Stream (Warm)",
        "hemi": "North",
        "base_c": 23.5,
        "amp_c": 5.5,
        "lat": [18, 22, 25, 29, 34, 38, 42, 47, 52],
        "lon": [-82, -85, -80, -79, -74, -64, -50, -32, -14],
    },
    {
        "name": "Caribbean & Loop Current (Warm)",
        "hemi": "North",
        "base_c": 27.5,
        "amp_c": 2.2,
        "lat": [12, 15, 19, 23, 25, 24],
        "lon": [-62, -70, -78, -86, -88, -82],
    },
    {
        "name": "California Current (Cool)",
        "hemi": "North",
        "base_c": 15.0,
        "amp_c": 4.2,
        "lat": [48, 43, 38, 33, 28, 22],
        "lon": [-132, -128, -125, -121, -117, -112],
    },
    {
        "name": "Kuroshio Current (Warm)",
        "hemi": "North",
        "base_c": 23.0,
        "amp_c": 5.2,
        "lat": [14, 20, 26, 32, 36, 39, 41],
        "lon": [126, 124, 126, 134, 143, 156, 172],
    },
    {
        "name": "North Equatorial Pacific (Warm)",
        "hemi": "North",
        "base_c": 27.2,
        "amp_c": 1.6,
        "lat": [14, 16, 19, 20, 19],
        "lon": [-115, -132, -150, -165, -178],
    },
    {
        "name": "North Equatorial Atlantic (Warm)",
        "hemi": "North",
        "base_c": 26.2,
        "amp_c": 2.0,
        "lat": [14, 15, 16, 17, 16],
        "lon": [-20, -32, -44, -54, -62],
    },
    {
        "name": "East Australian Current (Warm)",
        "hemi": "South",
        "base_c": 22.8,
        "amp_c": 4.8,
        "lat": [-14, -19, -25, -31, -36, -41, -43],
        "lon": [152, 153, 155, 154, 152, 150, 156],
    },
    {
        "name": "Leeuwin / West Australian Current",
        "hemi": "South",
        "base_c": 20.5,
        "amp_c": 4.0,
        "lat": [-16, -22, -28, -34, -36],
        "lon": [116, 112, 112, 114, 122],
    },
    {
        "name": "Agulhas Current (Warm)",
        "hemi": "South",
        "base_c": 22.5,
        "amp_c": 4.5,
        "lat": [-14, -20, -26, -32, -36, -39],
        "lon": [42, 39, 35, 30, 24, 19],
    },
    {
        "name": "Benguela Current (Cool)",
        "hemi": "South",
        "base_c": 15.2,
        "amp_c": 3.5,
        "lat": [-35, -29, -23, -17, -11],
        "lon": [16, 13, 11, 10, 8],
    },
    {
        "name": "Brazil Current (Warm)",
        "hemi": "South",
        "base_c": 23.2,
        "amp_c": 4.4,
        "lat": [-8, -14, -21, -28, -34, -39],
        "lon": [-33, -36, -39, -45, -50, -53],
    },
    {
        "name": "Humboldt / Peru Current (Cold)",
        "hemi": "South",
        "base_c": 14.0,
        "amp_c": 3.5,
        "lat": [-44, -36, -28, -20, -12, -5],
        "lon": [-77, -75, -74, -75, -79, -84],
    },
    {
        "name": "South Equatorial Indian (Warm)",
        "hemi": "South",
        "base_c": 26.8,
        "amp_c": 2.2,
        "lat": [-12, -13, -14, -15, -14],
        "lon": [108, 92, 76, 60, 46],
    },
    {
        "name": "Antarctic Circumpolar (Cold)",
        "hemi": "South",
        "base_c": 4.5,
        "amp_c": 2.0,
        "lat": [-53, -55, -54, -52, -54, -55, -53],
        "lon": [-170, -110, -50, 10, 70, 130, 175],
    },
]


# Function for mapping an absolute ocean current temperature (4 C to 30 C) to a vivid thermal color
# Input: sst_c (float) - current temperature in degrees Celsius, alpha (float)
# Output: rgba() color string (Arctic Blue -> Cool Marine -> Teal -> Warm Gold -> Hot Coral-Red)
def sst_to_rgba(sst_c, alpha=0.88):
    t = max(0.0, min(1.0, (float(sst_c) - 4.0) / 25.5))
    stops = [
        (0.00, (29, 78, 216)),    # ~4 C  Cold polar/upwelling current
        (0.32, (14, 165, 233)),   # ~12 C Cool temperate current
        (0.56, (20, 184, 166)),   # ~18 C Mild coastal current
        (0.76, (245, 158, 11)),   # ~23 C Warm subtropical current
        (1.00, (239, 68, 68)),    # ~29.5 C Hot tropical / peak summer current
    ]
    r, g, b = stops[-1][1]
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t <= t1:
            local = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            r = int(round(c0[0] + (c1[0] - c0[0]) * local))
            g = int(round(c0[1] + (c1[1] - c0[1]) * local))
            b = int(round(c0[2] + (c1[2] - c0[2]) * local))
            break
    return f"rgba({r},{g},{b},{alpha:.2f})"


# Function for building curved ocean current ribbons colored by seasonal or annual temperature
# Input: month (int 1-12 or None), annual_anomaly (float)
# Output: list of current dicts with lat, lon, glow_color, core_color, width, and hover text
def build_ocean_currents(month=None, annual_anomaly=0.0):
    currents = []
    for cur in OCEAN_CURRENTS:
        seasonal_shift = 0.0
        if month is not None:
            peak_m = 8.0 if cur["hemi"] == "North" else 2.0
            seasonal_shift = cur["amp_c"] * math.cos(2.0 * math.pi * (float(month) - peak_m) / 12.0)
        sst = round(max(2.0, min(31.0, cur["base_c"] + seasonal_shift + float(annual_anomaly or 0.0))), 1)
        # Warmer currents pulse slightly wider to emphasize seasonal thermal energy
        core_w = round(3.4 + max(0.0, (sst - 12.0) / 8.0), 1)
        currents.append({
            "name": cur["name"],
            "lat": cur["lat"],
            "lon": cur["lon"],
            "sst": sst,
            "glow_color": sst_to_rgba(sst, alpha=0.26),
            "core_color": sst_to_rgba(sst, alpha=0.88),
            "core_width": core_w,
            "text": f"<b>{cur['name']}</b><br>Sea Temp: {sst:.1f} C",
        })
    return currents


# Function for assembling both Seasonal (Jan-Dec) and Annual (1960-2017) world map video data
# Input: cleaned shark_df, geo_df, raw tourism_df, raw ocean_df, raw fisheries_df, raw overfished_df, start_year, end_year
# Output: JSON-serializable dictionary powering both Dash live app and standalone interactive HTML video
def build_world_map_data(
    shark_df,
    geo_df,
    tourism_df,
    ocean_df,
    fisheries_df,
    overfished_df,
    start_year=1960,
    end_year=2017,
):
    from data_loader import (
        SOUTHERN_HEMISPHERE_COUNTRIES,
        _clean_country_name,
        clean_and_merge_tourism,
        clean_and_merge_ocean_temp,
        clean_and_merge_fisheries,
    )
    from indicators import (
        query_tourism_enrichment,
        query_ocean_temperature_enrichment,
        query_fisheries_overfishing_enrichment,
    )
    from scipy.stats import pearsonr

    years = list(range(start_year, end_year + 1))

    # 1. Compute canonical global correlation benchmarks
    t_panel = clean_and_merge_tourism(shark_df, tourism_df, end_year=end_year)
    t_res = query_tourism_enrichment(t_panel)
    o_merged = clean_and_merge_ocean_temp(shark_df, ocean_df, end_year=end_year)
    o_res = query_ocean_temperature_enrichment(o_merged, shark_df=shark_df)
    f_merged = clean_and_merge_fisheries(shark_df, fisheries_df, overfished_df, end_year=end_year)
    f_res = query_fisheries_overfishing_enrichment(
        f_merged,
        tourism_trends=t_res["global_trends"],
        ocean_annual=o_res["annual_df"],
    )

    o_ann = o_res["annual_df"].set_index("Year")
    t_glob = t_res["global_trends"].set_index("Year")
    f_glob = f_res["global_df"].set_index("Year")
    ov_glob = f_res["overfished_df"].set_index("Year") if not f_res["overfished_df"].empty else pd.DataFrame()

    # 2. Country-level coastal tourism & fisheries lookups (annual + 2015-2017 modern baseline for seasonal view)
    year_strs = [str(y) for y in years]
    t_cols = [c for c in year_strs if c in tourism_df.columns]
    f_cols = [c for c in year_strs if c in fisheries_df.columns]

    t_long = pd.melt(
        tourism_df[~tourism_df["Country Code"].isin(WB_AGGREGATE_CODES)],
        id_vars=["Country Name", "Country Code"],
        value_vars=t_cols,
        var_name="Year",
        value_name="Arrivals",
    )
    t_long["Year"] = t_long["Year"].astype(int)
    t_long["Country_clean"] = t_long["Country Name"].apply(_clean_country_name)

    f_long = pd.melt(
        fisheries_df[~fisheries_df["Country Code"].isin(WB_AGGREGATE_CODES)],
        id_vars=["Country Name", "Country Code"],
        value_vars=f_cols,
        var_name="Year",
        value_name="Capture_MT",
    )
    f_long["Year"] = f_long["Year"].astype(int)
    f_long["Country_clean"] = f_long["Country Name"].apply(_clean_country_name)

    country_year = pd.merge(
        f_long[["Country Code", "Country_clean", "Year", "Capture_MT"]],
        t_long[["Country Code", "Year", "Arrivals"]],
        on=["Country Code", "Year"],
        how="outer",
    )
    code_to_name = (
        pd.concat([
            f_long[["Country Code", "Country_clean"]],
            t_long[["Country Code", "Country_clean"]],
        ])
        .dropna()
        .drop_duplicates(subset=["Country Code"])
        .set_index("Country Code")["Country_clean"]
        .to_dict()
    )
    country_year["Country_clean"] = country_year["Country_clean"].fillna(
        country_year["Country Code"].map(code_to_name)
    )

    # 3. Geolocate all 1960-2017 shark attacks with country coastal centroid fallback
    shark_period = shark_df[(shark_df["Year"] >= start_year) & (shark_df["Year"] <= end_year)].copy()
    shark_geo = pd.merge(shark_period, geo_df, on=["Country_clean", "Area_clean"], how="left")

    geo_centroids = geo_df.groupby("Country_clean")[["latitude", "longitude"]].mean().to_dict("index")
    lats, lons = [], []
    for _, row in shark_geo.iterrows():
        lat, lon = row["latitude"], row["longitude"]
        if pd.isna(lat) or pd.isna(lon):
            c = row["Country_clean"]
            if c in geo_centroids:
                lat = geo_centroids[c]["latitude"]
                lon = geo_centroids[c]["longitude"]
            elif c in COUNTRY_COAST_FALLBACK:
                lat, lon = COUNTRY_COAST_FALLBACK[c]
        lats.append(lat)
        lons.append(lon)
    shark_geo["lat"] = lats
    shark_geo["lon"] = lons
    shark_geo = shark_geo.dropna(subset=["lat", "lon"]).copy()
    shark_geo["Hemisphere"] = shark_geo["Country_clean"].apply(
        lambda c: "South" if c in SOUTHERN_HEMISPHERE_COUNTRIES else "North"
    )

    def _add_jitter(df_in, group_col):
        df_out = df_in.copy()
        dup_rank = df_out.groupby([group_col, "lat", "lon"]).cumcount()
        angle = dup_rank * 2.39996
        radius = np.where(dup_rank > 0, 0.24 * np.sqrt(dup_rank), 0.0)
        df_out["lat_plot"] = (df_out["lat"] + radius * np.sin(angle)).round(3)
        df_out["lon_plot"] = (df_out["lon"] + radius * np.cos(angle)).round(3)
        return df_out

    def _pack_dots(sub_df, time_lbl):
        if sub_df.empty:
            return {"lat": [], "lon": [], "text": []}
        texts = [
            f"<b>{a}</b> ({c})<br>Activity: {act} | Fatal: {ft} | {time_lbl}: {yr}"
            for a, c, act, ft, yr in zip(
                sub_df["Area_clean"],
                sub_df["Country_clean"],
                sub_df["Activity_group"],
                sub_df["Fatal_clean"],
                sub_df["Year"],
            )
        ]
        return {
            "lat": sub_df["lat_plot"].tolist(),
            "lon": sub_df["lon_plot"].tolist(),
            "text": texts,
        }

    # 4. Build SEASONAL VIDEO DATA (Months 1..12, aligned strictly on 1995-2017 to match Tourism & NOAA ERSSTv5)
    shark_m = shark_geo[(shark_geo["Year"] >= 1995) & (shark_geo["Year"] <= end_year)].dropna(subset=["Month"]).copy()
    shark_m["Month"] = shark_m["Month"].astype(int)
    shark_m = _add_jitter(shark_m, "Month")

    # Modern country tourism & fisheries baseline (2015 average) for seasonal coastal shading
    cy_base = country_year[country_year["Year"] == 2015].copy()
    base_iso, base_t, base_f, base_hover = [], [], [], []
    for _, r in cy_base.iterrows():
        arr, cap = r["Arrivals"], r["Capture_MT"]
        if pd.isna(arr) and pd.isna(cap):
            continue
        arr_m = round(float(arr) / 1e6, 2) if pd.notna(arr) else None
        cap_kt = round(float(cap) / 1e3, 1) if pd.notna(cap) else None
        base_iso.append(r["Country Code"])
        base_t.append(round(math.log10(arr_m + 1.0), 3) if arr_m is not None else None)
        base_f.append(round(math.log10(cap_kt + 1.0), 3) if cap_kt is not None else None)
        base_hover.append(
            f"<b>{r['Country_clean']}</b><br>"
            f"Coastal Tourism (2015): {f'{arr_m:,.2f} M' if arr_m is not None else 'N/A'}<br>"
            f"Capture Fisheries (2015): {f'{cap_kt:,.1f} k MT' if cap_kt is not None else 'N/A'}"
        )
    seasonal_countries = {"iso3": base_iso, "tourism_log": base_t, "fisheries_log": base_f, "text": base_hover}

    # Load real NOAA ERSSTv5 monthly ocean SST means (15-45 deg N & S)
    default_nc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/noaa_ersst_v5_ltm.nc")
    ersst = load_noaa_ersst_grid(default_nc)
    north_sst_series = ersst["north_monthly_sst"]
    south_sst_series = ersst["south_monthly_sst"]

    # Monthly hemisphere totals and REAL seasonal SST correlations (NOAA ERSSTv5)
    m_north_counts, m_south_counts = [], []
    for m in range(1, 13):
        sub_m = shark_m[shark_m["Month"] == m]
        m_north_counts.append(int((sub_m["Hemisphere"] == "North").sum()))
        m_south_counts.append(int((sub_m["Hemisphere"] == "South").sum()))

    r_north_sst, _ = pearsonr(north_sst_series, m_north_counts)
    r_south_sst, _ = pearsonr(south_sst_series, m_south_counts)
    max_hemi_m = max(max(m_north_counts), max(m_south_counts))

    seasonal = {}
    for m in range(1, 13):
        sub_m = shark_m[shark_m["Month"] == m]
        # Plot 100% of the exact same 1995-2017 attacks shown in the HUD (zero truncation / zero mismatch)
        nf_m = sub_m[sub_m["Fatal_clean"] != "Y"]
        fat_m = sub_m[sub_m["Fatal_clean"] == "Y"]

        n_cnt = m_north_counts[m - 1]
        s_cnt = m_south_counts[m - 1]
        tot_m = n_cnt + s_cnt
        n_sst = north_sst_series[m - 1]
        s_sst = south_sst_series[m - 1]

        if m in [6, 7, 8]:
            season_lbl = "Northern Summer / Southern Winter"
        elif m in [12, 1, 2]:
            season_lbl = "Southern Summer / Northern Winter"
        elif m in [3, 4, 5]:
            season_lbl = "Northern Spring / Southern Autumn"
        else:
            season_lbl = "Northern Autumn / Southern Spring"

        seasonal[str(m)] = {
            "month": m,
            "month_name": MONTH_NAMES[m - 1],
            "season_label": season_lbl,
            "currents": build_ocean_currents(month=m, annual_anomaly=0.35),
            "kpis": {
                "total_attacks": tot_m,
                "north_attacks": n_cnt,
                "south_attacks": s_cnt,
                "north_sst_c": n_sst,
                "south_sst_c": s_sst,
                "bars": {
                    "north_attacks": round((n_cnt / max_hemi_m) * 100.0, 1),
                    "north_sst": round(((n_sst - 15.0) / 14.0) * 100.0, 1),
                    "south_attacks": round((s_cnt / max_hemi_m) * 100.0, 1),
                    "south_sst": round(((s_sst - 15.0) / 14.0) * 100.0, 1),
                    "total_attacks": round((tot_m / max(n + s for n, s in zip(m_north_counts, m_south_counts))) * 100.0, 1),
                },
            },
            "non_fatal_dots": _pack_dots(nf_m, "Year"),
            "fatal_dots": _pack_dots(fat_m, "Year"),
        }

    # 5. Build ANNUAL VIDEO DATA (1960-2017)
    shark_y = _add_jitter(shark_geo, "Year")
    c_att_counts = shark_period.groupby(["Country_clean", "Year"]).size().to_dict()

    bounds = {
        "attacks_max": int(o_ann["total_attacks"].max()),
        "temp_min": float(o_ann["Temp_Anomaly"].min()),
        "temp_max": float(o_ann["Temp_Anomaly"].max()),
        "tourism_max": float(t_glob["total_arrivals"].max()) / 1e9 if not t_glob.empty else 2.3,
        "overfished_max": float(ov_glob["overexploited_fish"].max()) if not ov_glob.empty else 35.0,
        "fisheries_max": float(f_glob["Capture_Million_MT"].max()) if not f_glob.empty else 96.0,
    }

    ov_unp_row = f_res["overfished_corr"][f_res["overfished_corr"]["indicator"] == "Unprovoked Attacks"]
    r_overfish = float(ov_unp_row["pearson_r"].values[0]) if not ov_unp_row.empty else 0.87
    correlations = {
        "north_seasonal_r": round(float(r_north_sst), 2),
        "south_seasonal_r": round(float(r_south_sst), 2),
        "tourism_nf_r": round(float(t_res["pearson_corr"]), 2),
        "ocean_nf_r": round(float(o_res["pearson_non_fatal"]), 2),
        "overfished_unp_r": round(r_overfish, 2),
        "australia_fish_r": round(float(f_res["australia_pearson_r"]), 2),
    }

    yearly = {}
    for y in years:
        y_int = int(y)
        tot_att = int(o_ann.loc[y_int, "total_attacks"]) if y_int in o_ann.index else 0
        nf_att = int(o_ann.loc[y_int, "non_fatal_attacks"]) if y_int in o_ann.index else 0
        fat_att = int(o_ann.loc[y_int, "fatal_attacks"]) if y_int in o_ann.index else 0
        temp_c = round(float(o_ann.loc[y_int, "Temp_Anomaly"]), 2) if y_int in o_ann.index else None
        ocean_hex = anomaly_to_ocean_color(temp_c)
        tourism_b = round(float(t_glob.loc[y_int, "total_arrivals"]) / 1e9, 2) if y_int in t_glob.index else None
        overfish_pct = (
            round(float(ov_glob.loc[y_int, "overexploited_fish"]), 1)
            if (not ov_glob.empty and y_int in ov_glob.index) else None
        )
        fish_m_mt = round(float(f_glob.loc[y_int, "Capture_Million_MT"]), 1) if y_int in f_glob.index else None

        s_yr = shark_y[shark_y["Year"] == y_int]
        cy = country_year[country_year["Year"] == y_int]
        iso_list, t_vals, f_vals, hover_list = [], [], [], []
        for _, r in cy.iterrows():
            arr, cap = r["Arrivals"], r["Capture_MT"]
            if pd.isna(arr) and pd.isna(cap):
                continue
            cname = str(r["Country_clean"])
            arr_m = round(float(arr) / 1e6, 2) if pd.notna(arr) else None
            cap_kt = round(float(cap) / 1e3, 1) if pd.notna(cap) else None
            c_att = int(c_att_counts.get((cname, y_int), 0))
            iso_list.append(r["Country Code"])
            t_vals.append(round(math.log10(arr_m + 1.0), 3) if arr_m is not None else None)
            f_vals.append(round(math.log10(cap_kt + 1.0), 3) if cap_kt is not None else None)
            hover_list.append(
                f"<b>{cname} ({y_int})</b><br>Shark Attacks: {c_att}<br>"
                f"Coastal Tourism: {f'{arr_m:,.2f} M' if arr_m is not None else 'N/A (<1995)'}<br>"
                f"Capture Fisheries: {f'{cap_kt:,.1f} k MT' if cap_kt is not None else 'N/A'}"
            )

        yearly[str(y_int)] = {
            "year": y_int,
            "currents": build_ocean_currents(month=None, annual_anomaly=(temp_c or 0.0) * 3.5),
            "kpis": {
                "attacks": tot_att,
                "non_fatal": nf_att,
                "fatal": fat_att,
                "temp_c": temp_c,
                "ocean_color": ocean_hex,
                "tourism_b": tourism_b,
                "overfished_pct": overfish_pct,
                "fisheries_m_mt": fish_m_mt,
                "bars": {
                    "attacks": round(min(100.0, (tot_att / bounds["attacks_max"]) * 100.0), 1),
                    "temp": round(max(5.0, min(100.0, ((temp_c - bounds["temp_min"]) / (bounds["temp_max"] - bounds["temp_min"])) * 100.0)), 1) if temp_c is not None else 0.0,
                    "tourism": round(min(100.0, (tourism_b / bounds["tourism_max"]) * 100.0), 1) if tourism_b is not None else 0.0,
                    "overfished": round(min(100.0, (overfish_pct / bounds["overfished_max"]) * 100.0), 1) if overfish_pct is not None else 0.0,
                    "fisheries": round(min(100.0, (fish_m_mt / bounds["fisheries_max"]) * 100.0), 1) if fish_m_mt is not None else 0.0,
                },
            },
            "non_fatal_dots": _pack_dots(s_yr[s_yr["Fatal_clean"] != "Y"], "Year"),
            "fatal_dots": _pack_dots(s_yr[s_yr["Fatal_clean"] == "Y"], "Year"),
            "countries": {"iso3": iso_list, "tourism_log": t_vals, "fisheries_log": f_vals, "text": hover_list},
        }

    return {
        "years": years,
        "default_year": 2015 if 2015 in years else years[-1],
        "default_month": 1,
        "bounds": bounds,
        "correlations": correlations,
        "seasonal_countries": seasonal_countries,
        "seasonal": seasonal,
        "yearly": yearly,
    }


# Function for building the Plotly World Map figure for either Seasonal (Month 1-12) or Annual (Year) mode
# Input: map_data (dict), mode (str: 'seasonal' or 'annual'), step_val (int), coast_layer (str: 'tourism' or 'fisheries')
# Output: Plotly go.Figure with dynamic ocean temperature colors, coastal shading, and red attack dots
def build_world_map_figure(map_data, mode="seasonal", step_val=1, coast_layer="tourism"):
    is_fish = coast_layer == "fisheries"
    colorscale = (
        [[0.0, "#F1F5F9"], [0.35, "#CCFBF1"], [0.7, "#2DD4BF"], [1.0, "#0F766E"]]
        if is_fish
        else [[0.0, "#F1F5F9"], [0.35, "#DBEAFE"], [0.7, "#60A5FA"], [1.0, "#1D4ED8"]]
    )
    zmax = 4.2 if is_fish else 2.4

    fig = go.Figure()

    if mode == "seasonal":
        sd = map_data["seasonal"][str(int(step_val))]
        countries = map_data["seasonal_countries"]
        ocean_bg = "#D8E9F8"
        nf = sd["non_fatal_dots"]
        fat = sd["fatal_dots"]
        currents = sd["currents"]
    else:
        yd = map_data["yearly"][str(int(step_val))]
        countries = yd["countries"]
        ocean_bg = "#D8E9F8"
        nf = yd["non_fatal_dots"]
        fat = yd["fatal_dots"]
        currents = yd["currents"]

    # Trace 1: Coastal Country Choropleth (Tourism or Fisheries)
    fig.add_trace(go.Choropleth(
        locations=countries["iso3"],
        z=countries["fisheries_log"] if is_fish else countries["tourism_log"],
        text=countries["text"],
        hoverinfo="text",
        locationmode="ISO-3",
        colorscale=colorscale,
        zmin=0, zmax=zmax,
        showscale=False,
        marker_line_color="#475569",
        marker_line_width=0.5,
    ))

    # Flowing Curved Ocean Currents (outer thermal glow + crisp inner stream)
    for cur in currents:
        fig.add_trace(go.Scattergeo(
            lat=cur["lat"],
            lon=cur["lon"],
            mode="lines",
            line=dict(color=cur["glow_color"], width=15),
            hoverinfo="skip",
            showlegend=False,
        ))
        fig.add_trace(go.Scattergeo(
            lat=cur["lat"],
            lon=cur["lon"],
            mode="lines",
            line=dict(color=cur["core_color"], width=cur["core_width"]),
            text=[cur["text"]] * len(cur["lat"]),
            hoverinfo="text",
            showlegend=False,
        ))

    # Equator divider line
    fig.add_trace(go.Scattergeo(
        lat=[0, 0],
        lon=[-180, 180],
        mode="lines",
        line=dict(color="rgba(15, 23, 42, 0.25)", width=1.0, dash="dot"),
        hoverinfo="skip",
        showlegend=False,
    ))

    # Red Shark Attack Dots (Non-Fatal + Fatal)
    fig.add_trace(go.Scattergeo(
        lat=nf["lat"], lon=nf["lon"], text=nf["text"], hoverinfo="text",
        mode="markers",
        marker=dict(size=9, color="#EF4444", opacity=0.92, line=dict(color="#FFFFFF", width=0.9)),
    ))
    fig.add_trace(go.Scattergeo(
        lat=fat["lat"], lon=fat["lon"], text=fat["text"], hoverinfo="text",
        mode="markers",
        marker=dict(size=12, color="#991B1B", opacity=0.96, line=dict(color="#FEF2F2", width=1.4)),
    ))

    fig.update_geos(
        projection_type="natural earth",
        bgcolor=ocean_bg,
        showocean=True,
        oceancolor=ocean_bg,
        showland=True,
        landcolor="#E2E8F0",
        showcoastlines=True,
        coastlinecolor="#475569",
        coastlinewidth=0.7,
        showcountries=True,
        countrycolor="#94A3B8",
        countrywidth=0.4,
        showframe=False,
        lataxis_range=[-58, 78],
    )
    fig.update_layout(
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor=ocean_bg,
        plot_bgcolor=ocean_bg,
        showlegend=False,
        uirevision="world-map-constant",
    )
    return fig


# Function for creating a single KPI progress-bar row inside the top-right Dash HUD
# Input: label (str), value_str (str), sub_str (str), pct (float), color (str)
# Output: Dash html.Div component
def _dash_hud_bar_row(label, value_str, sub_str, pct, color):
    return html.Div(
        [
            html.Div(
                [
                    html.Span(label, style={"fontSize": "11.5px", "fontWeight": "600", "color": "#1E293B"}),
                    html.Span(value_str, style={"fontSize": "12.5px", "fontWeight": "800", "color": color}),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "baseline"},
            ),
            html.Div(
                html.Div(
                    style={
                        "width": f"{max(0.0, min(100.0, pct))}%",
                        "height": "100%",
                        "backgroundColor": color,
                        "borderRadius": "999px",
                        "transition": "width 0.3s ease",
                    }
                ),
                style={
                    "width": "100%",
                    "height": "8px",
                    "backgroundColor": "#E2E8F0",
                    "borderRadius": "999px",
                    "overflow": "hidden",
                    "margin": "4px 0 2px 0",
                },
            ),
            html.Div(sub_str, style={"fontSize": "10px", "color": "#64748B"}),
        ],
        style={"marginBottom": "9px"},
    )


# Function for creating the live auto-playing Plotly Dash World Map Video Dashboard
# Input: map_data (dict) from build_world_map_data()
# Output: configured Dash app instance (auto-plays Seasonal Video Jan-Dec on open)
def create_world_map_dash_app(map_data):
    years = map_data["years"]
    corrs = map_data["correlations"]

    app = dash.Dash(__name__, title="Global Shark Observatory - Seasonal Video Dashboard")

    month_marks = {i + 1: {"label": MONTH_SHORT[i], "style": {"color": "#334155", "fontSize": "11px"}} for i in range(12)}
    year_marks = {y: {"label": str(y), "style": {"color": "#334155", "fontSize": "11px"}} for y in years if y % 10 == 0 or y == years[-1]}

    app.layout = html.Div(
        [
            # Auto-playing video timer (enabled by default so it plays like a video immediately!)
            dcc.Interval(id="video-interval", interval=900, n_intervals=0, disabled=False),
            dcc.Graph(
                id="world-map-graph",
                figure=build_world_map_figure(map_data, mode="seasonal", step_val=1, coast_layer="tourism"),
                config={"displayModeBar": False, "scrollZoom": True, "responsive": True},
                style={"width": "100vw", "height": "100vh"},
            ),
            # Top-Left Compact Header
            html.Div(
                [
                    html.Div(PROJECT_TITLE, style={"fontSize": "13.5px", "fontWeight": "700", "color": "#0F172A", "lineHeight": "1.25"}),
                    html.Div(DATASET_SUBTITLE, style={"fontSize": "10px", "color": "#475569", "marginTop": "2px"}),
                    html.Div(TEAM_MEMBERS, style={"fontSize": "10px", "fontWeight": "600", "color": "#64748B", "marginTop": "4px"}),
                ],
                style={
                    "position": "fixed", "top": "12px", "left": "12px", "zIndex": "1000",
                    "backgroundColor": "rgba(255, 255, 255, 0.92)", "backdropFilter": "blur(8px)",
                    "border": "1px solid rgba(148, 163, 184, 0.45)", "borderRadius": "10px",
                    "padding": "9px 12px", "maxWidth": "min(380px, calc(100vw - 320px))",
                    "boxShadow": "0 8px 24px rgba(15, 23, 42, 0.12)",
                    "fontFamily": "Inter, Segoe UI, Arial, sans-serif",
                },
            ),
            # Top-Right Live Correlation HUD
            html.Div(
                id="top-right-hud",
                style={
                    "position": "fixed", "top": "12px", "right": "12px", "zIndex": "1000",
                    "width": "286px", "backgroundColor": "rgba(255, 255, 255, 0.94)",
                    "backdropFilter": "blur(10px)", "border": "1px solid rgba(148, 163, 184, 0.5)",
                    "borderRadius": "12px", "padding": "12px 14px",
                    "boxShadow": "0 10px 28px rgba(15, 23, 42, 0.16)",
                    "fontFamily": "Inter, Segoe UI, Arial, sans-serif",
                },
            ),
            # Bottom Video Player Controls
            html.Div(
                [
                    html.Div(
                        [
                            html.Button(
                                "Pause",
                                id="play-btn",
                                n_clicks=0,
                                style={
                                    "backgroundColor": "#DC2626", "color": "#FFFFFF", "border": "none",
                                    "borderRadius": "7px", "padding": "6px 14px", "fontWeight": "700",
                                    "fontSize": "12px", "cursor": "pointer", "marginRight": "8px",
                                },
                            ),
                            dcc.RadioItems(
                                id="mode-toggle",
                                options=[
                                    {"label": " Seasonal Video (Jan-Dec)", "value": "seasonal"},
                                    {"label": " Annual (1960-2017)", "value": "annual"},
                                ],
                                value="seasonal",
                                inline=True,
                                style={"fontSize": "11.5px", "color": "#0F172A", "fontWeight": "700"},
                                inputStyle={"marginRight": "4px", "marginLeft": "8px"},
                            ),
                            dcc.RadioItems(
                                id="coast-layer-toggle",
                                options=[
                                    {"label": " Tourism", "value": "tourism"},
                                    {"label": " Fisheries", "value": "fisheries"},
                                ],
                                value="tourism",
                                inline=True,
                                style={"fontSize": "11.5px", "color": "#334155", "fontWeight": "600", "marginLeft": "10px"},
                                inputStyle={"marginRight": "4px", "marginLeft": "6px"},
                            ),
                            html.Div(
                                [
                                    html.Span("Cool", style={"fontSize": "10px", "color": "#334155"}),
                                    html.Div(
                                        style={
                                            "width": "68px", "height": "8px", "borderRadius": "999px", "margin": "0 5px",
                                            "background": "linear-gradient(90deg, #60A5EB 0%, #93CEE8 35%, #F5C28C 68%, #EF7656 100%)",
                                        }
                                    ),
                                    html.Span("Warm", style={"fontSize": "10px", "color": "#334155"}),
                                ],
                                style={"display": "flex", "alignItems": "center", "marginLeft": "auto"},
                            ),
                        ],
                        style={"display": "flex", "flexWrap": "wrap", "alignItems": "center", "gap": "4px", "marginBottom": "6px"},
                    ),
                    dcc.Slider(
                        id="time-slider",
                        min=1,
                        max=12,
                        step=1,
                        value=1,
                        marks=month_marks,
                        tooltip={"placement": "bottom", "always_visible": False},
                    ),
                ],
                style={
                    "position": "fixed", "bottom": "12px", "left": "50%", "transform": "translateX(-50%)",
                    "zIndex": "1000", "width": "min(880px, 94vw)",
                    "backgroundColor": "rgba(255, 255, 255, 0.94)", "backdropFilter": "blur(10px)",
                    "border": "1px solid rgba(148, 163, 184, 0.5)", "borderRadius": "12px",
                    "padding": "10px 16px 6px 16px", "boxShadow": "0 10px 28px rgba(15, 23, 42, 0.16)",
                    "fontFamily": "Inter, Segoe UI, Arial, sans-serif",
                },
            ),
        ],
        style={"margin": "0", "padding": "0", "overflow": "hidden", "position": "relative"},
    )

    @app.callback(
        Output("video-interval", "disabled"),
        Output("play-btn", "children"),
        Input("play-btn", "n_clicks"),
        State("video-interval", "disabled"),
        prevent_initial_call=True,
    )
    def _toggle_play(n_clicks, is_disabled):
        if is_disabled:
            return False, "Pause"
        return True, "Play"

    @app.callback(
        Output("time-slider", "min"),
        Output("time-slider", "max"),
        Output("time-slider", "marks"),
        Output("time-slider", "value"),
        Input("mode-toggle", "value"),
        Input("video-interval", "n_intervals"),
        State("time-slider", "value"),
    )
    def _sync_slider(mode, n_intervals, current_val):
        ctx = dash.callback_context
        trigger = ctx.triggered[0]["prop_id"].split(".")[0] if ctx.triggered else ""
        if mode == "seasonal":
            if trigger == "mode-toggle" or current_val is None or current_val < 1 or current_val > 12:
                return 1, 12, month_marks, 1
            if trigger == "video-interval":
                nxt = 1 if current_val >= 12 else current_val + 1
                return 1, 12, month_marks, nxt
            return 1, 12, month_marks, current_val
        else:
            if trigger == "mode-toggle" or current_val is None or current_val < years[0]:
                return years[0], years[-1], year_marks, 1995
            if trigger == "video-interval":
                nxt = years[0] if current_val >= years[-1] else current_val + 1
                return years[0], years[-1], year_marks, nxt
            return years[0], years[-1], year_marks, current_val

    @app.callback(
        Output("world-map-graph", "figure"),
        Output("top-right-hud", "children"),
        Input("mode-toggle", "value"),
        Input("time-slider", "value"),
        Input("coast-layer-toggle", "value"),
    )
    def _update_view(mode, step_val, coast_layer):
        if mode == "seasonal":
            m_val = int(step_val) if (step_val and 1 <= int(step_val) <= 12) else 1
            fig = build_world_map_figure(map_data, mode="seasonal", step_val=m_val, coast_layer=coast_layer)
            sd = map_data["seasonal"][str(m_val)]
            k = sd["kpis"]
            b = k["bars"]
            hud_children = [
                html.Div(
                    [
                        html.Div(sd["month_name"].upper(), style={"fontSize": "18px", "fontWeight": "800", "color": "#0F172A"}),
                        html.Div(sd["season_label"], style={"fontSize": "10.5px", "fontWeight": "600", "color": "#0284C7"}),
                    ],
                    style={"marginBottom": "10px", "paddingBottom": "7px", "borderBottom": "1px solid #E2E8F0"},
                ),
                _dash_hud_bar_row(
                    "North Hemisphere Attacks",
                    f"{k['north_attacks']}",
                    f"Follows North SST (r = +{corrs['north_seasonal_r']:.2f})",
                    b["north_attacks"],
                    "#DC2626",
                ),
                _dash_hud_bar_row(
                    "North Coastal Sea Temp",
                    f"{k['north_sst_c']:.1f} C",
                    "Peak Jul-Aug: Florida, California, Bahamas",
                    b["north_sst"],
                    "#EA580C",
                ),
                _dash_hud_bar_row(
                    "South Hemisphere Attacks",
                    f"{k['south_attacks']}",
                    f"Follows South SST (r = +{corrs['south_seasonal_r']:.2f})",
                    b["south_attacks"],
                    "#BE123C",
                ),
                _dash_hud_bar_row(
                    "South Coastal Sea Temp",
                    f"{k['south_sst_c']:.1f} C",
                    "Peak Dec-Feb: Australia, South Africa, Brazil",
                    b["south_sst"],
                    "#D97706",
                ),
                _dash_hud_bar_row(
                    "Global Monthly Total",
                    f"{k['total_attacks']} attacks",
                    f"Annual drivers: Tourism r=+{corrs['tourism_nf_r']:.2f} | Overfishing r=+{corrs['overfished_unp_r']:.2f}",
                    b["total_attacks"],
                    "#2563EB",
                ),
            ]
            return fig, hud_children

        y_val = int(step_val) if (step_val and years[0] <= int(step_val) <= years[-1]) else map_data["default_year"]
        fig = build_world_map_figure(map_data, mode="annual", step_val=y_val, coast_layer=coast_layer)
        k = map_data["yearly"][str(y_val)]["kpis"]
        b = k["bars"]
        hud_children = [
            html.Div(
                [
                    html.Span(f"YEAR {y_val}", style={"fontSize": "18px", "fontWeight": "800", "color": "#0F172A"}),
                    html.Span("Annual Drivers", style={"fontSize": "10px", "fontWeight": "700", "color": "#0284C7", "backgroundColor": "#E0F2FE", "padding": "2px 8px", "borderRadius": "999px"}),
                ],
                style={"display": "flex", "justifyContent": "space-between", "alignItems": "center", "marginBottom": "10px", "paddingBottom": "7px", "borderBottom": "1px solid #E2E8F0"},
            ),
            _dash_hud_bar_row("Shark Attacks (Red Dots)", f"{k['attacks']}", f"{k['non_fatal']} non-fatal | {k['fatal']} fatal", b["attacks"], "#DC2626"),
            _dash_hud_bar_row("Ocean Temp Anomaly", f"{k['temp_c']:+.2f} C" if k["temp_c"] is not None else "N/A", f"Non-fatal r = +{corrs['ocean_nf_r']:.2f}", b["temp"], "#EA580C"),
            _dash_hud_bar_row("Coastal Tourism (WLD)", f"{k['tourism_b']:.2f} B" if k["tourism_b"] is not None else "N/A (<1995)", f"Non-fatal r = +{corrs['tourism_nf_r']:.2f}", b["tourism"], "#2563EB"),
            _dash_hud_bar_row("Overfished Stocks (FAO)", f"{k['overfished_pct']:.1f} %" if k["overfished_pct"] is not None else "N/A (<1974)", f"Unprovoked r = +{corrs['overfished_unp_r']:.2f}", b["overfished"], "#9333EA"),
            _dash_hud_bar_row("Capture Fisheries (FAO)", f"{k['fisheries_m_mt']:.1f} M MT" if k["fisheries_m_mt"] is not None else "N/A", f"Australia r = {corrs['australia_fish_r']:.2f}", b["fisheries"], "#0D9488"),
        ]
        return fig, hud_children

    return app


# Function for exporting a 100% standalone, auto-playing interactive World Map Video HTML dashboard
# Input: map_data (dict) from build_world_map_data(), output_path (str)
# Output: output_path (str) of the written interactive HTML file
def export_world_map_dashboard_html(map_data, output_path):
    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    payload_json = json.dumps(map_data, separators=(",", ":"))

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{PROJECT_TITLE}</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ width: 100%; height: 100%; overflow: hidden; font-family: Inter, "Segoe UI", Arial, sans-serif; background: #D6E6F2; }}
    #world-map {{ width: 100vw; height: 100vh; }}
    .glass-card {{
      position: fixed; z-index: 1000; background: rgba(255, 255, 255, 0.93);
      backdrop-filter: blur(10px); border: 1px solid rgba(148, 163, 184, 0.5);
      border-radius: 12px; box-shadow: 0 10px 28px rgba(15, 23, 42, 0.16);
    }}
    #header-card {{ top: 12px; left: 12px; padding: 10px 13px; max-width: min(390px, calc(100vw - 325px)); }}
    #header-card h1 {{ font-size: 14px; font-weight: 800; color: #0F172A; line-height: 1.25; }}
    #header-card .sub {{ font-size: 10.5px; color: #475569; margin-top: 3px; }}
    #header-card .team {{ font-size: 10px; font-weight: 600; color: #64748B; margin-top: 4px; }}
    #hud-card {{ top: 12px; right: 12px; width: 288px; padding: 12px 14px; }}
    .hud-header {{ border-bottom: 1px solid #E2E8F0; padding-bottom: 7px; margin-bottom: 10px; }}
    .hud-title {{ font-size: 18px; font-weight: 800; color: #0F172A; }}
    .hud-sub {{ font-size: 10.5px; font-weight: 700; color: #0284C7; margin-top: 2px; }}
    .metric-row {{ margin-bottom: 9px; }}
    .metric-row:last-child {{ margin-bottom: 0; }}
    .metric-top {{ display: flex; justify-content: space-between; align-items: baseline; gap: 6px; }}
    .metric-label {{ font-size: 11.5px; font-weight: 600; color: #1E293B; }}
    .metric-val {{ font-size: 12.5px; font-weight: 800; white-space: nowrap; }}
    .bar-track {{ width: 100%; height: 8px; background: #E2E8F0; border-radius: 999px; overflow: hidden; margin: 4px 0 2px 0; }}
    .bar-fill {{ height: 100%; border-radius: 999px; transition: width 0.3s ease; }}
    .metric-sub {{ font-size: 10px; color: #64748B; }}
    #controls-card {{ bottom: 12px; left: 50%; transform: translateX(-50%); width: min(880px, 94vw); padding: 10px 16px 11px 16px; }}
    .controls-top {{ display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 8px; }}
    .btn {{ background: #DC2626; color: #FFF; border: none; border-radius: 7px; padding: 6px 13px; font-size: 11.5px; font-weight: 700; cursor: pointer; }}
    .btn-sec {{ background: #E2E8F0; color: #0F172A; }}
    .btn-act {{ background: #0F172A; color: #FFF; }}
    .legend-ocean {{ display: flex; align-items: center; gap: 5px; margin-left: auto; font-size: 10px; color: #334155; font-weight: 600; }}
    .legend-bar {{ width: 76px; height: 8px; border-radius: 999px; background: linear-gradient(90deg, #60A5EB 0%, #93CEE8 35%, #F5C28C 68%, #EF7656 100%); }}
    .slider-wrap {{ display: flex; align-items: center; gap: 10px; }}
    #time-slider {{ flex: 1; accent-color: #DC2626; cursor: pointer; }}
    .slider-bound {{ font-size: 11px; font-weight: 700; color: #334155; }}
  </style>
</head>
<body>
  <div id="world-map"></div>
  <div id="header-card" class="glass-card">
    <h1>{PROJECT_TITLE}</h1>
    <div class="sub">{DATASET_SUBTITLE}</div>
    <div class="team">{TEAM_MEMBERS}</div>
  </div>
  <div id="hud-card" class="glass-card">
    <div class="hud-header">
      <div id="hud-title" class="hud-title">JANUARY</div>
      <div id="hud-sub" class="hud-sub">Southern Summer / Northern Winter</div>
    </div>
    <div id="hud-bars"></div>
  </div>
  <div id="controls-card" class="glass-card">
    <div class="controls-top">
      <button id="play-btn" class="btn">Pause</button>
      <button id="mode-seasonal" class="btn btn-act">Seasonal Video (Jan-Dec)</button>
      <button id="mode-annual" class="btn btn-sec">Annual (1960-2017)</button>
      <button id="layer-tourism" class="btn btn-act">Tourism</button>
      <button id="layer-fisheries" class="btn btn-sec">Fisheries</button>
      <div class="legend-ocean"><span>Cool</span><div class="legend-bar"></div><span>Warm</span></div>
    </div>
    <div class="slider-wrap">
      <span id="min-lbl" class="slider-bound">Jan</span>
      <input id="time-slider" type="range" min="1" max="12" step="1" value="1" />
      <span id="max-lbl" class="slider-bound">Dec</span>
    </div>
  </div>
  <script>
    const MAP_DATA = {payload_json};
    let mode = "seasonal";
    let stepVal = 1;
    let coastLayer = "tourism";
    let playing = true;
    let timerId = null;

    const slider = document.getElementById("time-slider");

    function rowHtml(label, val, sub, pct, color) {{
      return `<div class="metric-row">
        <div class="metric-top"><span class="metric-label">${{label}}</span><span class="metric-val" style="color:${{color}};">${{val}}</span></div>
        <div class="bar-track"><div class="bar-fill" style="background:${{color}};width:${{pct}}%;"></div></div>
        <div class="metric-sub">${{sub}}</div>
      </div>`;
    }}

    function renderFrame() {{
      const isFish = coastLayer === "fisheries";
      const colorscale = isFish
        ? [[0.0, "#F1F5F9"], [0.35, "#CCFBF1"], [0.7, "#2DD4BF"], [1.0, "#0F766E"]]
        : [[0.0, "#F1F5F9"], [0.35, "#DBEAFE"], [0.7, "#60A5FA"], [1.0, "#1D4ED8"]];
      const zmax = isFish ? 4.2 : 2.4;
      const r = MAP_DATA.correlations;

      let traces = [], oceanBg = "#D8E9F8", nf, fat, currents = [];

      if (mode === "seasonal") {{
        const sd = MAP_DATA.seasonal[String(stepVal)];
        const c = MAP_DATA.seasonal_countries;
        nf = sd.non_fatal_dots; fat = sd.fatal_dots; currents = sd.currents;
        traces.push({{ type: "choropleth", locations: c.iso3, z: isFish ? c.fisheries_log : c.tourism_log, text: c.text, hoverinfo: "text", locationmode: "ISO-3", colorscale, zmin: 0, zmax, showscale: false, marker: {{ line: {{ color: "#475569", width: 0.5 }} }} }});
        const k = sd.kpis, b = k.bars;
        document.getElementById("hud-title").textContent = sd.month_name.toUpperCase();
        document.getElementById("hud-sub").textContent = sd.season_label;
        document.getElementById("hud-bars").innerHTML =
          rowHtml("North Hemisphere Attacks", k.north_attacks, "Follows North SST (r = +" + r.north_seasonal_r.toFixed(2) + ")", b.north_attacks, "#DC2626") +
          rowHtml("North Coastal Sea Temp", k.north_sst_c.toFixed(1) + " C", "Peak Jul-Aug: Gulf Stream, Kuroshio", b.north_sst, "#EA580C") +
          rowHtml("South Hemisphere Attacks", k.south_attacks, "Follows South SST (r = +" + r.south_seasonal_r.toFixed(2) + ")", b.south_attacks, "#BE123C") +
          rowHtml("South Coastal Sea Temp", k.south_sst_c.toFixed(1) + " C", "Peak Dec-Feb: East Australian, Agulhas", b.south_sst, "#D97706") +
          rowHtml("Global Monthly Total", k.total_attacks + " attacks", "Annual: Tourism r=+" + r.tourism_nf_r.toFixed(2) + " | Overfishing r=+" + r.overfished_unp_r.toFixed(2), b.total_attacks, "#2563EB");
      }} else {{
        const yd = MAP_DATA.yearly[String(stepVal)];
        const c = yd.countries;
        nf = yd.non_fatal_dots; fat = yd.fatal_dots; currents = yd.currents;
        traces.push({{ type: "choropleth", locations: c.iso3, z: isFish ? c.fisheries_log : c.tourism_log, text: c.text, hoverinfo: "text", locationmode: "ISO-3", colorscale, zmin: 0, zmax, showscale: false, marker: {{ line: {{ color: "#475569", width: 0.5 }} }} }});
        const k = yd.kpis, b = k.bars;
        document.getElementById("hud-title").textContent = "YEAR " + yd.year;
        document.getElementById("hud-sub").textContent = "Annual Multi-Driver Correlations";
        document.getElementById("hud-bars").innerHTML =
          rowHtml("Shark Attacks (Red Dots)", k.attacks, k.non_fatal + " non-fatal | " + k.fatal + " fatal", b.attacks, "#DC2626") +
          rowHtml("Ocean Temp Anomaly", k.temp_c !== null ? (k.temp_c >= 0 ? "+" : "") + k.temp_c.toFixed(2) + " C" : "N/A", "Non-fatal r = +" + r.ocean_nf_r.toFixed(2), b.temp, "#EA580C") +
          rowHtml("Coastal Tourism (WLD)", k.tourism_b !== null ? k.tourism_b.toFixed(2) + " B" : "N/A (<1995)", "Non-fatal r = +" + r.tourism_nf_r.toFixed(2), b.tourism, "#2563EB") +
          rowHtml("Overfished Stocks (FAO)", k.overfished_pct !== null ? k.overfished_pct.toFixed(1) + " %" : "N/A (<1974)", "Unprovoked r = +" + r.overfished_unp_r.toFixed(2), b.overfished, "#9333EA") +
          rowHtml("Capture Fisheries (FAO)", k.fisheries_m_mt !== null ? k.fisheries_m_mt.toFixed(1) + " M MT" : "N/A", "Australia r = " + r.australia_fish_r.toFixed(2), b.fisheries, "#0D9488");
      }}

      currents.forEach((cur) => {{
        traces.push({{ type: "scattergeo", lat: cur.lat, lon: cur.lon, mode: "lines", line: {{ color: cur.glow_color, width: 15 }}, hoverinfo: "skip" }});
        traces.push({{ type: "scattergeo", lat: cur.lat, lon: cur.lon, mode: "lines", line: {{ color: cur.core_color, width: cur.core_width }}, text: cur.lat.map(() => cur.text), hoverinfo: "text" }});
      }});
      traces.push({{ type: "scattergeo", lat: [0, 0], lon: [-180, 180], mode: "lines", line: {{ color: "rgba(15,23,42,0.25)", width: 1.0, dash: "dot" }}, hoverinfo: "skip" }});

      traces.push(
        {{ type: "scattergeo", lat: nf.lat, lon: nf.lon, text: nf.text, hoverinfo: "text", mode: "markers", marker: {{ size: 9, color: "#EF4444", opacity: 0.92, line: {{ color: "#FFFFFF", width: 0.9 }} }} }},
        {{ type: "scattergeo", lat: fat.lat, lon: fat.lon, text: fat.text, hoverinfo: "text", mode: "markers", marker: {{ size: 12, color: "#991B1B", opacity: 0.96, line: {{ color: "#FEF2F2", width: 1.4 }} }} }}
      );

      document.body.style.backgroundColor = oceanBg;
      Plotly.react("world-map", traces, {{
        margin: {{ l: 0, r: 0, t: 0, b: 0 }}, paper_bgcolor: oceanBg, plot_bgcolor: oceanBg,
        showlegend: false, uirevision: "keep",
        geo: {{ projection: {{ type: "natural earth" }}, bgcolor: oceanBg, showocean: true, oceancolor: oceanBg, showland: true, landcolor: "#E2E8F0", showcoastlines: true, coastlinecolor: "#475569", coastlinewidth: 0.7, showcountries: true, countrycolor: "#94A3B8", countrywidth: 0.4, showframe: false, lataxis: {{ range: [-58, 78] }} }}
      }}, {{ displayModeBar: false, responsive: true, scrollZoom: true }});
      slider.value = stepVal;
    }}

    function startVideo() {{
      if (timerId) clearInterval(timerId);
      playing = true;
      document.getElementById("play-btn").textContent = "Pause";
      timerId = setInterval(() => {{
        if (mode === "seasonal") {{ stepVal = stepVal >= 12 ? 1 : stepVal + 1; }}
        else {{ stepVal = stepVal >= MAP_DATA.years[MAP_DATA.years.length - 1] ? MAP_DATA.years[0] : stepVal + 1; }}
        renderFrame();
      }}, 850);
    }}
    function stopVideo() {{
      if (timerId) clearInterval(timerId);
      timerId = null; playing = false;
      document.getElementById("play-btn").textContent = "Play";
    }}

    document.getElementById("play-btn").onclick = () => playing ? stopVideo() : startVideo();
    document.getElementById("mode-seasonal").onclick = () => {{
      mode = "seasonal"; stepVal = 1; slider.min = 1; slider.max = 12;
      document.getElementById("min-lbl").textContent = "Jan"; document.getElementById("max-lbl").textContent = "Dec";
      document.getElementById("mode-seasonal").className = "btn btn-act"; document.getElementById("mode-annual").className = "btn btn-sec";
      renderFrame();
    }};
    document.getElementById("mode-annual").onclick = () => {{
      mode = "annual"; stepVal = 1995; slider.min = MAP_DATA.years[0]; slider.max = MAP_DATA.years[MAP_DATA.years.length - 1];
      document.getElementById("min-lbl").textContent = slider.min; document.getElementById("max-lbl").textContent = slider.max;
      document.getElementById("mode-annual").className = "btn btn-act"; document.getElementById("mode-seasonal").className = "btn btn-sec";
      renderFrame();
    }};
    document.getElementById("layer-tourism").onclick = () => {{
      coastLayer = "tourism";
      document.getElementById("layer-tourism").className = "btn btn-act"; document.getElementById("layer-fisheries").className = "btn btn-sec";
      renderFrame();
    }};
    document.getElementById("layer-fisheries").onclick = () => {{
      coastLayer = "fisheries";
      document.getElementById("layer-fisheries").className = "btn btn-act"; document.getElementById("layer-tourism").className = "btn btn-sec";
      renderFrame();
    }};
    slider.oninput = (e) => {{ stopVideo(); stepVal = Number(e.target.value); renderFrame(); }};

    renderFrame();
    startVideo();
  </script>
</body>
</html>
"""
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_doc)
    return output_path


# Function for rendering a 12-month animated HD GIF of ocean currents, shark attacks, and live correlation bars
# Input: map_data (dict), shp_path (str) - path to Natural Earth shapefile, output_path (str), frame_ms (int)
# Output: output_path (str) of the written looping animated GIF
def export_seasonal_currents_gif(
    map_data,
    shp_path,
    output_path="rendu/Laurent_shark_currents.gif",
    frame_ms=850,
):
    import io
    import geopandas as gpd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import FancyBboxPatch, Rectangle
    from PIL import Image

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    # Custom smooth ocean thermal colormap (Icy Deep Blue -> Marine Blue -> Aqua -> Warm Gold -> Hot Coral-Red)
    ocean_cmap = LinearSegmentedColormap.from_list(
        "ocean_thermal_flow",
        [
            (0.00, "#1E3A8A"),  # 0 C  Polar deep blue
            (0.22, "#2563EB"),  # 7 C  Cold subpolar
            (0.42, "#38BDF8"),  # 13 C Cool temperate
            (0.58, "#5EEAD4"),  # 18 C Mild coastal
            (0.75, "#FBBF24"),  # 23 C Warm subtropical
            (0.90, "#F97316"),  # 27 C Hot summer current
            (1.00, "#DC2626"),  # 30 C Peak tropical / summer plume
        ],
    )

    # Load REAL official NOAA ERSSTv5 1991-2020 Monthly Gridded Ocean SST (2 deg x 2 deg)
    nc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/noaa_ersst_v5_ltm.nc")
    ersst = load_noaa_ersst_grid(nc_path)
    LON, LAT = np.meshgrid(ersst["lon"], ersst["lat"])
    real_sst_cube = ersst["sst"]

    # Load Natural Earth countries and join 2015 coastal tourism intensity for subtle land shading
    world = gpd.read_file(shp_path)
    iso_col = "ISO_A3" if "ISO_A3" in world.columns else ("ADM0_A3" if "ADM0_A3" in world.columns else world.columns[0])
    sc = map_data["seasonal_countries"]
    t_map = {iso: val for iso, val in zip(sc["iso3"], sc["tourism_log"]) if val is not None}
    world["tourism_log"] = world[iso_col].map(t_map)

    corrs = map_data["correlations"]
    frames = []

    for m in range(1, 13):
        sd = map_data["seasonal"][str(m)]
        k = sd["kpis"]
        b = k["bars"]

        fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
        fig.patch.set_facecolor("#1E3A8A")
        ax.set_facecolor("#1E3A8A")
        ax.set_xlim(-180, 180)
        ax.set_ylim(-58, 78)
        ax.set_axis_off()
        plt.subplots_adjust(left=0, right=1, top=1, bottom=0)

        # 1. Plot REAL NOAA ERSSTv5 observed monthly ocean temperature grid (contourf)
        sst_field = real_sst_cube[m - 1]
        levels = np.linspace(-1.0, 31.0, 36)
        ax.contourf(LON, LAT, sst_field, levels=levels, cmap=ocean_cmap, extend="both", zorder=1)
        ax.contour(LON, LAT, sst_field, levels=[12, 18, 24, 28], colors="white", alpha=0.22, linewidths=0.7, zorder=2)

        # Subtle translucent white current flow streamlines over the thermal field
        for cur in sd["currents"]:
            lons = np.array(cur["lon"], dtype=float)
            lats = np.array(cur["lat"], dtype=float)
            ax.plot(lons, lats, color=(1, 1, 1, 0.34), linewidth=1.6, linestyle="-", solid_capstyle="round", zorder=3)
            if len(lons) >= 2:
                ax.annotate(
                    "",
                    xy=(lons[-1], lats[-1]),
                    xytext=(lons[-2], lats[-2]),
                    arrowprops=dict(arrowstyle="-|>", color=(1, 1, 1, 0.45), lw=1.4, mutation_scale=10),
                    zorder=3,
                )

        # 2. Plot continents cleanly ON TOP of the ocean thermal field (shaded by real World Bank Tourism)
        world.plot(ax=ax, color="#F1F5F9", edgecolor="#334155", linewidth=0.5, zorder=4)
        world_valid = world.dropna(subset=["tourism_log"])
        if not world_valid.empty:
            world_valid.plot(
                ax=ax,
                column="tourism_log",
                cmap="PuBu",
                vmin=-0.2,
                vmax=3.0,
                edgecolor="#334155",
                linewidth=0.5,
                zorder=5,
            )

        # Equator reference line
        ax.plot([-180, 180], [0, 0], linestyle=":", color="#FFFFFF", alpha=0.35, linewidth=1.0, zorder=6)

        # 3. Plot vivid red shark attack dots (Non-Fatal + Fatal) with crisp visibility over warm plumes
        nf = sd["non_fatal_dots"]
        fat = sd["fatal_dots"]
        if nf["lat"]:
            ax.scatter(nf["lon"], nf["lat"], s=74, c="#EF4444", edgecolors="#FFFFFF", linewidths=1.1, alpha=0.96, zorder=7)
        if fat["lat"]:
            ax.scatter(fat["lon"], fat["lat"], s=118, c="#7F1D1D", edgecolors="#FEF2F2", linewidths=1.5, alpha=0.98, zorder=8)

        # 4. Top-Left Title & Credits Overlay (Tourism + Ocean Temperature, 1995-2017 aligned)
        title_box = FancyBboxPatch(
            (0.015, 0.875), 0.56, 0.105,
            boxstyle="round,pad=0.008,rounding_size=0.014",
            transform=fig.transFigure, facecolor=(1, 1, 1, 0.93), edgecolor="#94A3B8", linewidth=0.9, zorder=20
        )
        fig.patches.append(title_box)
        fig.text(0.026, 0.948, "Global Shark Attacks: Seasonal Ocean Temp & Coastal Tourism (1995-2017)", fontsize=10.8, fontweight="bold", color="#0F172A", zorder=21)
        fig.text(0.026, 0.918, "GSAF Shark Attacks (1995-2017) | NOAA ERSSTv5 Ocean Temp | World Bank Coastal Tourism", fontsize=7.8, color="#475569", zorder=21)
        fig.text(0.026, 0.890, TEAM_MEMBERS, fontsize=7.8, fontweight="bold", color="#64748B", zorder=21)

        # 5. Top-Right Live Correlation HUD with 4 Purely Seasonal Bars (Exact 1995-2017 Attacks + NOAA SST)
        hud_x, hud_y, hud_w, hud_h = 0.715, 0.565, 0.270, 0.415
        hud_box = FancyBboxPatch(
            (hud_x, hud_y), hud_w, hud_h,
            boxstyle="round,pad=0.008,rounding_size=0.014",
            transform=fig.transFigure, facecolor=(1, 1, 1, 0.94), edgecolor="#94A3B8", linewidth=1.0, zorder=20
        )
        fig.patches.append(hud_box)
        fig.text(hud_x + 0.012, hud_y + hud_h - 0.036, sd["month_name"].upper(), fontsize=15, fontweight="bold", color="#0F172A", zorder=21)
        fig.text(hud_x + 0.012, hud_y + hud_h - 0.060, f"{sd['season_label']} (1995-2017)", fontsize=7.8, fontweight="bold", color="#0284C7", zorder=21)

        hud_rows = [
            ("North Hemisphere Attacks", f"{k['north_attacks']}", f"NOAA North SST corr r = +{corrs['north_seasonal_r']:.2f}", b["north_attacks"], "#DC2626"),
            ("North Ocean Temp (NOAA)", f"{k['north_sst_c']:.1f} C", "Real ERSSTv5 (15-45 N, peak Aug)", b["north_sst"], "#EA580C"),
            ("South Hemisphere Attacks", f"{k['south_attacks']}", f"NOAA South SST corr r = +{corrs['south_seasonal_r']:.2f}", b["south_attacks"], "#BE123C"),
            ("South Ocean Temp (NOAA)", f"{k['south_sst_c']:.1f} C", "Real ERSSTv5 (45-15 S, peak Feb)", b["south_sst"], "#D97706"),
        ]
        row_y = hud_y + hud_h - 0.108
        bar_w_full = hud_w - 0.024
        for lbl, val, sub, pct, col in hud_rows:
            fig.text(hud_x + 0.012, row_y, lbl, fontsize=8.3, fontweight="bold", color="#1E293B", zorder=21)
            fig.text(hud_x + hud_w - 0.012, row_y, val, fontsize=8.6, fontweight="bold", color=col, ha="right", zorder=21)
            track = Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full, 0.010, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21)
            fill = Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full * max(0.0, min(1.0, pct / 100.0)), 0.010, transform=fig.transFigure, facecolor=col, edgecolor="none", zorder=22)
            fig.patches.extend([track, fill])
            fig.text(hud_x + 0.012, row_y - 0.034, sub, fontsize=7.1, color="#64748B", zorder=21)
            row_y -= 0.074

        # 6. Bottom Video Timeline Progress Bar (Jan -> Dec)
        bot_box = FancyBboxPatch(
            (0.18, 0.025), 0.64, 0.068,
            boxstyle="round,pad=0.006,rounding_size=0.012",
            transform=fig.transFigure, facecolor=(1, 1, 1, 0.92), edgecolor="#94A3B8", linewidth=0.9, zorder=20
        )
        fig.patches.append(bot_box)
        prog_x, prog_w = 0.21, 0.58
        fig.patches.append(Rectangle((prog_x, 0.064), prog_w, 0.008, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21))
        fig.patches.append(Rectangle((prog_x, 0.064), prog_w * ((m - 1) / 11.0), 0.008, transform=fig.transFigure, facecolor="#DC2626", edgecolor="none", zorder=22))
        for idx_m, m_lbl in enumerate(MONTH_SHORT):
            mx = prog_x + prog_w * (idx_m / 11.0)
            is_cur = (idx_m + 1) == m
            fig.text(
                mx, 0.038, m_lbl,
                fontsize=9.0 if is_cur else 7.8,
                fontweight="bold" if is_cur else "normal",
                color="#DC2626" if is_cur else "#475569",
                ha="center", zorder=22
            )

        # Render frame to Pillow Image
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=100)
        plt.close(fig)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE, colors=256))

    frames[0].save(
        output_path,
        save_all=True,
        append_images=frames[1:],
        duration=frame_ms,
        loop=0,
        optimize=True,
    )
    return output_path


# Function for exporting 4 thematic HD animated GIFs (Temperature, Tourism, Fisheries, Global Synthesis)
# Input: map_data (dict), shp_path (str), output_dir (str)
# Output: dictionary mapping theme name to generated GIF file path
def export_all_story_gifs(map_data, shp_path, output_dir="rendu"):
    import io
    import geopandas as gpd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import FancyBboxPatch, Rectangle
    from PIL import Image

    os.makedirs(output_dir, exist_ok=True)
    paths = {}

    # 1. GIF 1 — Seasonal Ocean Temperature (Real NOAA ERSSTv5 Jan -> Dec)
    p_temp = os.path.join(output_dir, "Laurent_gif_1_temperature.gif")
    export_seasonal_currents_gif(map_data, shp_path=shp_path, output_path=p_temp, frame_ms=850)
    paths["temperature"] = p_temp

    # Shared assets for Annual GIFs (2: Tourism, 3: Fisheries, 4: Global All)
    world_base = gpd.read_file(shp_path)
    iso_col = "ISO_A3" if "ISO_A3" in world_base.columns else ("ADM0_A3" if "ADM0_A3" in world_base.columns else world_base.columns[0])
    nc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/noaa_ersst_v5_ltm.nc")
    ersst = load_noaa_ersst_grid(nc_path)
    LON, LAT = np.meshgrid(ersst["lon"], ersst["lat"])
    annual_base_sst = np.nanmean(ersst["sst"], axis=0)
    corrs = map_data["correlations"]

    ocean_cmap = LinearSegmentedColormap.from_list(
        "ocean_thermal_flow",
        [
            (0.00, "#1E3A8A"), (0.22, "#2563EB"), (0.42, "#38BDF8"),
            (0.58, "#5EEAD4"), (0.75, "#FBBF24"), (0.90, "#F97316"), (1.00, "#DC2626"),
        ],
    )

    def _render_annual_gif(theme, years_list, out_file, frame_ms=420):
        frames = []
        y_min, y_max = years_list[0], years_list[-1]
        for y in years_list:
            yd = map_data["yearly"][str(y)]
            k = yd["kpis"]
            b = k["bars"]
            c = yd["countries"]

            fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
            ax.set_xlim(-180, 180)
            ax.set_ylim(-58, 78)
            ax.set_axis_off()
            plt.subplots_adjust(left=0, right=1, top=1, bottom=0)

            # Ocean background per theme
            if theme == "global":
                fig.patch.set_facecolor("#1E3A8A")
                ax.set_facecolor("#1E3A8A")
                # Real NOAA ERSSTv5 annual baseline shifted by real NOAA NCEI annual anomaly
                sst_yr = annual_base_sst + float(k["temp_c"] or 0.0) * 2.5
                ax.contourf(LON, LAT, sst_yr, levels=np.linspace(-1.0, 31.0, 36), cmap=ocean_cmap, extend="both", zorder=1)
                ax.contour(LON, LAT, sst_yr, levels=[12, 18, 24, 28], colors="white", alpha=0.20, linewidths=0.7, zorder=2)
            elif theme == "tourism":
                fig.patch.set_facecolor("#DBEAFE")
                ax.set_facecolor("#DBEAFE")
            else:
                # Fisheries / Overfishing theme: calm marine slate-teal ocean
                fig.patch.set_facecolor("#CCFBF1")
                ax.set_facecolor("#CCFBF1")

            # Country choropleth per theme
            world = world_base.copy()
            if theme in ("tourism", "global"):
                val_map = {iso: val for iso, val in zip(c["iso3"], c["tourism_log"]) if val is not None}
                cmap_land, vmin_l, vmax_l = ("PuBu", -0.1, 2.5) if theme == "tourism" else ("PuBu", -0.2, 3.0)
            else:
                val_map = {iso: val for iso, val in zip(c["iso3"], c["fisheries_log"]) if val is not None}
                cmap_land, vmin_l, vmax_l = ("BuGn", 0.0, 4.2)

            world["metric_val"] = world[iso_col].map(val_map)
            world.plot(ax=ax, color="#F1F5F9", edgecolor="#475569", linewidth=0.5, zorder=3)
            w_val = world.dropna(subset=["metric_val"])
            if not w_val.empty:
                w_val.plot(ax=ax, column="metric_val", cmap=cmap_land, vmin=vmin_l, vmax=vmax_l, edgecolor="#334155", linewidth=0.5, zorder=4)

            # Vivid red shark attack dots
            nf = yd["non_fatal_dots"]
            fat = yd["fatal_dots"]
            if nf["lat"]:
                ax.scatter(nf["lon"], nf["lat"], s=74, c="#EF4444", edgecolors="#FFFFFF", linewidths=1.1, alpha=0.96, zorder=7)
            if fat["lat"]:
                ax.scatter(fat["lon"], fat["lat"], s=118, c="#7F1D1D", edgecolors="#FEF2F2", linewidths=1.5, alpha=0.98, zorder=8)

            # Theme-specific titles & HUD rows
            if theme == "tourism":
                t_head = "Global Shark Attacks vs. Coastal Tourism Arrivals (1995-2017)"
                t_sub = "Primary: GSAF Shark Attacks | External: World Bank International Tourism (ST.INT.ARVL)"
                hud_sub = "World Bank Tourism & Balanced Exposure"
                hud_rows = [
                    ("Shark Attacks (Red Dots)", f"{k['attacks']}", f"{k['non_fatal']} non-fatal | {k['fatal']} fatal", b["attacks"], "#DC2626"),
                    ("World Coastal Tourism (WLD)", f"{k['tourism_b']:.2f} B", f"Non-Fatal corr r = +{corrs['tourism_nf_r']:.2f} (R2=88%)", b["tourism"], "#2563EB"),
                    ("Non-Fatal Surge (1995-2017)", f"{k['non_fatal']} att.", "Tracks tourism (+6.1 att. / +100M)", round((k["non_fatal"] / 121.0) * 100.0, 1), "#0284C7"),
                    ("Fatal Attacks (Flat)", f"{k['fatal']} fatal", "Fatal vs Tourism r = -0.16 (NS)", round((k["fatal"] / 20.0) * 100.0, 1), "#64748B"),
                ]
            elif theme == "fisheries":
                t_head = "Global Shark Attacks vs. Coastal Fisheries & Overfishing (1974-2017)"
                t_sub = "Primary: GSAF | External: FAO/World Bank Capture Fisheries & FAO SOFIA Overfished Stocks"
                hud_sub = "FAO Overfishing & Coastal Catch Pressure"
                ov_str = f"{k['overfished_pct']:.1f} %" if k["overfished_pct"] is not None else "N/A"
                f_str = f"{k['fisheries_m_mt']:.1f} M MT" if k["fisheries_m_mt"] is not None else "N/A"
                hud_rows = [
                    ("Shark Attacks (Red Dots)", f"{k['attacks']}", f"{k['non_fatal']} non-fatal | {k['fatal']} fatal", b["attacks"], "#DC2626"),
                    ("Overfished Stocks (FAO)", ov_str, f"Unprovoked corr r = +{corrs['overfished_unp_r']:.2f} (1974-2017)", b["overfished"], "#7C3AED"),
                    ("Global Wild Catch (FAO)", f_str, "1990-2017 plateau (~92M MT ceiling)", b["fisheries"], "#0D9488"),
                    ("Australia Prey-Depletion", "r = -0.67", "Declining local catch vs surging attacks", 67.0, "#EA580C"),
                ]
            else:
                t_head = "Global Synthesis: Ocean Warming, Tourism & Overfishing (1995-2017)"
                t_sub = "GSAF Attacks | NOAA ERSSTv5 & NCEI Temp | World Bank Tourism | FAO Fisheries & Overfishing"
                hud_sub = "All 4 Real Datasets Synchronized"
                hud_rows = [
                    ("Shark Attacks (Red Dots)", f"{k['attacks']}", f"{k['non_fatal']} non-fatal | {k['fatal']} fatal", b["attacks"], "#DC2626"),
                    ("Ocean Temp Anomaly (NOAA)", f"{k['temp_c']:+.2f} C", f"Non-Fatal corr r = +{corrs['ocean_nf_r']:.2f}", b["temp"], "#EA580C"),
                    ("Coastal Tourism (WLD)", f"{k['tourism_b']:.2f} B", f"Non-Fatal corr r = +{corrs['tourism_nf_r']:.2f}", b["tourism"], "#2563EB"),
                    ("Overfished Stocks (FAO)", f"{k['overfished_pct']:.1f} %", f"Unprovoked corr r = +{corrs['overfished_unp_r']:.2f}", b["overfished"], "#7C3AED"),
                    ("Wild Capture Catch (FAO)", f"{k['fisheries_m_mt']:.1f} M MT", f"Australia catch vs attacks r = {corrs['australia_fish_r']:.2f}", b["fisheries"], "#0D9488"),
                ]

            # Top-Left Title Card
            fig.patches.append(FancyBboxPatch(
                (0.015, 0.875), 0.56, 0.105,
                boxstyle="round,pad=0.008,rounding_size=0.014",
                transform=fig.transFigure, facecolor=(1, 1, 1, 0.93), edgecolor="#94A3B8", linewidth=0.9, zorder=20
            ))
            fig.text(0.026, 0.948, t_head, fontsize=11.2, fontweight="bold", color="#0F172A", zorder=21)
            fig.text(0.026, 0.918, t_sub, fontsize=7.8, color="#475569", zorder=21)
            fig.text(0.026, 0.890, TEAM_MEMBERS, fontsize=7.8, fontweight="bold", color="#64748B", zorder=21)

            # Top-Right HUD Card
            n_rows = len(hud_rows)
            hud_h = 0.105 + n_rows * 0.074
            hud_y = 0.980 - hud_h
            hud_x, hud_w = 0.715, 0.270
            fig.patches.append(FancyBboxPatch(
                (hud_x, hud_y), hud_w, hud_h,
                boxstyle="round,pad=0.008,rounding_size=0.014",
                transform=fig.transFigure, facecolor=(1, 1, 1, 0.94), edgecolor="#94A3B8", linewidth=1.0, zorder=20
            ))
            fig.text(hud_x + 0.012, hud_y + hud_h - 0.036, f"YEAR {y}", fontsize=15, fontweight="bold", color="#0F172A", zorder=21)
            fig.text(hud_x + 0.012, hud_y + hud_h - 0.060, hud_sub, fontsize=8.2, fontweight="bold", color="#0284C7", zorder=21)

            row_y = hud_y + hud_h - 0.106
            bar_w_full = hud_w - 0.024
            for lbl, val, sub, pct, col in hud_rows:
                fig.text(hud_x + 0.012, row_y, lbl, fontsize=8.3, fontweight="bold", color="#1E293B", zorder=21)
                fig.text(hud_x + hud_w - 0.012, row_y, val, fontsize=8.5, fontweight="bold", color=col, ha="right", zorder=21)
                fig.patches.append(Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full, 0.010, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21))
                fig.patches.append(Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full * max(0.0, min(1.0, pct / 100.0)), 0.010, transform=fig.transFigure, facecolor=col, edgecolor="none", zorder=22))
                fig.text(hud_x + 0.012, row_y - 0.034, sub, fontsize=7.1, color="#64748B", zorder=21)
                row_y -= 0.072

            # Bottom Timeline Progress Bar
            fig.patches.append(FancyBboxPatch(
                (0.18, 0.025), 0.64, 0.068,
                boxstyle="round,pad=0.006,rounding_size=0.012",
                transform=fig.transFigure, facecolor=(1, 1, 1, 0.93), edgecolor="#94A3B8", linewidth=0.9, zorder=20
            ))
            prog_x, prog_w = 0.21, 0.58
            frac = (y - y_min) / max(1, (y_max - y_min))
            fig.patches.append(Rectangle((prog_x, 0.064), prog_w, 0.008, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21))
            fig.patches.append(Rectangle((prog_x, 0.064), prog_w * frac, 0.008, transform=fig.transFigure, facecolor="#DC2626", edgecolor="none", zorder=22))
            tick_years = sorted(set([y_min, y_max] + [yr for yr in years_list if yr % 5 == 0]))
            for ty in tick_years:
                tx = prog_x + prog_w * ((ty - y_min) / max(1, (y_max - y_min)))
                is_cur = (ty == y)
                fig.text(tx, 0.038, str(ty), fontsize=8.5 if is_cur else 7.6, fontweight="bold" if is_cur else "normal", color="#DC2626" if is_cur else "#475569", ha="center", zorder=22)

            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=100)
            plt.close(fig)
            buf.seek(0)
            frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE, colors=256))

        frames[0].save(out_file, save_all=True, append_images=frames[1:], duration=frame_ms, loop=0, optimize=True)
        return out_file

    # 2. GIF 2 — Coastal Tourism (1995-2017)
    p_tour = os.path.join(output_dir, "Laurent_gif_2_tourism.gif")
    _render_annual_gif("tourism", list(range(1995, 2018)), p_tour, frame_ms=420)
    paths["tourism"] = p_tour

    # 3. GIF 3 — Coastal Fisheries & Overfishing (1974-2017, every 2 years + 2017 for crisp pacing)
    fish_years = list(range(1974, 2018, 2)) + [2017]
    p_fish = os.path.join(output_dir, "Laurent_gif_3_fisheries.gif")
    _render_annual_gif("fisheries", fish_years, p_fish, frame_ms=420)
    paths["fisheries"] = p_fish

    # 4. GIF 4 — Global Multi-Driver Synthesis (1995-2017, ALL 4 real datasets together)
    p_glob = os.path.join(output_dir, "Laurent_gif_4_global_all.gif")
    _render_annual_gif("global", list(range(1995, 2018)), p_glob, frame_ms=480)
    paths["global_all"] = p_glob

    return paths


# Function for rendering a focused Tourism + Ocean Temperature GIF (annual tourism & warming + monthly shark attacks)
# Input: map_data (dict), shark_df (pd.DataFrame), geo_df (pd.DataFrame), shp_path (str), output_path (str), start_year (int), end_year (int), frame_ms (int)
# Output: output_path (str) of the written looping HD animated GIF (no fisheries data)
def export_tourism_ocean_monthly_gif(
    map_data,
    shark_df,
    geo_df,
    shp_path,
    output_path="rendu/Laurent_tourism_ocean_monthly.gif",
    start_year=2010,
    end_year=2017,
    frame_ms=260,
):
    import io
    import geopandas as gpd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import FancyBboxPatch, Rectangle
    from PIL import Image

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    # 1. Load real NOAA ERSSTv5 monthly ocean SST grid (12, 89, 180)
    nc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/noaa_ersst_v5_ltm.nc")
    ersst = load_noaa_ersst_grid(nc_path)
    LON, LAT = np.meshgrid(ersst["lon"], ersst["lat"])
    real_sst_cube = ersst["sst"]

    ocean_cmap = LinearSegmentedColormap.from_list(
        "ocean_thermal_flow",
        [
            (0.00, "#1E3A8A"), (0.22, "#2563EB"), (0.42, "#38BDF8"),
            (0.58, "#5EEAD4"), (0.75, "#FBBF24"), (0.90, "#F97316"), (1.00, "#DC2626"),
        ],
    )

    # 2. Geolocate shark attacks by exact (Year, Month)
    s_sub = shark_df[(shark_df["Year"] >= start_year) & (shark_df["Year"] <= end_year)].dropna(subset=["Month"]).copy()
    s_sub["Month"] = s_sub["Month"].astype(int)
    s_geo = pd.merge(s_sub, geo_df, on=["Country_clean", "Area_clean"], how="left")
    geo_centroids = geo_df.groupby("Country_clean")[["latitude", "longitude"]].mean().to_dict("index")
    lats, lons = [], []
    for _, r in s_geo.iterrows():
        la, lo = r["latitude"], r["longitude"]
        if pd.isna(la) or pd.isna(lo):
            c = r["Country_clean"]
            if c in geo_centroids:
                la, lo = geo_centroids[c]["latitude"], geo_centroids[c]["longitude"]
            elif c in COUNTRY_COAST_FALLBACK:
                la, lo = COUNTRY_COAST_FALLBACK[c]
        lats.append(la)
        lons.append(lo)
    s_geo["lat"] = lats
    s_geo["lon"] = lons
    s_geo = s_geo.dropna(subset=["lat", "lon"]).copy()

    # Deterministic slight jitter within each (Year, Month, lat, lon)
    dup_rank = s_geo.groupby(["Year", "Month", "lat", "lon"]).cumcount()
    ang = dup_rank * 2.39996
    rad = np.where(dup_rank > 0, 0.25 * np.sqrt(dup_rank), 0.0)
    s_geo["lat_p"] = s_geo["lat"] + rad * np.sin(ang)
    s_geo["lon_p"] = s_geo["lon"] + rad * np.cos(ang)

    max_monthly_att = int(s_geo.groupby(["Year", "Month"]).size().max()) if not s_geo.empty else 25

    world_base = gpd.read_file(shp_path)
    iso_col = "ISO_A3" if "ISO_A3" in world_base.columns else ("ADM0_A3" if "ADM0_A3" in world_base.columns else world_base.columns[0])
    corrs = map_data["correlations"]

    years_list = list(range(start_year, end_year + 1))
    total_frames = len(years_list) * 12
    frames = []
    frame_idx = 0

    for y in years_list:
        yd = map_data["yearly"][str(y)]
        k = yd["kpis"]
        b = k["bars"]
        c = yd["countries"]
        tour_map = {iso: val for iso, val in zip(c["iso3"], c["tourism_log"]) if val is not None}
        world_yr = world_base.copy()
        world_yr["tourism_log"] = world_yr[iso_col].map(tour_map)
        w_val = world_yr.dropna(subset=["tourism_log"])

        ytd_count = 0
        for m in range(1, 13):
            sd = map_data["seasonal"][str(m)]
            sk = sd["kpis"]
            cur_m = s_geo[(s_geo["Year"] == y) & (s_geo["Month"] == m)]
            m_count = len(cur_m)
            ytd_count += m_count

            fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
            fig.patch.set_facecolor("#1E3A8A")
            ax.set_facecolor("#1E3A8A")
            ax.set_xlim(-180, 180)
            ax.set_ylim(-58, 78)
            ax.set_axis_off()
            plt.subplots_adjust(left=0, right=1, top=1, bottom=0)

            # 1. Real NOAA ERSSTv5 monthly ocean SST shifted by real NOAA NCEI annual anomaly
            sst_field = real_sst_cube[m - 1] + float(k["temp_c"] or 0.0)
            ax.contourf(LON, LAT, sst_field, levels=np.linspace(-1.0, 31.0, 36), cmap=ocean_cmap, extend="both", zorder=1)
            ax.contour(LON, LAT, sst_field, levels=[12, 18, 24, 28], colors="white", alpha=0.22, linewidths=0.7, zorder=2)

            # 2. Continents shaded by REAL annual World Bank Coastal Tourism Arrivals
            world_yr.plot(ax=ax, color="#F1F5F9", edgecolor="#334155", linewidth=0.5, zorder=4)
            if not w_val.empty:
                w_val.plot(ax=ax, column="tourism_log", cmap="PuBu", vmin=-0.2, vmax=2.8, edgecolor="#334155", linewidth=0.5, zorder=5)

            ax.plot([-180, 180], [0, 0], linestyle=":", color="#FFFFFF", alpha=0.35, linewidth=1.0, zorder=6)

            # 3. Red Shark Attack Dots for this exact (Year, Month)
            nf_m = cur_m[cur_m["Fatal_clean"] != "Y"]
            fat_m = cur_m[cur_m["Fatal_clean"] == "Y"]
            if not nf_m.empty:
                ax.scatter(nf_m["lon_p"], nf_m["lat_p"], s=95, c="#EF4444", edgecolors="#FFFFFF", linewidths=1.2, alpha=0.96, zorder=7)
            if not fat_m.empty:
                ax.scatter(fat_m["lon_p"], fat_m["lat_p"], s=145, c="#7F1D1D", edgecolors="#FEF2F2", linewidths=1.6, alpha=0.98, zorder=8)

            # 4. Top-Left Title Card (Tourism + Ocean Temperature only)
            fig.patches.append(FancyBboxPatch(
                (0.015, 0.875), 0.56, 0.105,
                boxstyle="round,pad=0.008,rounding_size=0.014",
                transform=fig.transFigure, facecolor=(1, 1, 1, 0.93), edgecolor="#94A3B8", linewidth=0.9, zorder=20
            ))
            fig.text(0.026, 0.948, "Global Shark Attacks: Ocean Temperature & Coastal Tourism", fontsize=11.5, fontweight="bold", color="#0F172A", zorder=21)
            fig.text(0.026, 0.918, "GSAF Monthly Attacks (Red Dots) | NOAA ERSSTv5 + NCEI Ocean Temp | World Bank Coastal Tourism", fontsize=7.8, color="#475569", zorder=21)
            fig.text(0.026, 0.890, TEAM_MEMBERS, fontsize=7.8, fontweight="bold", color="#64748B", zorder=21)

            # 5. Top-Right Focused 4-Bar Live HUD (NO fisheries)
            hud_x, hud_y, hud_w, hud_h = 0.715, 0.565, 0.270, 0.415
            fig.patches.append(FancyBboxPatch(
                (hud_x, hud_y), hud_w, hud_h,
                boxstyle="round,pad=0.008,rounding_size=0.014",
                transform=fig.transFigure, facecolor=(1, 1, 1, 0.94), edgecolor="#94A3B8", linewidth=1.0, zorder=20
            ))
            fig.text(hud_x + 0.012, hud_y + hud_h - 0.036, f"{MONTH_SHORT[m - 1].upper()} {y}", fontsize=16, fontweight="bold", color="#0F172A", zorder=21)
            fig.text(hud_x + 0.012, hud_y + hud_h - 0.060, sd["season_label"], fontsize=8.1, fontweight="bold", color="#0284C7", zorder=21)

            hud_rows = [
                ("Monthly Shark Attacks", f"{m_count} this month", f"YTD {y}: {ytd_count} / {k['attacks']} annual", round((m_count / max(1, max_monthly_att)) * 100.0, 1), "#DC2626"),
                ("Annual Shark Attacks", f"{k['attacks']} / yr", f"{k['non_fatal']} non-fatal | {k['fatal']} fatal", b["attacks"], "#991B1B"),
                ("Ocean Temp (NOAA)", f"{k['temp_c']:+.2f} C", f"N: {sk['north_sst_c']:.1f} C | S: {sk['south_sst_c']:.1f} C (r=+{corrs['ocean_nf_r']:.2f})", b["temp"], "#EA580C"),
                ("Coastal Tourism (WB)", f"{k['tourism_b']:.2f} B / yr", f"Non-Fatal corr r = +{corrs['tourism_nf_r']:.2f} (R2=88%)", b["tourism"], "#2563EB"),
            ]
            row_y = hud_y + hud_h - 0.106
            bar_w_full = hud_w - 0.024
            for lbl, val, sub, pct, col in hud_rows:
                fig.text(hud_x + 0.012, row_y, lbl, fontsize=8.3, fontweight="bold", color="#1E293B", zorder=21)
                fig.text(hud_x + hud_w - 0.012, row_y, val, fontsize=8.5, fontweight="bold", color=col, ha="right", zorder=21)
                fig.patches.append(Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full, 0.010, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21))
                fig.patches.append(Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full * max(0.0, min(1.0, pct / 100.0)), 0.010, transform=fig.transFigure, facecolor=col, edgecolor="none", zorder=22))
                fig.text(hud_x + 0.012, row_y - 0.034, sub, fontsize=7.1, color="#64748B", zorder=21)
                row_y -= 0.074

            # 6. Bottom Continuous Timeline Bar (Years 2010 -> 2017 with monthly progress)
            fig.patches.append(FancyBboxPatch(
                (0.18, 0.025), 0.64, 0.068,
                boxstyle="round,pad=0.006,rounding_size=0.012",
                transform=fig.transFigure, facecolor=(1, 1, 1, 0.93), edgecolor="#94A3B8", linewidth=0.9, zorder=20
            ))
            prog_x, prog_w = 0.21, 0.58
            frac = frame_idx / max(1, total_frames - 1)
            fig.patches.append(Rectangle((prog_x, 0.064), prog_w, 0.008, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21))
            fig.patches.append(Rectangle((prog_x, 0.064), prog_w * frac, 0.008, transform=fig.transFigure, facecolor="#DC2626", edgecolor="none", zorder=22))
            for idx_y, ty in enumerate(years_list):
                tx = prog_x + prog_w * (idx_y / max(1, len(years_list) - 1))
                is_cur = (ty == y)
                fig.text(tx, 0.038, str(ty), fontsize=8.8 if is_cur else 7.8, fontweight="bold" if is_cur else "normal", color="#DC2626" if is_cur else "#475569", ha="center", zorder=22)

            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=100)
            plt.close(fig)
            buf.seek(0)
            frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE, colors=256))
            frame_idx += 1

    frames[0].save(output_path, save_all=True, append_images=frames[1:], duration=frame_ms, loop=0, optimize=True)
    return output_path


# Function for rendering a high-impact visual GIF of Shark Attacks progression vs. Coastal Tourism (1995-2017)
# Input: map_data (dict), shp_path (str), output_path (str), frame_ms (int)
# Output: output_path (str) of the written looping HD animated GIF with live-drawing dual progression chart
def export_tourism_progression_gif(
    map_data,
    shp_path,
    output_path="rendu/Laurent_tourism_progression.gif",
    frame_ms=460,
):
    import io
    import geopandas as gpd
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    from matplotlib.patches import FancyBboxPatch, Rectangle
    from PIL import Image

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    # Real NOAA ERSSTv5 annual ocean thermal backdrop (the visual style with real ocean plumes)
    nc_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../data/noaa_ersst_v5_ltm.nc")
    ersst = load_noaa_ersst_grid(nc_path)
    LON, LAT = np.meshgrid(ersst["lon"], ersst["lat"])
    annual_base_sst = np.nanmean(ersst["sst"], axis=0)

    ocean_cmap = LinearSegmentedColormap.from_list(
        "ocean_thermal_flow",
        [
            (0.00, "#1E3A8A"), (0.22, "#2563EB"), (0.42, "#38BDF8"),
            (0.58, "#5EEAD4"), (0.75, "#FBBF24"), (0.90, "#F97316"), (1.00, "#DC2626"),
        ],
    )

    world_base = gpd.read_file(shp_path)
    iso_col = "ISO_A3" if "ISO_A3" in world_base.columns else ("ADM0_A3" if "ADM0_A3" in world_base.columns else world_base.columns[0])
    corrs = map_data["correlations"]

    years_list = list(range(1995, 2018))
    y_min, y_max = years_list[0], years_list[-1]

    # Pre-extract global series for the live-drawing progression sparkline
    att_series = [map_data["yearly"][str(yr)]["kpis"]["non_fatal"] for yr in years_list]
    tour_series = [map_data["yearly"][str(yr)]["kpis"]["tourism_b"] for yr in years_list]

    frames = []
    for idx_y, y in enumerate(years_list):
        yd = map_data["yearly"][str(y)]
        k = yd["kpis"]
        b = k["bars"]
        c = yd["countries"]

        fig, ax = plt.subplots(figsize=(12.8, 7.2), dpi=100)
        fig.patch.set_facecolor("#1E3A8A")
        ax.set_facecolor("#1E3A8A")
        ax.set_xlim(-180, 180)
        ax.set_ylim(-58, 78)
        ax.set_axis_off()
        plt.subplots_adjust(left=0, right=1, top=1, bottom=0)

        # 1. Real NOAA ERSSTv5 ocean thermal field warming with real NOAA NCEI anomaly
        sst_yr = annual_base_sst + float(k["temp_c"] or 0.0) * 2.2
        ax.contourf(LON, LAT, sst_yr, levels=np.linspace(-1.0, 31.0, 36), cmap=ocean_cmap, extend="both", zorder=1)
        ax.contour(LON, LAT, sst_yr, levels=[12, 18, 24, 28], colors="white", alpha=0.20, linewidths=0.7, zorder=2)

        # 2. Continents shaded by REAL annual World Bank Coastal Tourism Arrivals (growing darker blue 1995 -> 2017)
        tour_map = {iso: val for iso, val in zip(c["iso3"], c["tourism_log"]) if val is not None}
        world_yr = world_base.copy()
        world_yr["tourism_log"] = world_yr[iso_col].map(tour_map)
        world_yr.plot(ax=ax, color="#F1F5F9", edgecolor="#334155", linewidth=0.5, zorder=4)
        w_val = world_yr.dropna(subset=["tourism_log"])
        if not w_val.empty:
            w_val.plot(ax=ax, column="tourism_log", cmap="PuBu", vmin=-0.1, vmax=2.5, edgecolor="#334155", linewidth=0.5, zorder=5)

        ax.plot([-180, 180], [0, 0], linestyle=":", color="#FFFFFF", alpha=0.32, linewidth=1.0, zorder=6)

        # 3. Vivid Red Shark Attack Dots for that year (multiplying along warm tourist coastlines)
        nf = yd["non_fatal_dots"]
        fat = yd["fatal_dots"]
        if nf["lat"]:
            ax.scatter(nf["lon"], nf["lat"], s=78, c="#EF4444", edgecolors="#FFFFFF", linewidths=1.1, alpha=0.96, zorder=7)
        if fat["lat"]:
            ax.scatter(fat["lon"], fat["lat"], s=122, c="#7F1D1D", edgecolors="#FEF2F2", linewidths=1.5, alpha=0.98, zorder=8)

        # 4. Top-Left Title Card
        fig.patches.append(FancyBboxPatch(
            (0.015, 0.875), 0.56, 0.105,
            boxstyle="round,pad=0.008,rounding_size=0.014",
            transform=fig.transFigure, facecolor=(1, 1, 1, 0.93), edgecolor="#94A3B8", linewidth=0.9, zorder=20
        ))
        fig.text(0.026, 0.948, "Shark Attacks Progression vs. Coastal Tourism Growth (1995-2017)", fontsize=11.2, fontweight="bold", color="#0F172A", zorder=21)
        fig.text(0.026, 0.918, "GSAF Attacks (Red Dots) | World Bank Coastal Tourism (Blue Land) | NOAA ERSSTv5 Ocean Temp", fontsize=7.8, color="#475569", zorder=21)
        fig.text(0.026, 0.890, TEAM_MEMBERS, fontsize=7.8, fontweight="bold", color="#64748B", zorder=21)

        # 5. Top-Right HUD Card with 3 Synchronized Bars + LIVE-DRAWING Dual Progression Curve
        hud_x, hud_y, hud_w, hud_h = 0.705, 0.445, 0.280, 0.535
        fig.patches.append(FancyBboxPatch(
            (hud_x, hud_y), hud_w, hud_h,
            boxstyle="round,pad=0.008,rounding_size=0.014",
            transform=fig.transFigure, facecolor=(1, 1, 1, 0.95), edgecolor="#94A3B8", linewidth=1.0, zorder=20
        ))
        fig.text(hud_x + 0.012, hud_y + hud_h - 0.036, f"YEAR {y}", fontsize=16, fontweight="bold", color="#0F172A", zorder=21)
        fig.text(hud_x + 0.012, hud_y + hud_h - 0.060, f"Tourism vs Non-Fatal Attacks: r = +{corrs['tourism_nf_r']:.2f} (R2=88%)", fontsize=7.9, fontweight="bold", color="#2563EB", zorder=21)

        hud_rows = [
            ("Shark Attacks (Red Dots)", f"{k['attacks']} / yr", f"{k['non_fatal']} non-fatal | {k['fatal']} fatal", b["attacks"], "#DC2626"),
            ("Coastal Tourism (World Bank)", f"{k['tourism_b']:.2f} B", f"+{((k['tourism_b']/tour_series[0])-1)*100:.0f}% vs 1995 ({tour_series[0]:.2f} B)", b["tourism"], "#2563EB"),
            ("Ocean Temp Anomaly (NOAA)", f"{k['temp_c']:+.2f} C", f"Non-Fatal corr r = +{corrs['ocean_nf_r']:.2f}", b["temp"], "#EA580C"),
        ]
        row_y = hud_y + hud_h - 0.104
        bar_w_full = hud_w - 0.024
        for lbl, val, sub, pct, col in hud_rows:
            fig.text(hud_x + 0.012, row_y, lbl, fontsize=8.3, fontweight="bold", color="#1E293B", zorder=21)
            fig.text(hud_x + hud_w - 0.012, row_y, val, fontsize=8.6, fontweight="bold", color=col, ha="right", zorder=21)
            fig.patches.append(Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full, 0.010, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21))
            fig.patches.append(Rectangle((hud_x + 0.012, row_y - 0.017), bar_w_full * max(0.0, min(1.0, pct / 100.0)), 0.010, transform=fig.transFigure, facecolor=col, edgecolor="none", zorder=22))
            fig.text(hud_x + 0.012, row_y - 0.034, sub, fontsize=7.1, color="#64748B", zorder=21)
            row_y -= 0.072

        # Live-Drawing Dual Progression Sparkline inside the bottom of the HUD card
        ax_ins = fig.add_axes([hud_x + 0.024, hud_y + 0.032, hud_w - 0.044, 0.155], zorder=25)
        ax_ins.set_facecolor("#F8FAFC")
        ax_ins.set_xlim(y_min, y_max)
        ax_ins.set_ylim(0.0, 1.12)
        # Normalize both curves to [0, 1] so their parallel climb is unmistakably clear
        att_norm = [v / max(att_series) for v in att_series[: idx_y + 1]]
        tour_norm = [v / max(tour_series) for v in tour_series[: idx_y + 1]]
        x_cur = years_list[: idx_y + 1]

        ax_ins.plot(x_cur, tour_norm, color="#2563EB", linewidth=2.3, label="Tourism (WLD)")
        ax_ins.plot(x_cur, att_norm, color="#DC2626", linewidth=2.3, label="Non-Fatal Attacks")
        ax_ins.scatter([y], [tour_norm[-1]], color="#2563EB", s=28, zorder=5)
        ax_ins.scatter([y], [att_norm[-1]], color="#DC2626", s=28, zorder=5)
        ax_ins.set_xticks([1995, 2005, 2017])
        ax_ins.set_yticks([])
        ax_ins.tick_params(axis="x", labelsize=7.5, colors="#475569")
        for sp in ["top", "right", "left"]:
            ax_ins.spines[sp].set_visible(False)
        ax_ins.spines["bottom"].set_color("#CBD5E1")
        ax_ins.legend(loc="upper left", fontsize=7.0, frameon=False)
        ax_ins.set_title("Live Parallel Climb (1995-2017)", fontsize=7.8, fontweight="bold", color="#334155", pad=2)

        # 6. Bottom Video Progress Bar (1995 -> 2017)
        fig.patches.append(FancyBboxPatch(
            (0.18, 0.025), 0.64, 0.068,
            boxstyle="round,pad=0.006,rounding_size=0.012",
            transform=fig.transFigure, facecolor=(1, 1, 1, 0.93), edgecolor="#94A3B8", linewidth=0.9, zorder=20
        ))
        prog_x, prog_w = 0.21, 0.58
        frac = (y - y_min) / max(1, (y_max - y_min))
        fig.patches.append(Rectangle((prog_x, 0.064), prog_w, 0.008, transform=fig.transFigure, facecolor="#E2E8F0", edgecolor="none", zorder=21))
        fig.patches.append(Rectangle((prog_x, 0.064), prog_w * frac, 0.008, transform=fig.transFigure, facecolor="#DC2626", edgecolor="none", zorder=22))
        for ty in [1995, 2000, 2005, 2010, 2015, 2017]:
            tx = prog_x + prog_w * ((ty - y_min) / max(1, (y_max - y_min)))
            is_cur = (ty == y)
            fig.text(tx, 0.038, str(ty), fontsize=8.8 if is_cur else 7.8, fontweight="bold" if is_cur else "normal", color="#DC2626" if is_cur else "#475569", ha="center", zorder=22)

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=100)
        plt.close(fig)
        buf.seek(0)
        frames.append(Image.open(buf).convert("P", palette=Image.ADAPTIVE, colors=256))

    frames[0].save(output_path, save_all=True, append_images=frames[1:], duration=frame_ms, loop=0, optimize=True)
    return output_path


def _is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(("127.0.0.1", port)) == 0


# Function for exporting and launching the auto-playing World Map Video Dashboard at the end of a notebook
# Input: map_data (dict), html_output_path (str), port (int), open_browser (bool), start_server (bool)
# Output: dictionary with dashboard URL, HTML file path, and Dash app instance
def launch_world_map_dashboard(
    map_data,
    html_output_path="Laurent_world_map_dashboard.html",
    port=8051,
    open_browser=True,
    start_server=True,
):
    abs_html = os.path.abspath(html_output_path)
    export_world_map_dashboard_html(map_data, abs_html)

    app = create_world_map_dash_app(map_data)
    url = f"http://127.0.0.1:{port}/"

    if start_server and not _is_port_in_use(port):
        server_thread = threading.Thread(
            target=lambda: app.run(debug=False, host="127.0.0.1", port=port, use_reloader=False),
            daemon=True,
        )
        server_thread.start()

    target_to_open = url if start_server else f"file:///{abs_html.replace(os.sep, '/')}"
    if open_browser:
        webbrowser.open(target_to_open)

    try:
        from IPython.display import display, HTML

        file_uri = f"file:///{abs_html.replace(os.sep, '/')}"
        banner = f"""
        <div style="border:1px solid #0284C7;background:#F0F9FF;padding:14px 18px;border-radius:10px;font-family:Arial,sans-serif;">
          <div style="font-size:15px;font-weight:700;color:#0F172A;margin-bottom:6px;">
            Interactive Seasonal World Map Video Dashboard Ready
          </div>
          <div style="font-size:13px;color:#334155;margin-bottom:8px;">
            Auto-playing Jan-Dec seasonal ocean temperature video + 1960-2017 annual multi-driver mode.
          </div>
          <a href="{url}" target="_blank" style="display:inline-block;background:#DC2626;color:#FFFFFF;padding:7px 14px;border-radius:6px;text-decoration:none;font-weight:700;font-size:12px;margin-right:10px;">
            Open Live Dash Video Dashboard ({url})
          </a>
          <a href="{file_uri}" target="_blank" style="display:inline-block;background:#0284C7;color:#FFFFFF;padding:7px 14px;border-radius:6px;text-decoration:none;font-weight:700;font-size:12px;">
            Open Standalone Interactive HTML Video
          </a>
        </div>
        """
        display(HTML(banner))
    except Exception:
        pass

    return {"url": url, "html_path": abs_html, "app": app}


if __name__ == "__main__":
    import sys

    src_dir = os.path.dirname(os.path.abspath(__file__))
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    from data_loader import (
        load_shark_data,
        load_tourism_data,
        load_ocean_temp_data,
        load_fisheries_data,
        load_overfished_stocks_data,
        clean_shark_data,
    )

    data_dir = os.path.join(src_dir, "../data")
    shark = clean_shark_data(load_shark_data(os.path.join(data_dir, "attacks.csv")))
    geo = pd.read_csv(os.path.join(data_dir, "locations_geocoded.csv"))
    tourism = load_tourism_data(os.path.join(data_dir, "tourism_arrivals.csv"))
    ocean = load_ocean_temp_data(os.path.join(data_dir, "ocean_temperature.csv"))
    fish = load_fisheries_data(os.path.join(data_dir, "fisheries_capture.csv"))
    overfished = load_overfished_stocks_data(os.path.join(data_dir, "overfished_stocks.csv"))

    print("Building Seasonal & Annual World Map Video dataset...")
    map_data = build_world_map_data(shark, geo, tourism, ocean, fish, overfished, start_year=1960, end_year=2017)

    out_html = os.path.join(src_dir, "../../rendu/Laurent_world_map_dashboard.html")
    export_world_map_dashboard_html(map_data, out_html)
    print(f"Exported standalone auto-playing video HTML: {out_html}")

    app = create_world_map_dash_app(map_data)
    print("Starting Seasonal Video World Map Dash server at http://127.0.0.1:8051/")
    app.run(debug=False, port=8051)
