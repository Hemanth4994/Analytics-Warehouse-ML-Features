"""Automated tests for DE-04 retail data generation, Type 2 SCD, semantic KPIs, Feast features, and configs."""
import json
import tempfile
import unittest
from pathlib import Path
import pandas as pd
import yaml

from src.data.generate_retail_data import generate_retail_dataset
from src.features.build_and_materialize_features import (
    build_type2_scd_customers,
    compute_semantic_kpis,
    build_customer_and_product_features,
)

ROOT = Path(__file__).resolve().parents[1]


class TestDE04WarehouseAndFeatures(unittest.TestCase):
    def test_type2_scd_preserves_history_and_current_flag(self):
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td)
            generate_retail_dataset(raw_dir, num_sales=100, seed=42)
            customers = pd.read_csv(raw_dir / "customers.csv")
            scd = build_type2_scd_customers(customers)

            # First 10 customers have 2 versions (historical + Platinum upgrade)
            c1 = scd[scd["customer_id"] == "cust_001"].sort_values("valid_from")
            self.assertEqual(len(c1), 2)
            self.assertFalse(bool(c1.iloc[0]["is_current"]))
            self.assertTrue(bool(c1.iloc[1]["is_current"]))
            self.assertEqual(c1.iloc[1]["loyalty_tier"], "Platinum")
            self.assertEqual(int(scd["is_current"].sum()), 50)

    def test_semantic_kpis_and_feast_materialization(self):
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td) / "raw"
            out_dir = Path(td) / "feast"
            generate_retail_dataset(raw_dir, num_sales=200, seed=101)
            summary = build_customer_and_product_features(raw_dir, out_dir)

            self.assertGreater(summary["customer_feature_rows"], 0)
            self.assertGreater(summary["product_feature_rows"], 0)
            kpis = summary["kpis"]
            self.assertGreater(kpis["total_revenue"], 0)
            self.assertGreater(kpis["gross_margin_pct"], 0)
            self.assertLess(kpis["gross_margin_pct"], 1.0)
            self.assertGreaterEqual(kpis["repeat_customer_rate"], 0.0)
            self.assertLessEqual(kpis["repeat_customer_rate"], 1.0)

    def test_yaml_and_json_configs_valid(self):
        for yml_path in [
            ROOT / "docker-compose.yml",
            ROOT / "dbt_warehouse" / "dbt_project.yml",
            ROOT / "dbt_warehouse" / "profiles.yml",
            ROOT / "dbt_warehouse" / "models" / "marts" / "schema.yml",
            ROOT / "dbt_warehouse" / "models" / "semantic" / "sem_sales_metrics.yml",
            ROOT / "feature_repo" / "feature_store.yaml",
        ]:
            loaded = yaml.safe_load(yml_path.read_text(encoding="utf-8"))
            self.assertIsInstance(loaded, dict, f"Invalid YAML in {yml_path}")

        for json_path in [
            ROOT / "airbyte" / "source_olist_csv.json",
            ROOT / "airbyte" / "destination_bigquery.json",
            ROOT / "airbyte" / "connection_config.json",
            ROOT / "metabase" / "dashboard_executive_sales.json",
        ]:
            loaded = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertIsInstance(loaded, dict, f"Invalid JSON in {json_path}")


if __name__ == "__main__":
    unittest.main()
