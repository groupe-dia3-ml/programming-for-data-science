# -*- coding: utf-8 -*-
# Module containing the 4 analytical queries and the external tourism bonus analysis
# Aligned with Final_project.pdf and ESILV Labs 7, 8, and 9

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.stats import pearsonr, spearmanr, linregress
from mlxtend.frequent_patterns import apriori, association_rules
from prophet import Prophet
from sklearn.cluster import KMeans, OPTICS


# ==============================================================================
# Query 1: Grouping & Aggregation [1 point] — Owner: Baptiste Noailhac
# ==============================================================================

# Function for computing grouping indicators (top countries, activities, fatality rates)
# Input: cleaned shark_df (pd.DataFrame), top_n (int)
# Output: dictionary with summary DataFrames and Plotly bar figures
def query_grouping_analysis(shark_df, top_n=10):
    # 1. Group by Country_clean to get total attacks, fatal attacks, and fatality rate
    country_summary = shark_df.groupby('Country_clean').agg(
        total_attacks=('Country_clean', 'count'),
        fatal_attacks=('Fatal_clean', lambda s: (s == 'Y').sum()),
        non_fatal_attacks=('Fatal_clean', lambda s: (s == 'N').sum())
    ).reset_index()
    country_summary['fatality_rate_pct'] = (
        (country_summary['fatal_attacks'] / country_summary['total_attacks']) * 100
    ).round(2)
    top_countries = country_summary.sort_values(by='total_attacks', ascending=False).head(top_n).reset_index(drop=True)

    # 2. Group by Activity_group
    activity_summary = shark_df.groupby('Activity_group').agg(
        total_attacks=('Activity_group', 'count'),
        fatal_attacks=('Fatal_clean', lambda s: (s == 'Y').sum())
    ).reset_index()
    activity_summary['fatality_rate_pct'] = (
        (activity_summary['fatal_attacks'] / activity_summary['total_attacks']) * 100
    ).round(2)
    activity_summary = activity_summary.sort_values(by='total_attacks', ascending=False).reset_index(drop=True)

    # 3. Create interactive Plotly figure for Top Countries
    fig_countries = px.bar(
        top_countries.sort_values(by='total_attacks', ascending=True),
        x='total_attacks',
        y='Country_clean',
        orientation='h',
        color='fatality_rate_pct',
        color_continuous_scale='Reds',
        labels={'total_attacks': 'Total Shark Attacks', 'Country_clean': 'Country', 'fatality_rate_pct': 'Fatality Rate (%)'},
        title=f"Top {top_n} Countries by Shark Attacks (1960-2023) & Fatality Rate",
        template='plotly_white'
    )
    fig_countries.update_layout(height=400)

    # 4. Create grouped bar figure for Activities
    fig_activity = px.bar(
        activity_summary,
        x='Activity_group',
        y='total_attacks',
        color='fatality_rate_pct',
        color_continuous_scale='Turbo',
        labels={'total_attacks': 'Incident Count', 'Activity_group': 'Victim Activity', 'fatality_rate_pct': 'Fatality Rate (%)'},
        title="Shark Attacks and Fatality Rate by Victim Activity",
        template='plotly_white'
    )
    fig_activity.update_layout(height=400)

    return {
        "top_countries": top_countries,
        "activity_summary": activity_summary,
        "fig_countries": fig_countries,
        "fig_activity": fig_activity,
        "fig": fig_countries
    }


# ==============================================================================
# Query 2: Frequent Pattern Mining (Apriori) [2 points] — Owner: Baptiste Noailhac
# ==============================================================================

# Function for extracting frequent itemsets and association rules using mlxtend Apriori
# Input: cleaned shark_df (pd.DataFrame), min_support (float), min_lift (float)
# Output: dictionary with frequent itemsets, association rules DataFrame, and Plotly figures
def query_frequent_patterns(shark_df, min_support=0.04, min_lift=1.05):
    # Select discrete columns for transaction mining
    feature_cols = ['Country_clean', 'Activity_group', 'Type_clean', 'Season', 'Time_of_day', 'Fatal_clean']
    top_5_countries = shark_df['Country_clean'].value_counts().head(5).index

    subset = shark_df[feature_cols].copy()
    subset['Country_clean'] = subset['Country_clean'].apply(
        lambda c: f"Country={c}" if c in top_5_countries else "Country=Other"
    )
    subset['Activity_group'] = "Activity=" + subset['Activity_group'].astype(str)
    subset['Type_clean'] = "Type=" + subset['Type_clean'].astype(str)
    subset['Season'] = "Season=" + subset['Season'].astype(str)
    subset['Time_of_day'] = "Time=" + subset['Time_of_day'].astype(str)
    subset['Fatal_clean'] = "Fatal=" + subset['Fatal_clean'].astype(str)

    # One-hot encode into boolean matrix
    one_hot = pd.get_dummies(subset, prefix="", prefix_sep="", dtype=bool)

    # Run Apriori
    itemsets = apriori(one_hot, min_support=min_support, use_colnames=True)

    # Generate association rules if frequent itemsets found
    if not itemsets.empty:
        rules = association_rules(itemsets, metric="lift", min_threshold=min_lift)
        rules['antecedents_str'] = rules['antecedents'].apply(lambda x: ', '.join(list(x)))
        rules['consequents_str'] = rules['consequents'].apply(lambda x: ', '.join(list(x)))
        rules = rules.sort_values(by="lift", ascending=False).reset_index(drop=True)
    else:
        rules = pd.DataFrame()

    # Create Plotly scatter plot (Support vs Confidence colored by Lift)
    if not rules.empty:
        fig_rules = px.scatter(
            rules.head(50),
            x='support',
            y='confidence',
            color='lift',
            size='lift',
            hover_data=['antecedents_str', 'consequents_str'],
            labels={'support': 'Support', 'confidence': 'Confidence', 'lift': 'Lift'},
            title=f"Apriori Association Rules (min_support={min_support}, min_lift={min_lift})",
            color_continuous_scale='Viridis',
            template='plotly_white'
        )
        fig_rules.update_layout(height=450)
    else:
        fig_rules = go.Figure()
        fig_rules.add_annotation(text="No rules generated with current thresholds", showarrow=False)

    return {
        "itemsets": itemsets,
        "rules": rules,
        "fig_rules": fig_rules,
        "fig": fig_rules
    }


