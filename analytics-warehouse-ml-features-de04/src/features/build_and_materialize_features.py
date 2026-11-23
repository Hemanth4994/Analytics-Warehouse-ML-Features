"""Compute customer RFM & product velocity features and compute reusable semantic KPIs + Type 2 SCD locally."""
from pathlib import Path
import pandas as pd


def build_type2_scd_customers(customers_df: pd.DataFrame) -> pd.DataFrame:
    df = customers_df.copy()
    df["updated_at"] = pd.to_datetime(df["updated_at"])
    df = df.sort_values(["customer_id", "updated_at"]).reset_index(drop=True)
    df["valid_from"] = df["updated_at"]
    df["valid_to"] = df.groupby("customer_id")["updated_at"].shift(-1)
    df["is_current"] = df["valid_to"].isna()
    df["customer_sk"] = [f"csk_{i:05d}" for i in range(1, len(df) + 1)]
    return df


def compute_semantic_kpis(sales_df: pd.DataFrame) -> dict:
    total_revenue = round(float(sales_df["revenue"].sum()), 2)
    total_margin = round(float(sales_df["gross_margin"].sum()), 2)
    margin_pct = round(total_margin / total_revenue, 4) if total_revenue > 0 else 0.0
    orders_per_customer = sales_df.groupby("customer_id")["order_id"].nunique()
    distinct_customers = int(orders_per_customer.shape[0])
    repeat_customers = int((orders_per_customer >= 2).sum())
    repeat_rate = round(repeat_customers / distinct_customers, 4) if distinct_customers > 0 else 0.0
    return {
        "total_revenue": total_revenue,
        "total_gross_margin": total_margin,
        "gross_margin_pct": margin_pct,
        "distinct_customers": distinct_customers,
        "repeat_customers": repeat_customers,
        "repeat_customer_rate": repeat_rate,
    }


def build_customer_and_product_features(raw_dir: Path, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    sales = pd.read_csv(raw_dir / "sales.csv")
    customers = pd.read_csv(raw_dir / "customers.csv")
    scd_customers = build_type2_scd_customers(customers)
    current_cust = scd_customers[scd_customers["is_current"]][["customer_id", "loyalty_tier"]]

    event_ts = pd.to_datetime(sales["sale_timestamp"]).max()

    cust_feat = (
        sales.groupby("customer_id", as_index=False)
        .agg(
            order_count_30d=("order_id", "nunique"),
            total_spend_30d=("revenue", "sum"),
        )
    )
    cust_feat["avg_order_value_30d"] = (cust_feat["total_spend_30d"] / cust_feat["order_count_30d"]).round(2)
    cust_feat["is_repeat_customer"] = (cust_feat["order_count_30d"] >= 2).astype(int)
    cust_feat = cust_feat.merge(current_cust, on="customer_id", how="left").rename(
        columns={"loyalty_tier": "current_loyalty_tier"}
    )
    cust_feat["event_timestamp"] = event_ts

    prod_feat = (
        sales.groupby("product_id", as_index=False)
        .agg(
            units_sold_30d=("quantity", "sum"),
            revenue_30d=("revenue", "sum"),
            margin_30d=("gross_margin", "sum"),
        )
    )
    prod_feat["avg_margin_pct"] = (prod_feat["margin_30d"] / prod_feat["revenue_30d"]).round(4)
    prod_feat["event_timestamp"] = event_ts

    # Persist to Parquet if pyarrow is available, else CSV fallback
    try:
        cust_feat.to_parquet(out_dir / "customer_features.parquet", index=False)
        prod_feat.to_parquet(out_dir / "product_features.parquet", index=False)
        fmt = "parquet"
    except Exception:
        cust_feat.to_csv(out_dir / "customer_features.csv", index=False)
        prod_feat.to_csv(out_dir / "product_features.csv", index=False)
        fmt = "csv"

    kpis = compute_semantic_kpis(sales)
    return {
        "format": fmt,
        "customer_feature_rows": len(cust_feat),
        "product_feature_rows": len(prod_feat),
        "kpis": kpis,
    }


if __name__ == "__main__":
    print(build_customer_and_product_features(Path("data/raw"), Path("feature_repo/data")))
