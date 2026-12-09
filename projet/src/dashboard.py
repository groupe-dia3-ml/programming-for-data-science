"""Minimal dashboard and offline figure report for the shark-incident project."""

import base64
import os
from html import escape as escape_html
from pathlib import Path

import dash
from dash import Input, Output, dcc, html
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import requests


PROJECT_TITLE = "Reported Shark Incidents"
BLUE, RUST, TEAL = "#315b8a", "#b45843", "#2f7c74"
PALETTE = (BLUE, RUST, TEAL, "#7a5a91", "#ad8336", "#5c8651")
GSAF_URL = "https://www.kaggle.com/datasets/mexwell/global-shark-attack"
TOURISM_URL = "https://data.worldbank.org/indicator/ST.INT.ARVL"
TEAM_MEMBERS = [
    "Maxime Laurent", "Louis Le Forestier", "Baptiste Noailhac",
    "Romain Thepaut", "Fabien Ramel", "Rayan Iguercha",
]

# Eight figures cover every query while leaving room for the live filters.
FIGURES = [
    ("01", "Reported incidents by country", "fig_countries",
     "Counts describe reporting volume, not individual risk."),
    ("02", "Activities at the time of the incident", "fig_activities",
     "Activity groups describe recorded circumstances, not exposure-adjusted risk."),
    ("03", "Association rules", "fig_rules",
     "Support and confidence show co-occurrence; lift does not establish a cause."),
    ("04", "Seasonal pattern", "fig_seasonality",
     "Monthly report shares peak in different local summers."),
    ("05", "Annual forecast", "fig_forecast",
     "The 95% interval conveys substantial uncertainty around the trend."),
    ("06", "Coastal clusters", "fig_map",
     "Area-level locations only; country centroids are excluded."),
    ("07", "Reports and tourism arrivals", "fig_comparison",
     "Arrivals are an imperfect exposure proxy: reports also include residents."),
    ("08", "Tourism and reports over time", "fig_dual_axis",
     "The time series is descriptive and does not establish a causal link."),
]