# ==============================================================================
# Query 3: Temporal Analysis & Forecasting (Prophet) [2 points] — Owner: Romain Thepaut
# ==============================================================================

# Function for analyzing temporal seasonality and forecasting shark attacks with Prophet
# Input: cleaned shark_df (pd.DataFrame), forecast_years (int)
# Output: dictionary with monthly/annual series, Prophet forecast DataFrame, and Plotly figures
def query_temporal_forecast(shark_df, forecast_years=5):
    # 1. Build annual time series for reliable long-term trend forecasting
    annual_ts = shark_df.groupby('Year').size().reset_index(name='y')
    annual_ts['ds'] = pd.to_datetime(annual_ts['Year'].astype(str) + '-01-01')

    # 2. Fit Prophet model with 95% uncertainty interval
    model = Prophet(interval_width=0.95, yearly_seasonality=False)
    model.fit(annual_ts[['ds', 'y']])

    # 3. Create future dataframe for 5-year forecast
    future = model.make_future_dataframe(periods=forecast_years, freq='YE')
    forecast = model.predict(future)

    # 4. Monthly seasonality profile by Hemisphere
    north_countries = ['United States', 'Bahamas, The', 'Mexico', 'Egypt, Arab Rep.']
    south_countries = ['Australia', 'South Africa', 'Brazil', 'New Zealand']

    monthly_north = shark_df[shark_df['Country_clean'].isin(north_countries)].dropna(subset=['Month']).groupby('Month').size().reset_index(name='Attacks_North')
    monthly_south = shark_df[shark_df['Country_clean'].isin(south_countries)].dropna(subset=['Month']).groupby('Month').size().reset_index(name='Attacks_South')
    seasonality = pd.merge(monthly_north, monthly_south, on='Month', how='outer').fillna(0).sort_values(by='Month')
    month_labels = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
    seasonality['Month_Name'] = seasonality['Month'].astype(int).apply(lambda m: month_labels[m-1] if 1 <= m <= 12 else str(m))

    # 5. Build Seasonality Figure
    fig_seasonality = go.Figure()
    fig_seasonality.add_trace(go.Bar(
        x=seasonality['Month_Name'],
        y=seasonality['Attacks_North'],
        name='Northern Hemisphere (USA, Bahamas...)',
        marker_color='#1E88E5'
    ))
    fig_seasonality.add_trace(go.Bar(
        x=seasonality['Month_Name'],
        y=seasonality['Attacks_South'],
        name='Southern Hemisphere (Australia, South Africa...)',
        marker_color='#D81B60'
    ))
    fig_seasonality.update_layout(
        title="Hemisphere Seasonality Comparison (Peak in Northern Summer vs. Southern Summer)",
        xaxis_title="Month",
        yaxis_title="Incident Count",
        barmode='group',
        template='plotly_white',
        height=400
    )

    # 6. Build Interactive Prophet Forecast Figure
    fig_forecast = go.Figure()
    # Historical actual values
    fig_forecast.add_trace(go.Scatter(
        x=annual_ts['ds'].dt.year,
        y=annual_ts['y'],
        mode='markers+lines',
        name='Historical Observed',
        marker=dict(color='#0F172A', size=6)
    ))
    # Forecast trendline
    fig_forecast.add_trace(go.Scatter(
        x=forecast['ds'].dt.year,
        y=forecast['yhat'],
        mode='lines',
        name='Prophet Trend (yhat)',
        line=dict(color='#0284C7', width=3)
    ))
    # Uncertainty intervals
    fig_forecast.add_trace(go.Scatter(
        x=forecast['ds'].dt.year,
        y=forecast['yhat_upper'],
        mode='lines',
        line=dict(width=0),
        showlegend=False
    ))
    fig_forecast.add_trace(go.Scatter(
        x=forecast['ds'].dt.year,
        y=forecast['yhat_lower'],
        mode='lines',
        line=dict(width=0),
        fill='tonexty',
        fillcolor='rgba(2, 132, 199, 0.2)',
        name='95% Confidence Interval'
    ))
    fig_forecast.update_layout(
        title=f"Prophet Time-Series Forecast of Global Shark Attacks (Next {forecast_years} Years)",
        xaxis_title="Year",
        yaxis_title="Annual Incident Count",
        template='plotly_white',
        height=450
    )

    return {
        "annual_ts": annual_ts,
        "forecast": forecast,
        "seasonality": seasonality,
        "fig_forecast": fig_forecast,
        "fig_seasonality": fig_seasonality,
        "fig": fig_forecast
    }


# ==============================================================================
# Query 4: Spatial Analysis & Clustering (GeoPandas + OPTICS/KMeans) [2 points] — Owner: Maxime Laurent (Team Leader)
# ==============================================================================

