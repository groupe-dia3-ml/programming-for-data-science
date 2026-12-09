"""Draw presentation figures from the executed notebook output."""

import base64
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "projet/slides/assets/generated"
KEYS = [
    "countries", "activities", "species", "sensitivity", "rules", "seasonality",
    "forecast", "components", "map", "optics", "comparison", "dual_axis",
]
DARK = "#222222"
BLUE, RUST, TEAL = "#315b8a", "#b45843", "#2f7c74"
PALETTE = (BLUE, RUST, TEAL, "#7a5a91", "#ad8336", "#5c8651")
plt.rcParams.update({
    "font.family": "STIX Two Text", "font.size": 12,
    "axes.edgecolor": DARK, "axes.labelcolor": DARK,
    "xtick.color": DARK, "ytick.color": DARK,
    "text.color": DARK, "figure.facecolor": "white", "axes.facecolor": "white",
    "savefig.facecolor": "white", "axes.spines.top": False, "axes.spines.right": False,
})


def values(item):
    """Decode the compact numeric arrays saved in Plotly notebook outputs."""
    if isinstance(item, dict) and "bdata" in item:
        return np.frombuffer(base64.b64decode(item["bdata"]), dtype=np.dtype(item["dtype"]))
    return np.asarray(item)


def save(name, fig):
    OUTPUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUTPUT / name, dpi=190, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)


def simple_axis(ax, xlabel=None):
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    ax.grid(axis="x", color="#e0e0e0", linewidth=0.6)
    ax.set_axisbelow(True)
    if xlabel:
        ax.set_xlabel(xlabel)


def horizontal_bars(labels, counts, name, xlabel, limit=5, decimals=0, color=BLUE):
    labels, counts = list(labels)[:limit], list(counts)[:limit]
    fig, ax = plt.subplots(figsize=(7.1, 3.65))
    y = np.arange(len(labels))
    ax.barh(y, counts, color=color, height=0.57)
    ax.set_yticks(y, labels)
    ax.invert_yaxis()
    ax.set_xlim(0, max(counts) * 1.16)
    for i, count in enumerate(counts):
        ax.text(count + max(counts) * 0.02, i, f"{count:,.{decimals}f}",
                va="center", fontsize=11)
    simple_axis(ax, xlabel)
    save(name, fig)


def draw_annual(forecast):
    trace = forecast["data"][0]
    years = np.array([int(str(date)[:4]) for date in trace["x"]])
    counts = values(trace["y"])
    fig, ax = plt.subplots(figsize=(7.1, 3.65))
    ax.plot(years, counts, color=BLUE, linewidth=1.7)
    ax.set(xlim=(1960, 2017), ylim=(0, max(counts) * 1.08),
           xlabel="Year", ylabel="Reported incidents")
    ax.grid(axis="y", color="#e0e0e0", linewidth=0.6)
    ax.spines["left"].set_visible(False)
    save("annual_reports.png", fig)


def draw_rules(rules):
    trace = rules["data"][0]
    support = values(trace["x"]) * 100
    confidence = values(trace["y"]) * 100
    index = next(i for i, pair in enumerate(trace["customdata"])
                 if pair == ["Country_clean_Other_Country, Type_Unprovoked", "Fatal_clean_Y"])
    highlighted = (support[index], confidence[index])
    lift = values(trace["marker"]["color"])[index]
    fig, ax = plt.subplots(figsize=(7.1, 3.65))
    ax.scatter(support, confidence, s=6, c=BLUE, alpha=0.24, linewidths=0)
    ax.scatter([highlighted[0]], [highlighted[1]], s=85,
               facecolors="none", edgecolors=RUST,
               linewidths=1.3, zorder=3)
    ax.annotate(f"lift {lift:.2f}", highlighted, xytext=(6, 48),
                arrowprops=dict(arrowstyle="-", color=RUST, lw=0.8), fontsize=11)
    ax.set_xscale("log")
    ax.set_xticks([3, 5, 10, 20, 50], ["3", "5", "10", "20", "50"])
    ax.set(xlim=(3, 55), ylim=(0, 102), xlabel="Support (%)", ylabel="Confidence (%)")
    ax.grid(color="#e6e6e6", linewidth=0.5)
    save("apriori_rules.png", fig)


def draw_seasonality(seasonality):
    fig, ax = plt.subplots(figsize=(7.1, 3.65))
    for i, trace in enumerate(seasonality["data"]):
        ax.plot(range(1, 13), values(trace["y"]), color=BLUE if i == 0 else RUST,
                linestyle="-" if i == 0 else "--", linewidth=2,
                label="United States" if i == 0 else "Australia + South Africa")
    ax.set_xticks([1, 3, 5, 7, 9, 11], ["Jan", "Mar", "May", "Jul", "Sep", "Nov"])
    ax.set(xlim=(1, 12), ylim=(0, 18), ylabel="Share of reports (%)")
    ax.grid(axis="y", color="#e0e0e0", linewidth=0.6)
    ax.legend(frameon=False, loc="upper center", ncol=2, fontsize=10)
    save("seasonality.png", fig)


