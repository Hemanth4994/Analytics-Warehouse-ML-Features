"""Compute customer RFM & product velocity features from dbt marts (or CSVs), semantic KPIs, Type 2 SCD, and Feast materialization."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import time
import duckdb
import pandas as pd

from src.data.warehouse_loader import get_postgres_connection


def build_type2_scd_customers(customers_df: pd.DataFrame) -> pd.DataFrame:
    """Build Type 2 SCD history table with valid_from, valid_to, is_current, and surrogate customer_sk."""
    df = customers_df.copy()
    df["updated_at"] = pd.to_datetime(df["updated_at"])
    df = df.sort_values(["customer_id", "updated_at"]).reset_index(drop=True)
    df["valid_from"] = df["updated_at"]
    df["valid_to"] = df.groupby("customer_id")["updated_at"].shift(-1)
    df["is_current"] = df["valid_to"].isna()
    df["customer_sk"] = [f"csk_{i:06d}" for i in range(1, len(df) + 1)]
    return df


def compute_semantic_kpis(sales_df: pd.DataFrame) -> dict:
    """Compute reusable semantic KPIs (revenue, merchandise share %, repeat customer rate) matching sem_sales_metrics.yml."""
    total_revenue = round(float(pd.to_numeric(sales_df["revenue"]).sum()), 2)
    total_cost = round(float(pd.to_numeric(sales_df["cost"]).sum()), 2)
    total_margin = round(float(pd.to_numeric(sales_df["gross_margin"]).sum()), 2)
    margin_pct = round(total_margin / total_revenue, 4) if total_revenue > 0 else 0.0
    orders_per_customer = sales_df.groupby("customer_id")["order_id"].nunique()
    distinct_customers = int(orders_per_customer.shape[0])
    repeat_customers = int((orders_per_customer >= 2).sum())
    repeat_rate = round(repeat_customers / distinct_customers, 4) if distinct_customers > 0 else 0.0
    return {
        "total_orders": int(sales_df["order_id"].nunique()),
        "total_line_items": int(len(sales_df)),
        "total_revenue": total_revenue,
        "total_cost": total_cost,
        "total_gross_margin": total_margin,
        "gross_margin_pct": margin_pct,
        "distinct_customers": distinct_customers,
        "repeat_customers": repeat_customers,
        "repeat_customer_rate": repeat_rate,
    }


def _build_features_from_frames(
    sales_df: pd.DataFrame,
    current_cust: pd.DataFrame,
    out_dir: Path,
    source_label: str,
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    sales = sales_df.copy()
    for col in ("revenue", "cost", "gross_margin", "unit_price"):
        sales[col] = pd.to_numeric(sales[col], errors="coerce").fillna(0.0).astype(float)
    sales["quantity"] = pd.to_numeric(sales["quantity"], errors="coerce").fillna(0).astype("int64")
    sales["sale_ts"] = pd.to_datetime(sales["sale_timestamp"])

    as_of_ts = sales["sale_ts"].max()
    window_start = as_of_ts - timedelta(days=30)
    sales_30d = sales[sales["sale_ts"] >= window_start]
    event_ts_utc = (
        pd.Timestamp(as_of_ts).tz_localize("UTC")
        if as_of_ts.tzinfo is None
        else pd.Timestamp(as_of_ts).tz_convert("UTC")
    )

    # Customer lifetime + trailing-30d RFM features
    cust_lifetime = (
        sales.groupby("customer_id", as_index=False)
        .agg(
            last_purchase_ts=("sale_ts", "max"),
            order_count_lifetime=("order_id", "nunique"),
            total_spend_lifetime=("revenue", "sum"),
        )
    )
    cust_lifetime["recency_days"] = (as_of_ts - cust_lifetime["last_purchase_ts"]).dt.days.astype("int64")
    cust_lifetime["avg_order_value"] = (
        cust_lifetime["total_spend_lifetime"] / cust_lifetime["order_count_lifetime"]
    ).round(2)
    cust_lifetime["is_repeat_customer"] = (cust_lifetime["order_count_lifetime"] >= 2).astype("int64")

    cust_30d = (
        sales_30d.groupby("customer_id", as_index=False)
        .agg(
            order_count_30d=("order_id", "nunique"),
            total_spend_30d=("revenue", "sum"),
        )
    )

    cust_feat = (
        cust_lifetime.merge(cust_30d, on="customer_id", how="left")
        .merge(current_cust[["customer_id", "loyalty_tier", "state"]], on="customer_id", how="left")
        .rename(columns={"loyalty_tier": "current_loyalty_tier", "state": "customer_state"})
    )
    cust_feat["order_count_30d"] = cust_feat["order_count_30d"].fillna(0).astype("int64")
    cust_feat["total_spend_30d"] = cust_feat["total_spend_30d"].fillna(0.0).astype("float32")
    cust_feat["total_spend_lifetime"] = cust_feat["total_spend_lifetime"].astype("float32")
    cust_feat["avg_order_value"] = cust_feat["avg_order_value"].astype("float32")
    cust_feat["current_loyalty_tier"] = cust_feat["current_loyalty_tier"].fillna("Bronze").astype(str)
    cust_feat["customer_state"] = cust_feat["customer_state"].fillna("NA").astype(str)
    cust_feat["event_timestamp"] = event_ts_utc
    cust_feat = cust_feat[
        [
            "customer_id",
            "recency_days",
            "order_count_30d",
            "order_count_lifetime",
            "total_spend_30d",
            "total_spend_lifetime",
            "avg_order_value",
            "is_repeat_customer",
            "current_loyalty_tier",
            "customer_state",
            "event_timestamp",
        ]
    ]

    # Product lifetime + trailing-30d velocity features
    prod_lifetime = (
        sales.groupby("product_id", as_index=False)
        .agg(
            units_sold_lifetime=("quantity", "sum"),
            revenue_lifetime=("revenue", "sum"),
            margin_lifetime=("gross_margin", "sum"),
            avg_unit_price=("unit_price", "mean"),
        )
    )
    prod_30d = (
        sales_30d.groupby("product_id", as_index=False)
        .agg(
            units_sold_30d=("quantity", "sum"),
            revenue_30d=("revenue", "sum"),
        )
    )
    prod_feat = prod_lifetime.merge(prod_30d, on="product_id", how="left")
    prod_feat["units_sold_30d"] = prod_feat["units_sold_30d"].fillna(0).astype("int64")
    prod_feat["revenue_30d"] = prod_feat["revenue_30d"].fillna(0.0).astype("float32")
    prod_feat["units_sold_lifetime"] = prod_feat["units_sold_lifetime"].astype("int64")
    prod_feat["revenue_lifetime"] = prod_feat["revenue_lifetime"].astype("float32")
    prod_feat["avg_margin_pct"] = (
        (prod_feat["margin_lifetime"] / prod_feat["revenue_lifetime"].replace(0, pd.NA))
        .fillna(0.0)
        .round(4)
        .astype("float32")
    )
    prod_feat["avg_unit_price"] = prod_feat["avg_unit_price"].round(2).astype("float32")
    prod_feat["event_timestamp"] = event_ts_utc
    prod_feat = prod_feat[
        [
            "product_id",
            "units_sold_30d",
            "units_sold_lifetime",
            "revenue_30d",
            "revenue_lifetime",
            "avg_margin_pct",
            "avg_unit_price",
            "event_timestamp",
        ]
    ]

    cust_feat.to_parquet(out_dir / "customer_features.parquet", index=False)
    prod_feat.to_parquet(out_dir / "product_features.parquet", index=False)

    kpis = compute_semantic_kpis(sales)
    return {
        "source": source_label,
        "format": "parquet",
        "as_of_timestamp": str(as_of_ts),
        "customer_feature_rows": int(len(cust_feat)),
        "product_feature_rows": int(len(prod_feat)),
        "kpis": kpis,
    }


def build_customer_and_product_features(raw_dir: Path, out_dir: Path) -> dict:
    """Build Feast offline feature Parquet tables from conformed raw CSV files."""
    sales = pd.read_csv(raw_dir / "sales.csv")
    customers = pd.read_csv(raw_dir / "customers.csv")
    scd_customers = build_type2_scd_customers(customers)
    current_cust = scd_customers[scd_customers["is_current"]][
        ["customer_id", "loyalty_tier", "state"]
    ]
    return _build_features_from_frames(sales, current_cust, out_dir, "raw_csv")


def build_features_from_warehouse(
    out_dir: Path,
    target: str = "local",
    duckdb_path: Path | None = None,
) -> dict:
    """Build Feast offline feature Parquet tables directly from dbt marts (fact_sales + dim_customer)."""
    sales_sql = """
        SELECT
            order_id,
            customer_id,
            product_id,
            sale_timestamp,
            quantity,
            unit_price,
            revenue,
            cost,
            gross_margin
        FROM analytics_marts.fact_sales
    """
    cust_sql = """
        SELECT
            customer_id,
            loyalty_tier,
            state
        FROM analytics_marts.dim_customer
        WHERE is_current
    """
    if target == "duckdb":
        db_file = duckdb_path or Path("data/warehouse/retail_warehouse.duckdb")
        with duckdb.connect(str(db_file), read_only=True) as con:
            sales = con.execute(sales_sql).fetchdf()
            current_cust = con.execute(cust_sql).fetchdf()
        return _build_features_from_frames(sales, current_cust, out_dir, "dbt_duckdb")

    if target == "local":
        with get_postgres_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(sales_sql)
                sales = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
                cur.execute(cust_sql)
                current_cust = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
        return _build_features_from_frames(sales, current_cust, out_dir, "dbt_postgres")

    raise ValueError(f"Unsupported warehouse target for feature extraction: {target}")


def apply_materialize_and_verify_feast(repo_dir: Path) -> dict:
    """Apply Feast registry, materialize offline -> online store, and verify sample offline + online retrieval."""
    import importlib.util
    from feast import FeatureStore

    spec = importlib.util.spec_from_file_location("feast_features", repo_dir / "features.py")
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)

    store = FeatureStore(repo_path=str(repo_dir))
    t0 = time.perf_counter()
    store.apply([
        module.customer,
        module.product,
        module.customer_rfm_features,
        module.product_velocity_features,
    ])
    apply_sec = round(time.perf_counter() - t0, 3)

    cust_df = pd.read_parquet(repo_dir / "data" / "customer_features.parquet")
    prod_df = pd.read_parquet(repo_dir / "data" / "product_features.parquet")

    # Materialize across full history covering both current wall-clock time and max feature event timestamp
    start_dt = datetime(2016, 1, 1, tzinfo=timezone.utc)
    max_event_ts = pd.Timestamp(cust_df["event_timestamp"].max()).to_pydatetime()
    if max_event_ts.tzinfo is None:
        max_event_ts = max_event_ts.replace(tzinfo=timezone.utc)
    end_dt = max(datetime.now(timezone.utc), max_event_ts + timedelta(days=1))
    t1 = time.perf_counter()
    store.materialize(start_date=start_dt, end_date=end_dt)
    materialize_sec = round(time.perf_counter() - t1, 3)

    repeat_cust_ids = (
        cust_df.sort_values(["order_count_lifetime", "total_spend_lifetime"], ascending=False)["customer_id"]
        .head(3)
        .tolist()
    )
    top_prod_ids = (
        prod_df.sort_values(["units_sold_lifetime", "revenue_lifetime"], ascending=False)["product_id"]
        .head(3)
        .tolist()
    )

    entity_df = pd.DataFrame({
        "customer_id": repeat_cust_ids,
        "event_timestamp": [pd.Timestamp(cust_df["event_timestamp"].max())] * len(repeat_cust_ids),
    })
    t2 = time.perf_counter()
    offline_df = store.get_historical_features(
        entity_df=entity_df,
        features=[
            "customer_rfm_features:recency_days",
            "customer_rfm_features:order_count_lifetime",
            "customer_rfm_features:total_spend_lifetime",
            "customer_rfm_features:avg_order_value",
            "customer_rfm_features:current_loyalty_tier",
        ],
    ).to_df()
    offline_sec = round(time.perf_counter() - t2, 3)

    t3 = time.perf_counter()
    online_cust = store.get_online_features(
        features=[
            "customer_rfm_features:recency_days",
            "customer_rfm_features:order_count_lifetime",
            "customer_rfm_features:total_spend_lifetime",
            "customer_rfm_features:current_loyalty_tier",
            "customer_rfm_features:customer_state",
        ],
        entity_rows=[{"customer_id": cid} for cid in repeat_cust_ids],
    ).to_dict()
    online_prod = store.get_online_features(
        features=[
            "product_velocity_features:units_sold_lifetime",
            "product_velocity_features:revenue_lifetime",
            "product_velocity_features:avg_margin_pct",
            "product_velocity_features:avg_unit_price",
        ],
        entity_rows=[{"product_id": pid} for pid in top_prod_ids],
    ).to_dict()
    online_ms = round((time.perf_counter() - t3) * 1000.0, 2)

    return {
        "apply_sec": apply_sec,
        "materialize_sec": materialize_sec,
        "offline_sec": offline_sec,
        "online_ms": online_ms,
        "offline_sample": offline_df.to_dict(orient="records"),
        "online_customer_sample": online_cust,
        "online_product_sample": online_prod,
    }


if __name__ == "__main__":
    target_env = os.getenv("DBT_TARGET", "local")
    duck_path = Path("data/warehouse/retail_warehouse.duckdb")
    if target_env == "duckdb" and duck_path.exists():
        summary = build_features_from_warehouse(Path("feature_repo/data"), target="duckdb", duckdb_path=duck_path)
    elif target_env == "local":
        try:
            summary = build_features_from_warehouse(Path("feature_repo/data"), target="local")
        except Exception:
            summary = build_customer_and_product_features(Path("data/raw"), Path("feature_repo/data"))
    else:
        summary = build_customer_and_product_features(Path("data/raw"), Path("feature_repo/data"))
    print("Feature build:", summary)
    feast_summary = apply_materialize_and_verify_feast(Path("feature_repo"))
    print("Feast verification:", feast_summary)