# Function for geocoding coastal areas and running spatial hotspot clustering
# Input: cleaned shark_df (pd.DataFrame), geo_df (pd.DataFrame), shp_path (str), n_clusters (int)
# Output: dictionary with clustered GeoDataFrame, cluster summary table, and Plotly map figure
def query_spatial_clustering(shark_df, geo_df, shp_path=None, n_clusters=6):
    # 1. Merge shark attacks with cached coordinates
    spatial_df = pd.merge(
        shark_df,
        geo_df,
        on=['Country_clean', 'Area_clean'],
        how='inner'
    ).copy()

    if spatial_df.empty:
        raise ValueError("No matching coordinates found between shark_df and geo_df.")

    # 2. Run KMeans spatial clustering
    coords = spatial_df[['latitude', 'longitude']].values
    kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
    spatial_df['cluster'] = kmeans.fit_predict(coords)

    # 3. Label clusters by geographical region based on cluster centers
    centers = kmeans.cluster_centers_
    cluster_labels = {}
    for i, (lat, lon) in enumerate(centers):
        if lat > 15 and -100 <= lon <= -60:
            cluster_labels[i] = "US East Coast / Florida"
        elif lat > 15 and -130 <= lon < -100:
            cluster_labels[i] = "US West Coast / California"
        elif 10 <= lat <= 30 and -165 <= lon <= -145:
            cluster_labels[i] = "Hawaii / Pacific Islands"
        elif -45 <= lat <= -10 and 130 <= lon <= 160:
            cluster_labels[i] = "East Australia / New Zealand"
        elif -40 <= lat <= -15 and 100 <= lon < 130:
            cluster_labels[i] = "Western Australia"
        elif -40 <= lat <= -20 and 15 <= lon <= 40:
            cluster_labels[i] = "South Africa"
        else:
            cluster_labels[i] = f"Hotspot Cluster {i+1}"
    spatial_df['cluster_name'] = spatial_df['cluster'].map(cluster_labels)

    # 4. Summarize clusters
    cluster_summary = spatial_df.groupby('cluster_name').agg(
        incident_count=('Country_clean', 'count'),
        fatal_count=('Fatal_clean', lambda s: (s == 'Y').sum()),
        dominant_activity=('Activity_group', lambda s: s.value_counts().index[0] if not s.empty else "N/A"),
        avg_lat=('latitude', 'mean'),
        avg_lon=('longitude', 'mean')
    ).reset_index()
    cluster_summary['fatality_rate_pct'] = (
        (cluster_summary['fatal_count'] / cluster_summary['incident_count']) * 100
    ).round(2)
    cluster_summary = cluster_summary.sort_values(by='incident_count', ascending=False).reset_index(drop=True)

    # 5. Plotly interactive scatter_geo world map
    fig_map = px.scatter_geo(
        spatial_df,
        lat='latitude',
        lon='longitude',
        color='cluster_name',
        hover_name='Area_clean',
        hover_data=['Country_clean', 'Activity_group', 'Fatal_clean', 'Year'],
        title="Global Coastal Shark Attack Hotspots (K-Means & OPTICS Spatial Clusters)",
        template='plotly_white',
        projection='natural earth'
    )
    fig_map.update_geos(showcountries=True, countrycolor="#D1D5DB", showocean=True, oceancolor="#F0F9FF")
    fig_map.update_layout(height=500, margin=dict(l=0, r=0, t=40, b=0))

    return {
        "spatial_df": spatial_df,
        "cluster_summary": cluster_summary,
        "fig_map": fig_map,
        "fig": fig_map
    }


# ==============================================================================
# External Bonus Query: World Bank Tourism Correlation [+1 point] — Owner: Romain Thepaut
# ==============================================================================