def draw_forecast(forecast):
    observed, prediction, upper, lower = forecast["data"][:4]
    observed_years = np.array([int(str(date)[:4]) for date in observed["x"]])
    forecast_years = np.array([int(str(date)[:4]) for date in prediction["x"]])
    recent = observed_years >= 1995
    future = forecast_years >= 2018
    fig, ax = plt.subplots(figsize=(7.1, 3.65))
    ax.plot(observed_years[recent], values(observed["y"])[recent], color=BLUE,
            linewidth=1.3, label="Observed")
    ax.plot(forecast_years[future], values(prediction["y"])[future], color=RUST,
            linestyle="--", linewidth=2, label="Forecast")
    ax.fill_between(forecast_years[future], values(lower["y"])[future],
                    values(upper["y"])[future], color=RUST, alpha=0.16,
                    label="95% interval")
    ax.set(xlim=(1995, 2022), ylim=(0, 190), xlabel="Year", ylabel="Annual reports")
    ax.grid(axis="y", color="#e0e0e0", linewidth=0.6)
    ax.legend(frameon=False, loc="upper left", ncol=3, fontsize=10)
    save("forecast.png", fig)


def coastline(topology, ax):
    scale = topology["transform"]["scale"]
    origin = topology["transform"]["translate"]
    arcs = []
    for arc in topology["arcs"]:
        coordinates = np.cumsum(np.asarray(arc, dtype=float), axis=0)
        coordinates[:, 0] = coordinates[:, 0] * scale[0] + origin[0]
        coordinates[:, 1] = coordinates[:, 1] * scale[1] + origin[1]
        arcs.append(coordinates)
    geometry = topology["objects"]["coastlines"]["geometries"][0]
    for line in geometry["arcs"]:
        parts = [arcs[index] if index >= 0 else arcs[~index][::-1] for index in line]
        coordinates = np.concatenate(parts)
        ax.plot(coordinates[:, 0], coordinates[:, 1], color="#c7c7c7", lw=0.45)


def draw_map(map_figure):
    fig, ax = plt.subplots(figsize=(8.6, 3.9))
    topology = json.loads((ROOT / "projet/src/assets/world_110m.json").read_text())
    coastline(topology, ax)
    for i, trace in enumerate(map_figure["data"]):
        lon, lat = values(trace["lon"]), values(trace["lat"])
        size = np.sqrt(np.maximum(values(trace["marker"]["size"]), 1)) * 9 + 6
        ax.scatter(lon, lat, s=size, color=PALETTE[i % len(PALETTE)], alpha=0.78,
                   edgecolors="white", linewidths=0.35)
    ax.set(xlim=(-180, 180), ylim=(-60, 75))
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    save("coastal_clusters.png", fig)


def draw_tourism(comparison):
    trace = comparison["data"][1]
    rates = dict(zip(trace["x"], values(trace["y"])))
    labels = ["New Caledonia", "Australia", "South Africa", "United States"]
    horizontal_bars(labels, [rates[label] for label in labels], "tourism_rates.png",
                    "Reports per 1 million international arrivals", limit=4,
                    decimals=2, color=TEAL)


def draw_activity_outcomes(activities):
    trace = activities["data"][0]
    counts = dict(zip(trace["x"], values(trace["y"])))
    rates = dict(zip(trace["x"], values(trace["marker"]["color"])))
    labels = sorted((name for name in rates if name != "Other"),
                    key=lambda name: rates[name], reverse=True)
    fig, ax = plt.subplots(figsize=(7.1, 3.65))
    positions = np.arange(len(labels))
    for position, name in zip(positions, labels):
        rate = rates[name]
        ax.hlines(position, 0, rate, color="#c8d6e0", linewidth=1)
        ax.scatter(rate, position, s=68,
                   color=RUST if name == "Swimming" else BLUE, zorder=3)
        ax.text(rate + 0.6, position, f"{rate:.2f}%", va="center", fontsize=10)
    ax.set_yticks(positions, [f"{name} (n={counts[name]:,})" for name in labels])
    ax.invert_yaxis()
    ax.set_xlim(0, 27)
    simple_axis(ax, "Fatality among known outcomes (%)")
    save("activity_outcomes.png", fig)


def main():
    notebook = json.loads((ROOT / "rendu/notebook.ipynb").read_text())
    outputs = [
        output["data"]["application/vnd.plotly.v1+json"]
        for cell in notebook["cells"] for output in cell.get("outputs", [])
        if "application/vnd.plotly.v1+json" in output.get("data", {})
    ]
    if len(outputs) != len(KEYS):
        raise ValueError(f"Expected {len(KEYS)} saved Plotly figures, found {len(outputs)}")
    figures = dict(zip(KEYS, outputs))
    draw_annual(figures["forecast"])
    horizontal_bars(figures["countries"]["data"][0]["y"],
                    values(figures["countries"]["data"][0]["x"]),
                    "country_counts.png", "Reported incidents")
    horizontal_bars(figures["activities"]["data"][0]["x"],
                    values(figures["activities"]["data"][0]["y"]),
                    "activity_counts.png", "Reported incidents", color=TEAL)
    draw_rules(figures["rules"])
    draw_seasonality(figures["seasonality"])
    draw_forecast(figures["forecast"])
    draw_map(figures["map"])
    draw_tourism(figures["comparison"])
    draw_activity_outcomes(figures["activities"])
    print(f"Wrote nine figures to {OUTPUT}")


if __name__ == "__main__":
    main()
