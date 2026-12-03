"""Load and conform the real Kaggle Brazilian E-Commerce (Olist) dataset into warehouse-ready raw tables."""
from pathlib import Path
from typing import Dict
import pandas as pd

STATE_TO_REGION: Dict[str, str] = {
    "SP": "Southeast",
    "RJ": "Southeast",
    "MG": "Southeast",
    "ES": "Southeast",
    "PR": "South",
    "SC": "South",
    "RS": "South",
    "BA": "Northeast",
    "PE": "Northeast",
    "CE": "Northeast",
    "RN": "Northeast",
    "PB": "Northeast",
    "MA": "Northeast",
    "PI": "Northeast",
    "SE": "Northeast",
    "AL": "Northeast",
    "DF": "Central-West",
    "GO": "Central-West",
    "MT": "Central-West",
    "MS": "Central-West",
    "AM": "North",
    "PA": "North",
    "RO": "North",
    "AC": "North",
    "TO": "North",
    "RR": "North",
    "AP": "North",
}

EXTRA_CATEGORY_TRANSLATIONS: Dict[str, str] = {
    "portateis_cozinha_e_preparadores_alimentos": "small_appliances_kitchen_food_processors",
    "pc_gamer": "pc_gamer",
}

REQUIRED_OLIST_FILES = (
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "product_category_name_translation.csv",
    "olist_sellers_dataset.csv",
)


def _assign_loyalty_tier(cumulative_orders: int) -> str:
    if cumulative_orders >= 5:
        return "Platinum"
    if cumulative_orders >= 3:
        return "Gold"
    if cumulative_orders == 2:
        return "Silver"
    return "Bronze"