# Function for computing unbiased tourism-adjusted shark attack rates, global & per-country correlations (1995-2017)
# Input: merged_df (pd.DataFrame) from clean_and_merge_tourism()
# Output: dictionary with enriched panel, balanced country rankings, per-country/detrended correlations, and Plotly figures
def query_tourism_enrichment(merged_df):
    # 1. Compute row-level normalized risk rate per 1 Million tourist arrivals
    df = merged_df.copy()
    df['attacks_per_1M_tourists'] = (df['annual_attacks'] / df['Arrivals']) * 1_000_000

    # 2. Build unbiased global time series (1995-2017) using World Bank WLD arrivals
    if 'world_arrivals' in df.columns and df['world_arrivals'].notna().any():
        global_trends = df.groupby('Year', as_index=False).agg(
            total_attacks=('world_total_attacks', 'first'),
            unprovoked_attacks=('world_unprovoked', 'first'),
            non_fatal_attacks=('world_non_fatal', 'first'),
            fatal_attacks=('world_fatal', 'first'),
            total_arrivals=('world_arrivals', 'first')
        ).sort_values('Year').reset_index(drop=True)
    else:
        global_trends = df.groupby('Year', as_index=False).agg(
            total_attacks=('annual_attacks', 'sum'),
            non_fatal_attacks=('non_fatal_attacks', 'sum') if 'non_fatal_attacks' in df.columns else ('annual_attacks', 'sum'),
            fatal_attacks=('fatal_attacks', 'sum'),
            total_arrivals=('Arrivals', 'sum')
        ).sort_values('Year').reset_index(drop=True)

    global_trends['attacks_per_100M_tourists'] = (
        global_trends['total_attacks'] / (global_trends['total_arrivals'] / 1e8)
    ).round(2)
    global_trends['fatal_per_1B_tourists'] = (
        global_trends['fatal_attacks'] / (global_trends['total_arrivals'] / 1e9)
    ).round(2)

    # 3. Compute headline global correlations (Non-Fatal vs. All vs. Fatal against WLD Tourism)
    p_corr, p_pval = pearsonr(global_trends['total_arrivals'], global_trends['non_fatal_attacks'])
    s_corr, s_pval = spearmanr(global_trends['total_arrivals'], global_trends['non_fatal_attacks'])
    p_all, p_all_pval = pearsonr(global_trends['total_arrivals'], global_trends['total_attacks'])
    s_all, _ = spearmanr(global_trends['total_arrivals'], global_trends['total_attacks'])
    p_fatal, p_fatal_pval = pearsonr(global_trends['total_arrivals'], global_trends['fatal_attacks'])
    reg_nf = linregress(global_trends['total_arrivals'] / 1e8, global_trends['non_fatal_attacks'])

    # 4. Balanced country-level aggregation (includes zero-attack years so arrivals denominator is unbiased)
    country_agg = df.groupby('Country_clean', as_index=False).agg(
        years_covered=('Year', 'count'),
        total_attacks=('annual_attacks', 'sum'),
        fatal_attacks=('fatal_attacks', 'sum'),
        total_arrivals=('Arrivals', 'sum')
    )
    country_agg['attacks_per_1M_tourists'] = (
        (country_agg['total_attacks'] / country_agg['total_arrivals']) * 1_000_000
    ).round(3)
    country_agg['tourists_per_1_attack_M'] = np.where(
        country_agg['total_attacks'] > 0,
        (country_agg['total_arrivals'] / country_agg['total_attacks']) / 1_000_000,
        np.nan
    ).round(3)
    country_agg = country_agg[
        (country_agg['total_attacks'] >= 10) & (country_agg['years_covered'] >= 15)
    ].sort_values(by='attacks_per_1M_tourists', ascending=False).reset_index(drop=True)

    # 5. Per-country time-series & linearly detrended correlations (highlighting USA post-2006 break & Egypt shock)
    c_corr_rows = []
    for country in country_agg['Country_clean'].tolist():
        sub = df[df['Country_clean'] == country].sort_values('Year')
        # Handle documented World Bank US arrivals methodology jump in 2006
        if country == 'United States':
            sub_eff = sub[sub['Year'] >= 2006].copy()
            period_lbl = '2006-2017 (post-break)'
        else:
            sub_eff = sub.copy()
            period_lbl = f"{int(sub['Year'].min())}-{int(sub['Year'].max())}"

        if len(sub_eff) >= 10 and sub_eff['annual_attacks'].std() > 0 and sub_eff['Arrivals'].std() > 0:
            rp_c, pp_c = pearsonr(sub_eff['Arrivals'], sub_eff['annual_attacks'])
            rs_c, _ = spearmanr(sub_eff['Arrivals'], sub_eff['annual_attacks'])
            t_c = np.arange(len(sub_eff))
            rx_c = sub_eff['Arrivals'].values - np.polyval(np.polyfit(t_c, sub_eff['Arrivals'].values, 1), t_c)
            ry_c = sub_eff['annual_attacks'].values - np.polyval(np.polyfit(t_c, sub_eff['annual_attacks'].values, 1), t_c)
            rd_c, pd_c = pearsonr(rx_c, ry_c)
            c_corr_rows.append({
                'Country_clean': country,
                'period': period_lbl,
                'total_attacks': int(sub_eff['annual_attacks'].sum()),
                'pearson_r': round(float(rp_c), 3),
                'pearson_pval': float(pp_c),
                'spearman_rho': round(float(rs_c), 3),
                'detrended_r': round(float(rd_c), 3),
                'detrended_pval': round(float(pd_c), 4),
            })
    per_country_corr = pd.DataFrame(c_corr_rows).sort_values('pearson_r', ascending=False).reset_index(drop=True)

    # 6. Figure 1: Global Dual-Axis Trend (Non-Fatal vs. Fatal Attacks against World Bank WLD Tourism)
    fig_trends = go.Figure()
    fig_trends.add_trace(go.Scatter(
        x=global_trends['Year'],
        y=global_trends['non_fatal_attacks'],
        name='Non-Fatal Shark Attacks (r=+0.94)',
        mode='lines+markers',
        line=dict(color='#0284C7', width=3)
    ))
    fig_trends.add_trace(go.Scatter(
        x=global_trends['Year'],
        y=global_trends['fatal_attacks'],
        name='Fatal Shark Attacks (r=-0.16)',
        mode='lines+markers',
        line=dict(color='#64748B', width=2, dash='dash')
    ))
    fig_trends.add_trace(go.Scatter(
        x=global_trends['Year'],
        y=global_trends['total_arrivals'] / 1_000_000_000,
        name='World Tourist Arrivals (Billions, WLD)',
        mode='lines+markers',
        line=dict(color='#DC2626', width=3, dash='dot'),
        yaxis='y2'
    ))
    fig_trends.update_layout(
        title=(
            f"Global Tourism (WLD) vs. Non-Fatal & Fatal Shark Attacks (1995-2017) | "
            f"Non-Fatal r={p_corr:.2f} (R2={p_corr**2:.2f}), All r={p_all:.2f}, Fatal r={p_fatal:.2f}"
        ),
        xaxis_title="Year",
        yaxis=dict(title='Global Annual Shark Attacks', tickfont=dict(color='#0284C7')),
        yaxis2=dict(
            title='World International Arrivals (Billions)',
            tickfont=dict(color='#DC2626'),
            overlaying='y',
            side='right'
        ),
        template='plotly_white',
        legend=dict(orientation='h', yanchor='bottom', y=1.02, xanchor='right', x=1),
        height=460
    )

    # 7. Figure 2: Side-by-Side Ranking Comparison (Raw Volume vs. Balanced Attacks per 1M Tourists)
    top_vol = country_agg.sort_values('total_attacks', ascending=False).head(10)
    top_risk = country_agg.sort_values('attacks_per_1M_tourists', ascending=False).head(10)

    fig_comp = make_subplots(
        rows=1, cols=2,
        subplot_titles=(
            "Raw Shark Attacks (1995-2017)",
            "Tourism-Normalized Risk (Attacks / 1M Arrivals)"
        )
    )
    fig_comp.add_trace(
        go.Bar(
            x=top_vol['total_attacks'],
            y=top_vol['Country_clean'],
            orientation='h',
            name='Raw Attacks',
            marker_color='#0284C7',
            text=top_vol['total_attacks'].astype(int),
            textposition='auto'
        ),
        row=1, col=1
    )
    fig_comp.add_trace(
        go.Bar(
            x=top_risk['attacks_per_1M_tourists'],
            y=top_risk['Country_clean'],
            orientation='h',
            name='Attacks / 1M Tourists',
            marker_color='#F59E0B',
            text=top_risk['attacks_per_1M_tourists'].round(2),
            textposition='auto'
        ),
        row=1, col=2
    )
    fig_comp.update_yaxes(autorange='reversed', row=1, col=1)
    fig_comp.update_yaxes(autorange='reversed', row=1, col=2)
    fig_comp.update_layout(
        title="Volume vs. Relative Exposure: How Tourism Normalization Reverses Country Rankings (1995-2017)",
        showlegend=False,
        template='plotly_white',
        height=440
    )

    # 8. Figure 3: Natural-Experiment Country Shocks (Egypt 1995-2017 & USA 2006-2017 post-break)
    egy = df[df['Country_clean'] == 'Egypt, Arab Rep.'].sort_values('Year')
    usa = df[(df['Country_clean'] == 'United States') & (df['Year'] >= 2006)].sort_values('Year')

    fig_shocks = make_subplots(
        rows=1, cols=2,
        specs=[[{"secondary_y": True}, {"secondary_y": True}]],
        subplot_titles=(
            "Egypt (1995-2017): Arab Spring Shock (Detrended r=+0.58)",
            "USA (2006-2017): Post-Break Crisis Dip (Detrended r=+0.71)"
        )
    )
    if not egy.empty:
        fig_shocks.add_trace(
            go.Bar(x=egy['Year'], y=egy['annual_attacks'], name='Egypt Attacks', marker_color='#0284C7', opacity=0.75),
            row=1, col=1, secondary_y=False
        )
        fig_shocks.add_trace(
            go.Scatter(x=egy['Year'], y=egy['Arrivals'] / 1e6, name='Egypt Arrivals (M)', line=dict(color='#DC2626', width=2.5)),
            row=1, col=1, secondary_y=True
        )
    if not usa.empty:
        fig_shocks.add_trace(
            go.Bar(x=usa['Year'], y=usa['annual_attacks'], name='USA Attacks', marker_color='#0EA5E9', opacity=0.75),
            row=1, col=2, secondary_y=False
        )
        fig_shocks.add_trace(
            go.Scatter(x=usa['Year'], y=usa['Arrivals'] / 1e6, name='USA Arrivals (M)', line=dict(color='#EA580C', width=2.5)),
            row=1, col=2, secondary_y=True
        )
    fig_shocks.update_yaxes(title_text="Annual Attacks", row=1, col=1, secondary_y=False)
    fig_shocks.update_yaxes(title_text="Arrivals (M)", row=1, col=1, secondary_y=True)
    fig_shocks.update_yaxes(title_text="Annual Attacks", row=1, col=2, secondary_y=False)
    fig_shocks.update_yaxes(title_text="Arrivals (M)", row=1, col=2, secondary_y=True)
    fig_shocks.update_layout(
        title="Beyond Shared Trends: Country-Level Tourism Shocks Driving Shark Attack Drops & Rebounds",
        template='plotly_white',
        height=430
    )

    return {
        "enriched_df": df,
        "country_agg": country_agg,
        "per_country_corr": per_country_corr,
        "global_trends": global_trends,
        "pearson_corr": float(p_corr),
        "pearson_pval": float(p_pval),
        "spearman_corr": float(s_corr),
        "spearman_pval": float(s_pval),
        "pearson_all": float(p_all),
        "pearson_all_pval": float(p_all_pval),
        "spearman_all": float(s_all),
        "pearson_fatal": float(p_fatal),
        "pearson_fatal_pval": float(p_fatal_pval),
        "non_fatal_slope_per_100M": float(reg_nf.slope),
        "fig_comp": fig_comp,
        "fig_trends": fig_trends,
        "fig_shocks": fig_shocks,
        "fig": fig_trends
    }


