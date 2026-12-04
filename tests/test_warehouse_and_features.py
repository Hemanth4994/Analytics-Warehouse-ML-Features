"""Automated tests for DE-04 retail/Olist ingestion, Type 2 SCD point-in-time joins, semantic KPIs, Feast, and SQL."""
import csv
import json
import tempfile
import unittest
from pathlib import Path
import duckdb
import pandas as pd
import yaml

from src.data.generate_retail_data import generate_retail_dataset
from src.data.load_olist_data import load_olist_dataset
from src.data.warehouse_loader import load_raw_tables_to_duckdb
from src.features.build_and_materialize_features import (
    build_type2_scd_customers,
    compute_semantic_kpis,
    build_customer_and_product_features,
    build_features_from_warehouse,
)

ROOT = Path(__file__).resolve().parents[1]


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _create_mini_olist_fixture(raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    _write_csv(
        raw_dir / "olist_sellers_dataset.csv",
        [
            {"seller_id": "sel_sp_1", "seller_zip_code_prefix": "01310", "seller_city": "sao paulo", "seller_state": "SP"},
            {"seller_id": "sel_pr_1", "seller_zip_code_prefix": "80010", "seller_city": "curitiba", "seller_state": "PR"},
        ],
    )
    _write_csv(
        raw_dir / "product_category_name_translation.csv",
        [
            {"product_category_name": "informatica_acessorios", "product_category_name_english": "computers_accessories"},
        ],
    )
    _write_csv(
        raw_dir / "olist_products_dataset.csv",
        [
            {"product_id": "prod_1", "product_category_name": "informatica_acessorios", "product_weight_g": 450},
            {"product_id": "prod_2", "product_category_name": "pc_gamer", "product_weight_g": 1200},
            {"product_id": "prod_3", "product_category_name": "", "product_weight_g": 300},
        ],
    )
    # Two customers:
    # - uniq_1 places 2 orders at T1 (same-second split checkout in Sao Paulo) and 1 order at T2 (moved to Campinas -> SCD2!)
    # - uniq_2 places 1 order at T1 in Curitiba
    _write_csv(
        raw_dir / "olist_customers_dataset.csv",
        [
            {"customer_id": "ord_cust_1a", "customer_unique_id": "uniq_1", "customer_zip_code_prefix": "01001", "customer_city": "sao paulo", "customer_state": "SP"},
            {"customer_id": "ord_cust_1b", "customer_unique_id": "uniq_1", "customer_zip_code_prefix": "01001", "customer_city": "sao paulo", "customer_state": "SP"},
            {"customer_id": "ord_cust_1c", "customer_unique_id": "uniq_1", "customer_zip_code_prefix": "13010", "customer_city": "campinas", "customer_state": "SP"},
            {"customer_id": "ord_cust_2a", "customer_unique_id": "uniq_2", "customer_zip_code_prefix": "80020", "customer_city": "curitiba", "customer_state": "PR"},
        ],
    )
    _write_csv(
        raw_dir / "olist_orders_dataset.csv",
        [
            {"order_id": "ord_1a", "customer_id": "ord_cust_1a", "order_status": "delivered", "order_purchase_timestamp": "2018-01-10 10:00:00"},
            {"order_id": "ord_1b", "customer_id": "ord_cust_1b", "order_status": "delivered", "order_purchase_timestamp": "2018-01-10 10:00:00"},
            {"order_id": "ord_1c", "customer_id": "ord_cust_1c", "order_status": "delivered", "order_purchase_timestamp": "2018-03-15 14:30:00"},
            {"order_id": "ord_2a", "customer_id": "ord_cust_2a", "order_status": "delivered", "order_purchase_timestamp": "2018-02-01 09:00:00"},
        ],
    )
    _write_csv(
        raw_dir / "olist_order_items_dataset.csv",
        [
            {"order_id": "ord_1a", "order_item_id": 1, "product_id": "prod_1", "seller_id": "sel_sp_1", "price": 100.0, "freight_value": 20.0},
            {"order_id": "ord_1b", "order_item_id": 1, "product_id": "prod_2", "seller_id": "sel_pr_1", "price": 200.0, "freight_value": 30.0},
            {"order_id": "ord_1c", "order_item_id": 1, "product_id": "prod_3", "seller_id": "sel_sp_1", "price": 50.0, "freight_value": 10.0},
            {"order_id": "ord_2a", "order_item_id": 1, "product_id": "prod_1", "seller_id": "sel_pr_1", "price": 100.0, "freight_value": 15.0},
        ],
    )


class TestDE04WarehouseAndFeatures(unittest.TestCase):
    def test_type2_scd_preserves_history_and_current_flag(self):
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td)
            generate_retail_dataset(raw_dir, num_sales=100, seed=42)
            customers = pd.read_csv(raw_dir / "customers.csv")
            scd = build_type2_scd_customers(customers)

            c1 = scd[scd["customer_id"] == "cust_001"].sort_values("valid_from")
            self.assertEqual(len(c1), 2)
            self.assertFalse(bool(c1.iloc[0]["is_current"]))
            self.assertTrue(bool(c1.iloc[1]["is_current"]))
            self.assertEqual(c1.iloc[1]["loyalty_tier"], "Platinum")
            self.assertEqual(int(scd["is_current"].sum()), 50)

    def test_semantic_kpis_and_feature_parquet(self):
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td) / "raw"
            out_dir = Path(td) / "feast"
            generate_retail_dataset(raw_dir, num_sales=200, seed=101)
            summary = build_customer_and_product_features(raw_dir, out_dir)

            self.assertGreater(summary["customer_feature_rows"], 0)
            self.assertGreater(summary["product_feature_rows"], 0)
            self.assertTrue((out_dir / "customer_features.parquet").exists())
            self.assertTrue((out_dir / "product_features.parquet").exists())
            kpis = summary["kpis"]
            self.assertGreater(kpis["total_revenue"], 0)
            self.assertGreater(kpis["gross_margin_pct"], 0)
            self.assertLess(kpis["gross_margin_pct"], 1.0)
            self.assertGreaterEqual(kpis["repeat_customer_rate"], 0.0)
            self.assertLessEqual(kpis["repeat_customer_rate"], 1.0)

    def test_olist_loader_conforms_tables_and_scd2_history(self):
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td)
            _create_mini_olist_fixture(raw_dir)
            stats = load_olist_dataset(raw_dir)

            self.assertEqual(stats["stores"], 2)
            self.assertEqual(stats["products"], 3)
            self.assertEqual(stats["distinct_customers"], 2)
            self.assertEqual(stats["customer_versions"], 3)
            self.assertEqual(stats["multi_version_customers"], 1)
            self.assertEqual(stats["sales"], 4)

            stores = pd.read_csv(raw_dir / "stores.csv").set_index("store_id")
            self.assertEqual(stores.loc["sel_sp_1", "region"], "Southeast")
            self.assertEqual(stores.loc["sel_pr_1", "region"], "South")

            prods = pd.read_csv(raw_dir / "products.csv").set_index("product_id")
            self.assertEqual(prods.loc["prod_1", "category"], "computers_accessories")
            self.assertEqual(prods.loc["prod_2", "category"], "pc_gamer")
            self.assertEqual(prods.loc["prod_3", "category"], "uncategorized")

            # Verify merchandise value (item price total) and freight accounting
            sales = pd.read_csv(raw_dir / "sales.csv")
            self.assertAlmostEqual(float(sales["revenue"].sum()), 525.0, places=2)
            self.assertAlmostEqual(float(sales["cost"].sum()), 75.0, places=2)
            self.assertAlmostEqual(float(sales["gross_margin"].sum()), 450.0, places=2)

            # Verify same-second checkout coalescing yields strictly increasing SCD timestamps
            cust = pd.read_csv(raw_dir / "customers.csv")
            u1 = cust[cust["customer_id"] == "uniq_1"].sort_values("updated_at")
            self.assertEqual(len(u1), 2)
            self.assertEqual(u1.iloc[0]["city"], "Sao Paulo")
            self.assertEqual(u1.iloc[0]["loyalty_tier"], "Silver")
            self.assertEqual(u1.iloc[1]["city"], "Campinas")
            self.assertEqual(u1.iloc[1]["loyalty_tier"], "Gold")
            self.assertLess(u1.iloc[0]["updated_at"], u1.iloc[1]["updated_at"])

    def test_scd2_point_in_time_join_and_metabase_sql_execution(self):
        with tempfile.TemporaryDirectory() as td:
            raw_dir = Path(td) / "raw"
            db_path = Path(td) / "warehouse.duckdb"
            _create_mini_olist_fixture(raw_dir)
            load_olist_dataset(raw_dir)
            load_raw_tables_to_duckdb(raw_dir, db_path)

            customers_df = pd.read_csv(raw_dir / "customers.csv")
            scd_df = build_type2_scd_customers(customers_df)

            with duckdb.connect(str(db_path)) as con:
                con.register("scd_df", scd_df)
                con.execute("CREATE TABLE analytics_marts.dim_customer AS SELECT * FROM scd_df;")
                con.execute(
                    "CREATE TABLE analytics_marts.dim_product AS SELECT * FROM raw_retail.products;"
                )
                con.execute(
                    "CREATE TABLE analytics_marts.dim_store AS SELECT * FROM raw_retail.stores;"
                )
                con.execute(
                    """
                    CREATE TABLE analytics_marts.fact_sales AS
                    SELECT
                        s.*,
                        c.customer_sk
                    FROM raw_retail.sales s
                    LEFT JOIN analytics_marts.dim_customer c
                        ON s.customer_id = c.customer_id
                        AND CAST(s.sale_timestamp AS TIMESTAMP) >= c.valid_from
                        AND (CAST(s.sale_timestamp AS TIMESTAMP) < c.valid_to OR c.valid_to IS NULL);
                    """
                )

                # Verify point-in-time attribution: ord_1a_1 & ord_1b_1 map to Sao Paulo (is_current=False),
                # while ord_1c_1 maps to Campinas (is_current=True)
                pit = con.execute(
                    """
                    SELECT f.sale_id, c.city, c.loyalty_tier, c.is_current
                    FROM analytics_marts.fact_sales f
                    JOIN analytics_marts.dim_customer c ON f.customer_sk = c.customer_sk
                    ORDER BY f.sale_id;
                    """
                ).fetchdf().set_index("sale_id")
                self.assertEqual(len(pit), 4)
                self.assertEqual(pit.loc["ord_1a_1", "city"], "Sao Paulo")
                self.assertFalse(bool(pit.loc["ord_1a_1", "is_current"]))
                self.assertEqual(pit.loc["ord_1b_1", "city"], "Sao Paulo")
                self.assertFalse(bool(pit.loc["ord_1b_1", "is_current"]))
                self.assertEqual(pit.loc["ord_1c_1", "city"], "Campinas")
                self.assertTrue(bool(pit.loc["ord_1c_1", "is_current"]))

                # Verify both Metabase SQL queries run cleanly on analytics_marts
                kpi_sql = (ROOT / "metabase" / "queries" / "executive_kpis.sql").read_text(encoding="utf-8")
                kpi_row = con.execute(kpi_sql).fetchone()
                self.assertEqual(int(kpi_row[0]), 4)
                self.assertEqual(int(kpi_row[1]), 4)
                self.assertAlmostEqual(float(kpi_row[2]), 525.0, places=2)
                self.assertAlmostEqual(float(kpi_row[5]), 85.71, places=2)
                self.assertAlmostEqual(float(kpi_row[6]), 50.0, places=2)

                cat_sql = (ROOT / "metabase" / "queries" / "revenue_by_category_and_region.sql").read_text(encoding="utf-8")
                cat_rows = con.execute(cat_sql).fetchall()
                self.assertGreater(len(cat_rows), 0)

            # Verify Feast feature builder reads directly from analytics_marts.fact_sales & dim_customer
            wh_out_dir = Path(td) / "feast_from_wh"
            wh_summary = build_features_from_warehouse(wh_out_dir, target="duckdb", duckdb_path=db_path)
            self.assertEqual(wh_summary["source"], "dbt_duckdb")
            self.assertEqual(wh_summary["customer_feature_rows"], 2)
            self.assertEqual(wh_summary["product_feature_rows"], 3)
            cust_wh = pd.read_parquet(wh_out_dir / "customer_features.parquet").set_index("customer_id")
            self.assertEqual(int(cust_wh.loc["uniq_1", "order_count_lifetime"]), 3)
            self.assertEqual(cust_wh.loc["uniq_1", "current_loyalty_tier"], "Gold")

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
