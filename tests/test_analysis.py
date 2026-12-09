import unittest
import warnings

import numpy as np
import pandas as pd

from projet.src import data_loader, indicators


class AnalysisTests(unittest.TestCase):
    def test_missing_type_stays_unknown(self):
        raw = pd.DataFrame([{
            "Case Number": "2017.01.01", "Year": 2017, "Country": "USA",
            "Area": "Florida", "Location": "Beach", "Date": "01-Jan-2017",
            "Activity": "Swimming", "Species": "Unknown", "Fatal (Y/N)": "N",
            "Time": "12h00", "Sex": "M", "Age": "20", "Type": None,
        }])
        cleaned = data_loader.clean_shark_data(raw)
        self.assertEqual(cleaned.loc[0, "Type"], "Unknown")

    def test_fatality_rate_excludes_unknown_outcomes(self):
        reports = pd.DataFrame([
            {"Case Number": str(index), "Country_clean": "Australia",
             "Activity_group": activity, "Species_group": "Unidentified",
             "Fatal_clean": outcome}
            for index, (activity, outcome) in enumerate([
                ("Swimming", "Y"), ("Swimming", "N"),
                ("Swimming", "Unknown"), ("Surfing", "Unknown"),
            ])
        ])
        results = indicators.query_grouping_analysis(reports)
        rates = results["activity_stats"].set_index("Activity_group")["Fatality_Rate_Pct"]
        self.assertEqual(rates["Swimming"], 50.0)
        self.assertTrue(np.isnan(rates["Surfing"]))

    def test_tourism_panel_includes_zero_report_years(self):
        incidents = pd.DataFrame([
            {"Country_clean": "Australia", "Year": 1980,
             "Case Number": "old", "Fatal_clean": "N"},
            {"Country_clean": "United States", "Year": 2017,
             "Case Number": "recent", "Fatal_clean": "Y"},
        ])
        tourism = pd.DataFrame([
            {"Country Name": country, "Country Code": code,
             "Indicator Name": "Arrivals", "Indicator Code": "ST.INT.ARVL",
             "2016": 1000, "2017": 1000}
            for country, code in (("Australia", "AUS"), ("United States", "USA"))
        ])
        panel = data_loader.clean_and_merge_tourism(incidents, tourism)
        australian_years = panel.loc[panel["Country_clean"] == "Australia"]
        self.assertEqual(len(panel), 4)
        self.assertEqual(australian_years["annual_attacks"].tolist(), [0, 0])

    def test_spatial_clustering_wraps_the_dateline(self):
        locations = [("Fiji", "East", 179.0),
                     ("Fiji", "West", -179.0),
                     ("Ecuador", "Coast", 0.0)]
        reports = pd.DataFrame([
            {"Case Number": str(index), "Country_clean": country,
             "Area_clean": area, "Fatal_clean": "N",
             "Activity_group": "Surfing"}
            for index, (country, area, _) in enumerate(locations)
        ])
        geocoded = pd.DataFrame([
            {"Country_clean": country, "Area_clean": area,
             "latitude": 0.0, "longitude": longitude, "geo_precision": "area"}
            for country, area, longitude in locations
        ])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            result = indicators.query_spatial_clustering(
                reports, geocoded, n_clusters=2
            )
        clustered = result["geo_df"].set_index("Area_clean")
        self.assertEqual(clustered.loc["East", "kmeans_cluster"],
                         clustered.loc["West", "kmeans_cluster"])
        fiji_cluster = clustered.loc["East", "Cluster_Name"]
        self.assertEqual(fiji_cluster, "Australia & South-West Pacific (Fiji)")
        summary = result["cluster_summary"].set_index("Cluster_Name")
        self.assertAlmostEqual(abs(summary.loc[fiji_cluster, "Mean_Lon"]), 180, delta=2)


if __name__ == "__main__":
    unittest.main()