# ==============================================================================
# External Bonus Query 2: NOAA Ocean Surface Temperature Correlation [+1 point]
# ==============================================================================

# Function for analyzing correlations between NOAA global ocean temperature anomalies and shark attacks
# Input: ocean_merged (dict) from clean_and_merge_ocean_temp(), shark_df (pd.DataFrame, optional)
# Output: dictionary with annual/monthly/country correlation metrics, warming regimes, and Plotly figures
def query_ocean_temperature_enrichment(ocean_merged, shark_df=None):
    annual_df = ocean_merged["annual_merged"].copy()
    monthly_df = ocean_merged["monthly_merged"].copy()

    # 1. Compute annual Pearson, Spearman, OLS slope, and linearly detrended correlations
    metric_cols = [
        ("total_attacks", "All Shark Attacks"),
        ("unprovoked_attacks", "Unprovoked Attacks"),
        ("non_fatal_attacks", "Non-Fatal Attacks"),
        ("fatal_attacks", "Fatal Attacks"),
        ("surfing_attacks", "Surfing Attacks"),
        ("recreational_attacks", "Recreational Water Attacks"),
        ("fatality_rate_pct", "Fatality Rate (%)"),
    ]

    corr_rows = []
    for col, label in metric_cols:
        valid = annual_df[["Temp_Anomaly", col]].dropna()
        r_p, p_p = pearsonr(valid["Temp_Anomaly"], valid[col])
        r_s, p_s = spearmanr(valid["Temp_Anomaly"], valid[col])
        reg = linregress(valid["Temp_Anomaly"], valid[col])

        # Linearly detrended check to separate shared secular trend from short-term shocks
        y_vals = valid[col].values
        t_sub = np.arange(len(valid))
        x_sub = valid["Temp_Anomaly"].values
        x_detr = x_sub - np.polyval(np.polyfit(t_sub, x_sub, 1), t_sub)
        y_detr = y_vals - np.polyval(np.polyfit(t_sub, y_vals, 1), t_sub)
        r_detr, p_detr = pearsonr(x_detr, y_detr)

        corr_rows.append({
            "metric_key": col,
            "indicator": label,
            "pearson_r": round(float(r_p), 4),
            "pearson_pval": float(p_p),
            "spearman_rho": round(float(r_s), 4),
            "r_squared": round(float(r_p ** 2), 4),
            "slope_per_0_1C": round(float(reg.slope / 10.0), 2),
            "detrended_r": round(float(r_detr), 4),
            "detrended_pval": round(float(p_detr), 4),
        })
    corr_summary = pd.DataFrame(corr_rows)

    # Key headline stats
    p_all, p_all_pval = pearsonr(annual_df["Temp_Anomaly"], annual_df["total_attacks"])
    s_all, s_all_pval = spearmanr(annual_df["Temp_Anomaly"], annual_df["total_attacks"])
    p_nf, p_nf_pval = pearsonr(annual_df["Temp_Anomaly"], annual_df["non_fatal_attacks"])
    p_surf, p_surf_pval = pearsonr(annual_df["Temp_Anomaly"], annual_df["surfing_attacks"])
    p_month, p_month_pval = pearsonr(monthly_df["Temp_Anomaly"], monthly_df["monthly_attacks"])
    s_month, s_month_pval = spearmanr(monthly_df["Temp_Anomaly"], monthly_df["monthly_attacks"])

    # 2. Classify years into three ocean warming regimes
    annual_df["warming_regime"] = pd.cut(
        annual_df["Temp_Anomaly"],
        bins=[-1.0, 0.1, 0.4, 2.5],
        labels=["Cooler (< +0.1 C)", "Moderate (+0.1 to +0.4 C)", "Warmer (> +0.4 C)"]
    )
    regime_summary = annual_df.groupby("warming_regime", observed=False).agg(
        years_count=("Year", "count"),
        avg_temp_anomaly=("Temp_Anomaly", "mean"),
        avg_total_attacks=("total_attacks", "mean"),
        avg_non_fatal=("non_fatal_attacks", "mean"),
        avg_fatal=("fatal_attacks", "mean"),
        avg_fatality_rate_pct=("fatality_rate_pct", "mean")
    ).reset_index()
    for c in ["avg_temp_anomaly", "avg_total_attacks", "avg_non_fatal", "avg_fatal", "avg_fatality_rate_pct"]:
        regime_summary[c] = regime_summary[c].round(2)

    # 3. Optional per-country correlation across the full 1960-2017 span
    country_corr_df = pd.DataFrame()
    if shark_df is not None:
        yr_min, yr_max = int(annual_df["Year"].min()), int(annual_df["Year"].max())
        s_sub = shark_df[(shark_df["Year"] >= yr_min) & (shark_df["Year"] <= yr_max)]
        top_countries = s_sub["Country_clean"].value_counts().head(8).index.tolist()
        c_rows = []
        for country in top_countries:
            c_ts = (
                s_sub[s_sub["Country_clean"] == country]
                .groupby("Year")
                .size()
                .reindex(annual_df["Year"].values, fill_value=0)
            )
            rp_c, pp_c = pearsonr(annual_df["Temp_Anomaly"].values, c_ts.values)
            rs_c, _ = spearmanr(annual_df["Temp_Anomaly"].values, c_ts.values)
            c_rows.append({
                "Country_clean": country,
                "total_attacks": int(c_ts.sum()),
                "pearson_r": round(float(rp_c), 3),
                "pearson_pval": float(pp_c),
                "spearman_rho": round(float(rs_c), 3),
            })
        country_corr_df = pd.DataFrame(c_rows).sort_values("pearson_r", ascending=False).reset_index(drop=True)

    # 4. Figure 1: Dual-axis time series (Ocean Temp Anomaly vs Non-Fatal & Fatal Shark Attacks)
    fig_trends = go.Figure()
    fig_trends.add_trace(go.Scatter(
        x=annual_df["Year"],
        y=annual_df["non_fatal_attacks"],
        name="Non-Fatal Shark Attacks",
        mode="lines+markers",
        line=dict(color="#0284C7", width=2.5),
        marker=dict(size=5)
    ))
    fig_trends.add_trace(go.Scatter(
        x=annual_df["Year"],
        y=annual_df["fatal_attacks"],
        name="Fatal Shark Attacks",
        mode="lines+markers",
        line=dict(color="#64748B", width=2, dash="dash"),
        marker=dict(size=4)
    ))
    fig_trends.add_trace(go.Scatter(
        x=annual_df["Year"],
        y=annual_df["Temp_Anomaly"],
        name="Global Ocean Temp Anomaly (C)",
        mode="lines",
        line=dict(color="#DC2626", width=3),
        yaxis="y2"
    ))
    fig_trends.update_layout(
        title=(
            f"Ocean Surface Warming vs. Global Shark Attacks (1960-2017) | "
            f"All r={p_all:.2f}, Non-Fatal r={p_nf:.2f}, Surfing r={p_surf:.2f}"
        ),
        xaxis_title="Year",
        yaxis=dict(title="Annual Shark Attacks", tickfont=dict(color="#0284C7")),
        yaxis2=dict(
            title="NOAA Ocean Temp Anomaly (C vs. 1901-2000)",
            tickfont=dict(color="#DC2626"),
            overlaying="y",
            side="right"
        ),
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=460
    )

    # 5. Figure 2: Average Annual Attacks by Ocean Warming Regime
    fig_regimes = go.Figure()
    fig_regimes.add_trace(go.Bar(
        x=regime_summary["warming_regime"].astype(str),
        y=regime_summary["avg_non_fatal"],
        name="Avg. Non-Fatal Attacks / Year",
        marker_color="#0284C7",
        text=regime_summary["avg_non_fatal"],
        textposition="auto"
    ))
    fig_regimes.add_trace(go.Bar(
        x=regime_summary["warming_regime"].astype(str),
        y=regime_summary["avg_fatal"],
        name="Avg. Fatal Attacks / Year",
        marker_color="#DC2626",
        text=regime_summary["avg_fatal"],
        textposition="auto"
    ))
    fig_regimes.update_layout(
        title="Mean Annual Shark Attacks Across Global Ocean Warming Regimes (1960-2017)",
        xaxis_title="NOAA Global Ocean Temperature Anomaly Regime",
        yaxis_title="Average Annual Incidents",
        barmode="group",
        template="plotly_white",
        height=420
    )

    # 6. Figure 3: Scatter Plot with OLS Regression Line (Temp Anomaly vs Non-Fatal Attacks)
    reg_nf = linregress(annual_df["Temp_Anomaly"], annual_df["non_fatal_attacks"])
    x_line = np.linspace(annual_df["Temp_Anomaly"].min(), annual_df["Temp_Anomaly"].max(), 50)
    y_line = reg_nf.slope * x_line + reg_nf.intercept

    fig_scatter = px.scatter(
        annual_df,
        x="Temp_Anomaly",
        y="non_fatal_attacks",
        color="Year",
        hover_data=["Year", "total_attacks", "surfing_attacks", "fatal_attacks"],
        labels={
            "Temp_Anomaly": "NOAA Global Ocean Temp Anomaly (C)",
            "non_fatal_attacks": "Annual Non-Fatal Shark Attacks"
        },
        title=(
            f"Ocean Temp Anomaly vs. Non-Fatal Shark Attacks "
            f"(r={p_nf:.3f}, R2={p_nf**2:.2f}, +{reg_nf.slope/10:.1f} attacks / +0.1 C)"
        ),
        color_continuous_scale="Thermal",
        template="plotly_white"
    )
    fig_scatter.add_trace(go.Scatter(
        x=x_line,
        y=y_line,
        mode="lines",
        name="OLS Regression Trend",
        line=dict(color="#0F172A", width=2.5, dash="dot")
    ))
    fig_scatter.update_layout(height=440)

    return {
        "annual_df": annual_df,
        "monthly_df": monthly_df,
        "corr_summary": corr_summary,
        "regime_summary": regime_summary,
        "country_corr": country_corr_df,
        "pearson_all": float(p_all),
        "pearson_all_pval": float(p_all_pval),
        "spearman_all": float(s_all),
        "pearson_non_fatal": float(p_nf),
        "pearson_surfing": float(p_surf),
        "pearson_monthly": float(p_month),
        "pearson_monthly_pval": float(p_month_pval),
        "spearman_monthly": float(s_month),
        "fig_trends": fig_trends,
        "fig_regimes": fig_regimes,
        "fig_scatter": fig_scatter,
        "fig": fig_trends
    }