PAPER_CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { margin: 0; background: #fff; color: #222; font-family: 'STIX Two Text', 'Times New Roman', serif; }
.paper { max-width: 1120px; margin: 28px auto; padding: 48px 68px 64px; background: #fff; }
h1, h2 { font-family: inherit; font-weight: 400; }
h1 { margin: 0 0 14px; font-size: 42px; letter-spacing: -.025em; }
h2 { margin: 0 0 8px; font-size: 27px; }
.authors { margin: 0 auto 5px; max-width: 760px; font-size: 14px; line-height: 1.5; }
.affiliation { margin: 0; color: #555; font-size: 12px; }
.abstract { margin: 29px auto 0; max-width: 760px; border-top: 1px solid #bbb; padding-top: 16px; text-align: left; font-size: 14px; line-height: 1.5; }
.abstract strong { font-weight: 700; }
.metadata { margin: 9px auto 0; max-width: 760px; color: #555; text-align: left; font-size: 12px; line-height: 1.5; }
.metadata a { color: #333; text-decoration: underline; text-underline-offset: 3px; }
.paper-header { border-top: 2px solid #222; padding: 22px 0 28px; border-bottom: 1px solid #999; text-align: center; }
.summary { display: flex; gap: 42px; margin: 24px 0 30px; color: #222; font-size: 14px; }
.summary strong { font-family: inherit; font-size: 22px; font-weight: 400; margin-right: 7px; }
.controls { padding: 22px 0 28px; border-top: 1px solid #ccc; border-bottom: 1px solid #ccc; }
.controls-title { margin: 0 0 7px; font-size: 14px; font-weight: 700; }
.controls-note { margin: 0 0 18px; color: #555; font-size: 12px; }
.controls-grid { display: grid; grid-template-columns: 1.5fr 1fr 1fr; gap: 24px; align-items: start; }
.control-label { display: block; margin-bottom: 10px; color: #444; font-size: 12px; font-weight: 700; }
.Select-control, .Select-menu-outer, .Select-placeholder, .Select-value-label { font-family: inherit; color: #222; }
.Select-control { border: 1px solid #999; border-radius: 0; }
.rc-slider-track, .rc-slider-handle { background: #444; border-color: #444; }
.figure-section { margin: 48px 0 0; border-top: 1px solid #999; padding-top: 19px; }
.figure-head { display: flex; gap: 22px; align-items: baseline; }
.figure-number { color: #222; font-family: inherit; font-size: 22px; }
.figure-caption { margin: 0 0 16px 42px; color: #555; font-size: 13px; line-height: 1.45; }
.graph { width: 100%; }
.paper-footer { margin-top: 54px; border-top: 1px solid #999; padding-top: 19px; color: #555; font-size: 12px; line-height: 1.7; }
.paper-footer a { color: #222; text-decoration: underline; text-underline-offset: 3px; margin-right: 18px; }
@media (max-width: 760px) {
  .paper { margin: 0; padding: 28px 20px 44px; }
  h1 { font-size: 34px; }
  .summary { gap: 12px; flex-wrap: wrap; }
  .controls-grid { grid-template-columns: 1fr; gap: 20px; }
  .figure-section { margin-top: 38px; }
}
@media print {
  body { background: #fff; }
  .paper { margin: 0; max-width: none; padding: 25px; }
  .controls { display: none; }
  .figure-section { break-inside: avoid; }
}
"""


# Function for computing summary values from the cleaned datasets
# Input: clean_sharks (DataFrame), bonus_results (dict)
# Output: dictionary of formatted values for the dashboard header
def compute_dashboard_kpis(clean_sharks, bonus_results):
    total = int(len(clean_sharks))
    fatal = int((clean_sharks["Fatal_clean"] == "Y").sum())
    known = int(clean_sharks["Fatal_clean"].isin(("Y", "N")).sum())
    return {
        "total_incidents": f"{total:,}",
        "year_window": f"{int(clean_sharks['Year'].min())}–{int(clean_sharks['Year'].max())}",
        "fatality_rate": f"{fatal / known * 100:.1f}%" if known else "—",
    }


# Function for applying consistent, restrained formatting to an existing Plotly figure
# Input: fig (Plotly figure or None), optional figure key for country ranking
# Output: a copy of the figure with report typography and margins
def paper_figure(fig, figure_key=None):
    result = go.Figure(fig) if fig is not None else go.Figure()
    if figure_key == "fig_countries" and result.data:
        source = result.data[0]
        values = source.x
        rates = source.marker.color
        if isinstance(values, dict) and "bdata" in values:
            values = np.frombuffer(base64.b64decode(values["bdata"]), dtype=values["dtype"])
        if isinstance(rates, dict) and "bdata" in rates:
            rates = np.frombuffer(base64.b64decode(rates["bdata"]), dtype=rates["dtype"])
        labels = list(source.y)[:5]
        result = go.Figure(go.Bar(
            x=list(values)[:5], y=labels, orientation="h", marker_color=BLUE,
            customdata=list(rates)[:5] if rates is not None else None,
            hovertemplate="%{y}: %{x} reports<br>Fatal: %{customdata:.1f}%<extra></extra>"
            if rates is not None else "%{y}: %{x} reports<extra></extra>",
        ))
        result.update_layout(yaxis=dict(autorange="reversed"))
    if figure_key == "fig_activities":
        for trace in result.data:
            rates = trace.marker.color
            if isinstance(rates, dict) and "bdata" in rates:
                rates = np.frombuffer(base64.b64decode(rates["bdata"]), dtype=rates["dtype"])
            trace.customdata = list(rates)
            trace.hovertemplate = (
                "Activity: %{x}<br>Reports: %{y}<br>"
                "Fatal among known outcomes: %{customdata:.1f}%<extra></extra>"
            )
    for index, trace in enumerate(result.data):
        shade = PALETTE[index % len(PALETTE)]
        if figure_key == "fig_activities":
            shade = TEAL
        elif figure_key == "fig_forecast":
            shade = BLUE if index == 0 else RUST
        elif figure_key == "fig_dual_axis":
            shade = BLUE if index == 0 else TEAL
        if trace.type in ("bar", "scattergeo") and figure_key != "filtered_map":
            trace.marker.color = shade
        elif trace.type in ("scatter", "scattergl"):
            if figure_key != "fig_rules":
                trace.marker.color = shade
            trace.line.color = shade
            if index % 2:
                trace.line.dash = "dash"
            if trace.fill:
                trace.fillcolor = "rgba(180,88,67,0.16)"
    result.update_layout(
        template="plotly_white", title=None,
        font=dict(family="STIX Two Text, Times New Roman, serif", size=14, color="#222222"),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        margin=dict(l=60, r=25, t=25, b=55),
        legend=dict(font=dict(size=11)),
        hoverlabel=dict(font=dict(family="STIX Two Text, Times New Roman, serif")),
        coloraxis=dict(colorscale=[[0, "#dce8f1"], [0.55, BLUE], [1, RUST]]),
    )
    result.update_xaxes(showgrid=True, gridcolor="#e5e5e5", zeroline=False)
    result.update_yaxes(showgrid=False, zeroline=False)
    return result


# Function for building a numbered dashboard figure with a short interpretation
# Input: number, title, Plotly figure, caption, optional component ID and key
# Output: Dash section component
def figure_section(number, title, fig, caption, graph_id=None, figure_key=None):
    return html.Section([
        html.Div([html.Span(number, className="figure-number"), html.H2(title)], className="figure-head"),
        html.P(caption, className="figure-caption"),
        dcc.Graph(id=graph_id or f"figure-{number}", figure=paper_figure(fig, figure_key), className="graph",
                  config={"displayModeBar": False, "responsive": True}),
    ], className="figure-section")


# Function for creating a live dashboard with compact filters and eight figures
# Input: figures_dict, kpis, optional cleaned incident and geocoded DataFrames
# Output: configured Dash application
def create_dash_app(figures_dict=None, kpis=None, clean_sharks=None, geo_df=None):
    figures_dict = figures_dict or {}
    kpis = kpis or {"total_incidents": "—", "year_window": "—", "fatality_rate": "—"}
    app = dash.Dash(__name__, title=PROJECT_TITLE)
    template = """<!doctype html><html lang="en"><head>{%metas%}<title>{%title%}</title>
    {%favicon%}{%css%}<style>__PAPER_CSS__</style></head><body>{%app_entry%}
    {%config%}{%scripts%}{%renderer%}</body></html>"""
    app.index_string = template.replace("__PAPER_CSS__", PAPER_CSS)

    if clean_sharks is not None and len(clean_sharks):
        min_year = int(clean_sharks["Year"].min())
        max_year = int(clean_sharks["Year"].max())
        countries = clean_sharks["Country_clean"].value_counts().head(15).index.tolist()
        activities = sorted(clean_sharks["Activity_group"].dropna().unique().tolist())
    else:
        min_year, max_year = 1960, 2018
        countries, activities = [], []

    controls = html.Div([
        html.P("Explore the data", className="controls-title"),
        html.P("Filters update the country and coastal figures; the other figures show the full dataset.",
               className="controls-note"),
        html.Div([
            html.Div([html.Label("Years", className="control-label"),
                      dcc.RangeSlider(id="year-range-slider", min=min_year, max=max_year, step=1,
                                      value=[min_year, max_year],
                                      marks={y: str(y) for y in range(min_year, max_year + 1, 10)})]),
            html.Div([html.Label("Country", className="control-label"),
                      dcc.Dropdown(id="country-filter", options=countries, multi=True,
                                   placeholder="All countries")]),
            html.Div([html.Label("Activity", className="control-label"),
                      dcc.Dropdown(id="activity-filter", options=activities, multi=True,
                                   placeholder="All activities")]),
        ], className="controls-grid"),
    ], className="controls")

    sections = []
    for number, title, key, caption in FIGURES:
        graph_id = {"fig_countries": "live-countries-graph", "fig_map": "live-spatial-map"}.get(key)
        sections.append(figure_section(number, title, figures_dict.get(key), caption, graph_id, key))

    app.layout = html.Div([
        html.Header([
            html.H1(PROJECT_TITLE),
            html.P(" · ".join(TEAM_MEMBERS), className="authors"),
            html.P("ESILV · Pôle Léonard de Vinci", className="affiliation"),
            html.P([html.Strong("Abstract. "),
                    "Reported incidents are examined by place, activity and time, "
                    "then compared with international tourism arrivals."], className="abstract"),
            html.P([html.A("Global Shark Attack File (GSAF)", href=GSAF_URL), " · ",
                    html.A("World Bank International Tourism Arrivals (ST.INT.ARVL)",
                           href=TOURISM_URL)], className="metadata"),
        ], className="paper-header"),
        html.Div([
            html.Span([html.Strong(kpis["total_incidents"]), "reported incidents"]),
            html.Span([html.Strong(kpis["year_window"]), "analysis window"]),
            html.Span([html.Strong(kpis["fatality_rate"]), "fatal among known outcomes"]),
        ], className="summary"),
        controls,
        html.Main(sections),
        html.Footer([
            html.A("GSAF dataset", href=GSAF_URL),
            html.A("World Bank indicator", href=TOURISM_URL),
            html.P("Reported incidents and tourism arrivals do not measure individual exposure."),
        ], className="paper-footer"),
    ], className="paper")

    if clean_sharks is not None:
        cluster_colors = {
            trace.name: PALETTE[index % len(PALETTE)]
            for index, trace in enumerate(figures_dict.get("fig_map", go.Figure()).data)
        }

        @app.callback(
            Output("live-countries-graph", "figure"), Output("live-spatial-map", "figure"),
            Input("year-range-slider", "value"), Input("country-filter", "value"),
            Input("activity-filter", "value"),
            prevent_initial_call=True,
        )
        # Function for updating the two figures affected by the dashboard filters
        # Input: year range, selected countries, selected activities
        # Output: filtered country bar chart and coastal map
        def update_filtered_charts(year_range, selected_countries, selected_activities):
            filtered = clean_sharks[
                (clean_sharks["Year"] >= year_range[0]) & (clean_sharks["Year"] <= year_range[1])
            ].copy()
            if selected_countries:
                filtered = filtered[filtered["Country_clean"].isin(selected_countries)]
            if selected_activities:
                filtered = filtered[filtered["Activity_group"].isin(selected_activities)]
            if filtered.empty:
                empty = paper_figure(None)
                empty.add_annotation(text="No incidents match the filters", showarrow=False)
                return empty, empty

            country_counts = filtered["Country_clean"].value_counts().head(5).sort_values()
            countries_fig = px.bar(x=country_counts.values, y=country_counts.index,
                                   orientation="h", labels={"x": "Reports", "y": "Country"})
            countries_fig.update_traces(marker_color=BLUE)

            if geo_df is None:
                map_fig = figures_dict.get("fig_map", go.Figure())
            else:
                geo_filtered = geo_df[
                    (geo_df["Year"] >= year_range[0]) & (geo_df["Year"] <= year_range[1])
                ].copy()
                if selected_countries:
                    geo_filtered = geo_filtered[geo_filtered["Country_clean"].isin(selected_countries)]
                if selected_activities:
                    geo_filtered = geo_filtered[geo_filtered["Activity_group"].isin(selected_activities)]
                if geo_filtered.empty:
                    map_fig = go.Figure()
                    map_fig.add_annotation(text="No geocoded incidents match the filters", showarrow=False)
                else:
                    points = geo_filtered.groupby(
                        ["Country_clean", "Area_clean", "latitude", "longitude", "Cluster_Name"],
                        dropna=False,
                    ).size().reset_index(name="Reports")
                    map_fig = px.scatter_geo(
                        points, lat="latitude", lon="longitude", size="Reports", size_max=20,
                        color="Cluster_Name", hover_name="Area_clean",
                        color_discrete_map=cluster_colors, projection="natural earth",
                    )
                    map_fig.update_traces(marker_opacity=0.72)
                    map_fig.update_geos(showland=True, landcolor="#f1f1f1",
                                        showcoastlines=True, coastlinecolor="#bbbbbb")
            map_key = "filtered_map" if geo_df is not None else "fig_map"
            return paper_figure(countries_fig), paper_figure(map_fig, map_key)

    return app


# Function for finding an offline world basemap for Plotly geographic figures
# Input: local asset location, with remote fallback if absent
# Output: embedded TopoJSON data URL
def offline_world_basemap_url():
    asset = Path("projet/src/assets/world_110m.json")
    candidates = [asset, Path("..") / asset, Path("data/world_110m.json")]
    if "__file__" in globals():
        candidates.insert(0, Path(__file__).resolve().parent / "assets/world_110m.json")
    for candidate in candidates:
        if candidate.is_file():
            topojson = candidate.read_bytes()
            break
    else:
        response = requests.get("https://cdn.plot.ly/un/world_110m.json", timeout=30)
        response.raise_for_status()
        topojson = response.content
    return "data:application/json;base64," + base64.b64encode(topojson).decode("ascii") + "#"


# Function for exporting eight selected figures as a self-contained HTML report
# Input: figures dictionary, KPI dictionary, output path
# Output: written output path
def export_dashboard_html(figures_dict, kpis, output_path):
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fragments = []
    basemap_url = None
    for number, title, key, caption in FIGURES:
        source = figures_dict.get(key)
        if source is None:
            continue
        fig = paper_figure(source, key)
        config = {"displayModeBar": False, "responsive": True}
        if any(trace.type == "scattergeo" for trace in fig.data):
            if basemap_url is None:
                basemap_url = offline_world_basemap_url()
            fig.update_geos(scope="world", resolution=110)
            config["topojsonURL"] = basemap_url
        chart = fig.to_html(full_html=False, include_plotlyjs=not fragments, config=config)
        fragments.append(
            f'<section class="figure-section"><div class="figure-head">'
            f'<span class="figure-number">{number}</span><h2>{escape_html(title)}</h2></div>'
            f'<p class="figure-caption">{escape_html(caption)}</p>{chart}</section>'
        )

    summary = (
        f'<div class="summary"><span><strong>{escape_html(str(kpis["total_incidents"]))}</strong> reported incidents</span>'
        f'<span><strong>{escape_html(str(kpis["year_window"]))}</strong> analysis window</span>'
        f'<span><strong>{escape_html(str(kpis["fatality_rate"]))}</strong> fatal among known outcomes</span></div>'
    )
    document = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{PROJECT_TITLE} · Figure report</title><style>{PAPER_CSS}</style></head><body>
<div class="paper"><header class="paper-header">
<h1>{PROJECT_TITLE}</h1>
<p class="authors">{escape_html(' · '.join(TEAM_MEMBERS))}</p>
<p class="affiliation">ESILV · Pôle Léonard de Vinci</p>
<p class="abstract"><strong>Abstract. </strong>Reported incidents are examined by place, activity and time, then compared with international tourism arrivals.</p>
<p class="metadata"><a href="{GSAF_URL}">Global Shark Attack File (GSAF)</a> · <a href="{TOURISM_URL}">World Bank International Tourism Arrivals (ST.INT.ARVL)</a></p></header>
{summary}<main>{''.join(fragments)}</main>
<footer class="paper-footer">
<a href="{GSAF_URL}">GSAF dataset</a>
<a href="{TOURISM_URL}">World Bank indicator</a>
<p>Reported incidents and tourism arrivals do not measure individual exposure.</p>
</footer></div></body></html>'''
    output.write_text(document, encoding="utf-8")
    return str(output)


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    from src.data_loader import load_shark_data, load_tourism_data, clean_shark_data, clean_and_merge_tourism
    from src.indicators import (
        query_grouping_analysis, query_frequent_patterns, query_temporal_forecast,
        geocode_coastal_areas, query_spatial_clustering, query_tourism_enrichment,
    )

    base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    raw_sharks = load_shark_data(os.path.join(base_dir, "data", "attacks.csv"))
    raw_tourism = load_tourism_data(os.path.join(base_dir, "data", "tourism_arrivals.csv"))
    sharks = clean_shark_data(raw_sharks)
    merged = clean_and_merge_tourism(sharks, raw_tourism)
    q1 = query_grouping_analysis(sharks)
    q2 = query_frequent_patterns(sharks)
    q3 = query_temporal_forecast(sharks)
    geo = geocode_coastal_areas(sharks, cache_path=os.path.join(base_dir, "data", "locations_geocoded.csv"))
    q4 = query_spatial_clustering(sharks, geo, shp_path=os.path.join(base_dir, "data", "countries_shp", "ne_110m_admin_0_countries.shp"))
    bonus = query_tourism_enrichment(merged)
    figs = {
        "fig_countries": q1["fig_countries"], "fig_activities": q1["fig_activities"],
        "fig_species": q1["fig_species"], "fig_sensitivity": q2["fig_sensitivity"],
        "fig_rules": q2["fig_rules"], "fig_seasonality": q3["fig_seasonality"],
        "fig_forecast": q3["fig_forecast"], "fig_components": q3["fig_components"],
        "fig_map": q4["fig_map"], "fig_optics_map": q4["fig_optics_map"],
        "fig_comparison": bonus["fig_comparison"], "fig_dual_axis": bonus["fig_dual_axis"],
    }
    dash_app = create_dash_app(figs, compute_dashboard_kpis(sharks, bonus), sharks, q4["geo_df"])
    dash_app.run(debug=False, port=8050)