def build_olist_conformed_tables(raw_dir: Path) -> Dict[str, pd.DataFrame]:
    """Read Kaggle Olist CSVs from raw_dir and return conformed DataFrames for stores, products, customers, and sales."""
    missing = [fname for fname in REQUIRED_OLIST_FILES if not (raw_dir / fname).exists()]
    if missing:
        raise FileNotFoundError(f"Missing required Kaggle Olist CSV files in {raw_dir}: {missing}")

    orders = pd.read_csv(
        raw_dir / "olist_orders_dataset.csv",
        usecols=["order_id", "customer_id", "order_status", "order_purchase_timestamp"],
    )
    items = pd.read_csv(
        raw_dir / "olist_order_items_dataset.csv",
        usecols=["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"],
    )
    olist_customers = pd.read_csv(
        raw_dir / "olist_customers_dataset.csv",
        dtype={"customer_zip_code_prefix": str},
    )
    olist_products = pd.read_csv(raw_dir / "olist_products_dataset.csv")
    translations = pd.read_csv(raw_dir / "product_category_name_translation.csv")
    sellers = pd.read_csv(
        raw_dir / "olist_sellers_dataset.csv",
        dtype={"seller_zip_code_prefix": str},
    )

    # 1. Stores (from Olist sellers + Brazilian macro-region mapping)
    stores_df = pd.DataFrame({
        "store_id": sellers["seller_id"].astype(str),
        "city": sellers["seller_city"].fillna("Unknown").astype(str).str.strip().str.title(),
        "state": sellers["seller_state"].fillna("NA").astype(str).str.strip().str.upper(),
        "zip_code_prefix": sellers["seller_zip_code_prefix"].fillna("00000").astype(str).str.strip().str.zfill(5),
    })
    stores_df["region"] = stores_df["state"].map(STATE_TO_REGION).fillna("Unknown")
    stores_df["store_name"] = (
        stores_df["city"] + " (" + stores_df["state"] + ") - " + stores_df["store_id"].str[:6]
    )
    stores_df = stores_df[["store_id", "store_name", "region", "state", "city", "zip_code_prefix"]]

    # 2. Products (Portuguese -> English category + observed avg checkout price & freight cost)
    trans_map = dict(
        zip(
            translations["product_category_name"].astype(str),
            translations["product_category_name_english"].astype(str),
        )
    )
    trans_map.update(EXTRA_CATEGORY_TRANSLATIONS)

    item_stats = (
        items.assign(gross_item_value=items["price"] + items["freight_value"])
        .groupby("product_id", as_index=False)
        .agg(
            avg_item_price=("price", "mean"),
            unit_price=("gross_item_value", "mean"),
            unit_cost=("freight_value", "mean"),
        )
    )
    products_merged = olist_products.merge(item_stats, on="product_id", how="left")
    cat_pt = products_merged["product_category_name"].fillna("uncategorized").astype(str).str.strip()
    cat_en = cat_pt.map(lambda c: "uncategorized" if c == "uncategorized" else trans_map.get(c, c))

    products_df = pd.DataFrame({
        "product_id": products_merged["product_id"].astype(str),
        "product_name": cat_en.str.replace("_", " ").str.title() + " (" + products_merged["product_id"].str[:8] + ")",
        "category": cat_en,
        "category_pt": cat_pt,
        "unit_price": products_merged["unit_price"].fillna(0.0).round(2),
        "unit_cost": products_merged["unit_cost"].fillna(0.0).round(2),
        "avg_item_price": products_merged["avg_item_price"].fillna(0.0).round(2),
        "weight_g": products_merged["product_weight_g"].fillna(0.0).round(1),
    })

    # 3. Customers SCD Type 2 timeline (grouped on real customer_unique_id across chronological checkouts)
    cust_orders = orders.merge(olist_customers, on="customer_id", how="inner")
    cust_orders["ts"] = pd.to_datetime(cust_orders["order_purchase_timestamp"])
    cust_orders["city_norm"] = cust_orders["customer_city"].fillna("Unknown").astype(str).str.strip().str.title()
    cust_orders["state_norm"] = cust_orders["customer_state"].fillna("NA").astype(str).str.strip().str.upper()
    cust_orders["zip_norm"] = (
        cust_orders["customer_zip_code_prefix"].fillna("00000").astype(str).str.strip().str.zfill(5)
    )

    # Coalesce same-second multi-seller split checkouts so updated_at is strictly unique per customer
    checkout_events = (
        cust_orders.sort_values(["customer_unique_id", "ts", "order_id"])
        .groupby(["customer_unique_id", "ts"], as_index=False)
        .agg(
            orders_at_ts=("order_id", "nunique"),
            city=("city_norm", "last"),
            state=("state_norm", "last"),
            zip_code_prefix=("zip_norm", "last"),
        )
        .sort_values(["customer_unique_id", "ts"])
        .reset_index(drop=True)
    )
    checkout_events["cum_orders"] = checkout_events.groupby("customer_unique_id")["orders_at_ts"].cumsum()
    checkout_events["loyalty_tier"] = checkout_events["cum_orders"].map(_assign_loyalty_tier)

    tracked_cols = ["city", "state", "zip_code_prefix", "loyalty_tier"]
    changed_mask = (
        checkout_events[tracked_cols] != checkout_events.groupby("customer_unique_id")[tracked_cols].shift(1)
    ).any(axis=1)
    scd_events = checkout_events[changed_mask].copy()

    customers_df = pd.DataFrame({
        "customer_id": scd_events["customer_unique_id"].astype(str),
        "customer_name": "Customer " + scd_events["customer_unique_id"].astype(str).str[:8],
        "city": scd_events["city"],
        "state": scd_events["state"],
        "zip_code_prefix": scd_events["zip_code_prefix"],
        "loyalty_tier": scd_events["loyalty_tier"],
        "updated_at": scd_events["ts"].dt.strftime("%Y-%m-%d %H:%M:%S"),
    }).reset_index(drop=True)

    # 4. Sales fact staging (1 row per line item in olist_order_items_dataset)
    # Note: Olist does not publish wholesale COGS; revenue = price + freight_value (customer checkout GMV),
    # cost = freight_value (observed fulfillment cost), gross_margin = price (net merchandise revenue after freight).
    sales_joined = (
        items.merge(orders, on="order_id", how="inner")
        .merge(olist_customers[["customer_id", "customer_unique_id"]], on="customer_id", how="inner")
    )
    sale_ts = pd.to_datetime(sales_joined["order_purchase_timestamp"])
    item_price = sales_joined["price"].astype(float)
    freight = sales_joined["freight_value"].astype(float)

    sales_df = pd.DataFrame({
        "sale_id": sales_joined["order_id"].astype(str) + "_" + sales_joined["order_item_id"].astype(str),
        "order_id": sales_joined["order_id"].astype(str),
        "customer_id": sales_joined["customer_unique_id"].astype(str),
        "product_id": sales_joined["product_id"].astype(str),
        "store_id": sales_joined["seller_id"].astype(str),
        "order_status": sales_joined["order_status"].astype(str),
        "sale_timestamp": sale_ts.dt.strftime("%Y-%m-%d %H:%M:%S"),
        "sale_date": sale_ts.dt.strftime("%Y-%m-%d"),
        "quantity": 1,
        "unit_price": item_price.round(2),
        "freight_value": freight.round(2),
        "discount_rate": 0.0,
        "revenue": (item_price + freight).round(2),
        "cost": freight.round(2),
        "gross_margin": item_price.round(2),
    })

    return {
        "stores": stores_df,
        "products": products_df,
        "customers": customers_df,
        "sales": sales_df,
    }


def load_olist_dataset(raw_dir: Path, out_dir: Path | None = None) -> dict:
    """Conform Kaggle Olist CSVs and persist stores.csv, products.csv, customers.csv, and sales.csv."""
    target_dir = out_dir or raw_dir
    target_dir.mkdir(parents=True, exist_ok=True)
    tables = build_olist_conformed_tables(raw_dir)

    for name, df in tables.items():
        df.to_csv(target_dir / f"{name}.csv", index=False)

    cust_versions = tables["customers"].groupby("customer_id").size()
    return {
        "dataset": "kaggle_olist",
        "stores": int(len(tables["stores"])),
        "products": int(len(tables["products"])),
        "distinct_customers": int(cust_versions.shape[0]),
        "customer_versions": int(len(tables["customers"])),
        "multi_version_customers": int((cust_versions >= 2).sum()),
        "max_customer_versions": int(cust_versions.max()),
        "sales": int(len(tables["sales"])),
        "distinct_orders": int(tables["sales"]["order_id"].nunique()),
    }


if __name__ == "__main__":
    print(load_olist_dataset(Path("data/raw")))