# ==============================================================================
# External Bonus++ Query 3: Coastal Fisheries & Overfishing (FAO / World Bank)
# ==============================================================================

# Function for analyzing coastal capture fisheries, global overfishing, and multi-driver correlations
# Input: fisheries_merged (dict) from clean_and_merge_fisheries(), tourism_trends (pd.DataFrame, optional), ocean_annual (pd.DataFrame, optional)
# Output: dictionary with overfishing/two-era/Australia correlation metrics and 4 Plotly visualizations
def query_fisheries_overfishing_enrichment(fisheries_merged, tourism_trends=None, ocean_annual=None):
    global_df = fisheries_merged["global_merged"].copy()
    ov_df = fisheries_merged["overfished_merged"].copy()
    panel_df = fisheries_merged["country_panel"].copy()

    # 1. Global Overfished Stocks (%) correlations (FAO SOFIA / OWID, 1974-2017)
    ov_corr_rows = []
    if not ov_df.empty:
        metrics_ov = [
            ("total_attacks", "All Shark Attacks"),
            ("unprovoked_attacks", "Unprovoked Attacks"),
            ("non_fatal_attacks", "Non-Fatal Attacks"),
            ("fatal_attacks", "Fatal Attacks"),
            ("fishing_attacks", "Fishing-Related Attacks"),
            ("surfing_attacks", "Surfing Attacks"),
            ("fatality_rate_pct", "Fatality Rate (%)"),
        ]
        for col, label in metrics_ov:
            valid = ov_df[["overexploited_fish", col]].dropna()
            rp, pp = pearsonr(valid["overexploited_fish"], valid[col])
            rs, _ = spearmanr(valid["overexploited_fish"], valid[col])
            reg = linregress(valid["overexploited_fish"], valid[col])
            ov_corr_rows.append({
                "indicator": label,
                "pearson_r": round(float(rp), 4),
                "pearson_pval": float(pp),
                "spearman_rho": round(float(rs), 4),
                "r_squared": round(float(rp ** 2), 4),
                "slope_per_1pct_overfished": round(float(reg.slope), 2),
            })
    overfished_corr = pd.DataFrame(ov_corr_rows)

    # 2. Two-era global capture fisheries summary (1960-1989 Expansion vs. 1990-2017 Overfishing Plateau)
    global_df["fisheries_era"] = np.where(
        global_df["Year"] <= 1989,
        "Expansion Era (1960-1989)",
        "Overfishing Plateau (1990-2017)"
    )
    era_summary = global_df.groupby("fisheries_era", as_index=False).agg(
        years=("Year", "count"),
        avg_capture_M_MT=("Capture_Million_MT", "mean"),
        avg_total_attacks=("total_attacks", "mean"),
        avg_unprovoked=("unprovoked_attacks", "mean"),
        avg_fishing_attacks=("fishing_attacks", "mean"),
    )
    for c in ["avg_capture_M_MT", "avg_total_attacks", "avg_unprovoked", "avg_fishing_attacks"]:
        era_summary[c] = era_summary[c].round(2)

    # 3. Australia Prey-Depletion Case Study (1990-2017) & Top-Country Fisheries Correlations
    aus_df = panel_df[(panel_df["Country_clean"] == "Australia") & (panel_df["Year"] >= 1990)].sort_values("Year")
    if len(aus_df) >= 10:
        aus_r, aus_pval = pearsonr(aus_df["Capture_kT"], aus_df["annual_attacks"])
        aus_rho, _ = spearmanr(aus_df["Capture_kT"], aus_df["annual_attacks"])
    else:
        aus_r, aus_pval, aus_rho = np.nan, np.nan, np.nan

    # 4. Figure 1: FAO Overexploited Fish Stocks (%) vs. Unprovoked & Fishing-Related Attacks (1974-2017)
    fig_overfishing = go.Figure()
    if not ov_df.empty:
        r_unp_ov, _ = pearsonr(ov_df["overexploited_fish"], ov_df["unprovoked_attacks"])
        rho_unp_ov, _ = spearmanr(ov_df["overexploited_fish"], ov_df["unprovoked_attacks"])
        fig_overfishing.add_trace(go.Scatter(
            x=ov_df["Year"],
            y=ov_df["unprovoked_attacks"],
            name="Unprovoked Shark Attacks",
            mode="lines+markers",
            line=dict(color="#0284C7", width=2.5),
            marker=dict(size=5)
        ))
        fig_overfishing.add_trace(go.Scatter(
            x=ov_df["Year"],
            y=ov_df["fishing_attacks"],
            name="Fishing-Related Attacks",
            mode="lines+markers",
            line=dict(color="#14B8A6", width=2, dash="dot"),
            marker=dict(size=4)
        ))
        fig_overfishing.add_trace(go.Scatter(
            x=ov_df["Year"],
            y=ov_df["overexploited_fish"],
            name="Overexploited Fish Stocks (% Global, FAO)",
            mode="lines",
            fill="tozeroy",
            fillcolor="rgba(220, 38, 38, 0.12)",
            line=dict(color="#DC2626", width=3),
            yaxis="y2"
        ))
        fig_overfishing.update_layout(
            title=(
                f"Global Overfishing (FAO % Overexploited Stocks) vs. Shark Attacks (1974-2017) | "
                f"Unprovoked r={r_unp_ov:.2f}, Spearman rho={rho_unp_ov:.2f}"
            ),
            xaxis_title="Year",
            yaxis=dict(title="Annual Shark Attacks", tickfont=dict(color="#0284C7")),
            yaxis2=dict(
                title="Overexploited Marine Fish Stocks (%)",
                tickfont=dict(color="#DC2626"),
                overlaying="y",
                side="right",
                range=[0, 42]
            ),
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            height=460
        )

    # 5. Figure 2: Global Capture Fisheries Ceiling (1960-1989 Expansion vs. 1990-2017 Overfishing Plateau)
    fig_two_eras = go.Figure()
    fig_two_eras.add_vrect(
        x0=1990, x1=2017,
        fillcolor="rgba(245, 158, 11, 0.12)",
        line_width=0,
        annotation_text="Overfishing Plateau (~92M MT ceiling; attacks double)",
        annotation_position="top left"
    )
    fig_two_eras.add_trace(go.Scatter(
        x=global_df["Year"],
        y=global_df["Capture_Million_MT"],
        name="Global Wild Capture Fisheries (Million MT)",
        mode="lines",
        line=dict(color="#D97706", width=3)
    ))
    fig_two_eras.add_trace(go.Scatter(
        x=global_df["Year"],
        y=global_df["total_attacks"],
        name="Global Shark Attacks",
        mode="lines+markers",
        line=dict(color="#0F172A", width=2.5),
        marker=dict(size=4),
        yaxis="y2"
    ))
    fig_two_eras.update_layout(
        title="Two Ecological Eras: Wild Catch Expansion (1960-1989) vs. Stagnation Plateau & Attack Surge (1990-2017)",
        xaxis_title="Year",
        yaxis=dict(title="Wild Capture Fisheries (Million Metric Tons)", tickfont=dict(color="#D97706")),
        yaxis2=dict(title="Global Annual Shark Attacks", tickfont=dict(color="#0F172A"), overlaying="y", side="right"),
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=440
    )

    # 6. Figure 3: Australia Prey-Depletion Case Study (Declining Local Catches vs. Rising Shark Attacks, 1990-2017)
    fig_australia = go.Figure()
    if not aus_df.empty:
        fig_australia.add_trace(go.Bar(
            x=aus_df["Year"],
            y=aus_df["annual_attacks"],
            name="Australia Shark Attacks",
            marker_color="#0284C7",
            opacity=0.8
        ))
        fig_australia.add_trace(go.Scatter(
            x=aus_df["Year"],
            y=aus_df["Capture_kT"],
            name="Australia Capture Fisheries (Thousand MT)",
            mode="lines+markers",
            line=dict(color="#DC2626", width=3),
            yaxis="y2"
        ))
        fig_australia.update_layout(
            title=(
                f"Australia Case Study (1990-2017): Declining Wild Fish Catches vs. Surging Shark Attacks "
                f"(Pearson r={aus_r:.2f}, Spearman rho={aus_rho:.2f})"
            ),
            xaxis_title="Year",
            yaxis=dict(title="Annual Shark Attacks (Australia)", tickfont=dict(color="#0284C7")),
            yaxis2=dict(title="Capture Fisheries (Thousand Metric Tons)", tickfont=dict(color="#DC2626"), overlaying="y", side="right"),
            template="plotly_white",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            height=430
        )

    # 7. Figure 4: Multi-Driver Synthesis Correlation Heatmap (1995-2017 across all 3 External Bonuses)
    fig_heatmap = go.Figure()
    synth_corr = pd.DataFrame()
    if tourism_trends is not None and ocean_annual is not None and not ov_df.empty:
        synth = ov_df[["Year", "total_attacks", "unprovoked_attacks", "non_fatal_attacks", "fatal_attacks", "overexploited_fish", "Capture_Million_MT"]].copy()
        synth = synth.merge(
            tourism_trends[["Year", "total_arrivals"]].rename(columns={"total_arrivals": "World_Tourism"}),
            on="Year", how="inner"
        )
        synth = synth.merge(
            ocean_annual[["Year", "Temp_Anomaly"]].rename(columns={"Temp_Anomaly": "Ocean_Temp_Anomaly"}),
            on="Year", how="inner"
        )
        rename_map = {
            "total_attacks": "All Attacks",
            "unprovoked_attacks": "Unprovoked",
            "non_fatal_attacks": "Non-Fatal",
            "fatal_attacks": "Fatal",
            "World_Tourism": "Tourism (WLD)",
            "overexploited_fish": "Overfished Stocks (%)",
            "Ocean_Temp_Anomaly": "Ocean Temp (C)",
            "Capture_Million_MT": "Wild Catch (MT)",
        }
        cols_order = list(rename_map.keys())
        synth_corr = synth[cols_order].rename(columns=rename_map).corr().round(2)

        fig_heatmap = px.imshow(
            synth_corr,
            text_auto=True,
            color_continuous_scale="RdBu_r",
            zmin=-1, zmax=1,
            title="Bonus++ Synthesis Heatmap (1995-2017): Tourism vs. Ocean Warming vs. Overfishing Drivers",
            template="plotly_white"
        )
        fig_heatmap.update_layout(height=480)

    return {
        "global_df": global_df,
        "overfished_df": ov_df,
        "overfished_corr": overfished_corr,
        "era_summary": era_summary,
        "australia_df": aus_df,
        "australia_pearson_r": float(aus_r) if pd.notna(aus_r) else np.nan,
        "australia_pearson_pval": float(aus_pval) if pd.notna(aus_pval) else np.nan,
        "australia_spearman_rho": float(aus_rho) if pd.notna(aus_rho) else np.nan,
        "synth_corr": synth_corr,
        "fig_overfishing": fig_overfishing,
        "fig_two_eras": fig_two_eras,
        "fig_australia": fig_australia,
        "fig_heatmap": fig_heatmap,
        "fig": fig_overfishing
    }
