import unittest

import pandas as pd
import plotly.express as px

from projet.src.dashboard import compute_dashboard_kpis, create_dash_app, paper_figure


class DashboardTests(unittest.TestCase):
    def test_summary_and_activity_hover_use_known_outcomes(self):
        reports = pd.DataFrame({
            "Year": [2010, 2010],
            "Fatal_clean": ["Y", "Unknown"],
        })
        self.assertEqual(compute_dashboard_kpis(reports, {})["fatality_rate"], "100.0%")

        activities = pd.DataFrame({
            "Activity_group": ["Surfing"],
            "Total_Attacks": [2],
            "Fatality_Rate_Pct": [100.0],
        })
        figure = px.bar(activities, x="Activity_group", y="Total_Attacks",
                        color="Fatality_Rate_Pct")
        styled = paper_figure(figure, "fig_activities")
        self.assertEqual(float(styled.data[0].customdata[0]), 100.0)
        self.assertIn("%{customdata", styled.data[0].hovertemplate)

    def test_filtered_map_keeps_cluster_colors(self):
        reports = pd.DataFrame({
            "Year": [2010, 2010],
            "Country_clean": ["Fiji", "Tonga"],
            "Activity_group": ["Surfing", "Surfing"],
            "Fatal_clean": ["Y", "N"],
        })
        locations = pd.DataFrame({
            "Year": [2010, 2010],
            "Country_clean": ["Fiji", "Tonga"],
            "Area_clean": ["East", "West"],
            "latitude": [0.0, 0.0],
            "longitude": [179.0, -179.0],
            "Activity_group": ["Surfing", "Surfing"],
            "Cluster_Name": ["Pacific", "Dateline"],
        })
        original_map = px.scatter_geo(locations, lat="latitude", lon="longitude",
                                      color="Cluster_Name")
        app = create_dash_app(
            {"fig_map": original_map}, compute_dashboard_kpis(reports, {}),
            reports, locations,
        )
        callback = next(info["callback"] for key, info in app.callback_map.items()
                        if "live-spatial-map.figure" in key)
        _, filtered_map = callback.__wrapped__([2010, 2010], [], [])
        self.assertEqual({trace.name for trace in filtered_map.data},
                         {"Pacific", "Dateline"})
        colors = {trace.name: trace.marker.color for trace in filtered_map.data}
        initial_map = paper_figure(original_map, "fig_map")
        self.assertEqual(colors,
                         {trace.name: trace.marker.color for trace in initial_map.data})
        _, tongan_map = callback.__wrapped__([2010, 2010], ["Tonga"], [])
        self.assertEqual(tongan_map.data[0].marker.color, colors["Dateline"])


if __name__ == "__main__":
    unittest.main()
