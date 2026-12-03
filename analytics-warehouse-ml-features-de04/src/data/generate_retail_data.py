"""Generate deterministic Olist-aligned retail datasets (including customer attribute changes for Type 2 SCD)."""
import csv
from datetime import datetime, timedelta
from pathlib import Path
import random


def generate_retail_dataset(output_dir: Path, num_sales: int = 200, seed: int = 101) -> dict:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)

    categories = [
        ("electronics", 0.68),
        ("home_appliances", 0.62),
        ("sports_leisure", 0.55),
        ("health_beauty", 0.50),
        ("fashion", 0.45),
    ]
    stores = [
        {"store_id": "store_sp_01", "store_name": "Sao Paulo Flagship", "region": "Southeast", "state": "SP", "city": "Sao Paulo", "zip_code_prefix": "01000"},
        {"store_id": "store_rj_02", "store_name": "Rio Central Hub", "region": "Southeast", "state": "RJ", "city": "Rio de Janeiro", "zip_code_prefix": "20000"},
        {"store_id": "store_pr_03", "store_name": "Curitiba South", "region": "South", "state": "PR", "city": "Curitiba", "zip_code_prefix": "80000"},
        {"store_id": "store_ba_04", "store_name": "Salvador Northeast", "region": "Northeast", "state": "BA", "city": "Salvador", "zip_code_prefix": "40000"},
    ]

    products = []
    for i in range(1, 31):
        cat, cost_ratio = categories[i % len(categories)]
        list_price = round(rng.uniform(30.0, 500.0), 2)
        products.append({
            "product_id": f"prod_{i:03d}",
            "product_name": f"{cat.replace('_', ' ').title()} Item {i}",
            "category": cat,
            "category_pt": cat,
            "unit_price": list_price,
            "unit_cost": round(list_price * cost_ratio, 2),
            "avg_item_price": list_price,
            "weight_g": 500.0,
        })

    # Include two snapshots for selected customers to exercise Type 2 SCD
    customers = []
    tiers = ["Bronze", "Silver", "Gold"]
    cities = [("Sao Paulo", "SP", "01000"), ("Rio de Janeiro", "RJ", "20000"), ("Curitiba", "PR", "80000"), ("Salvador", "BA", "40000")]
    for i in range(1, 51):
        city, state, zip_prefix = cities[i % len(cities)]
        customers.append({
            "customer_id": f"cust_{i:03d}",
            "customer_name": f"Customer {i:03d}",
            "city": city,
            "state": state,
            "zip_code_prefix": zip_prefix,
            "loyalty_tier": tiers[i % 3],
            "updated_at": "2026-10-01 00:00:00",
        })
        if i <= 10:
            # Simulate customer tier upgrade & city move for SCD Type 2
            customers.append({
                "customer_id": f"cust_{i:03d}",
                "customer_name": f"Customer {i:03d}",
                "city": "Campinas" if state == "SP" else city,
                "state": state,
                "zip_code_prefix": "13000" if state == "SP" else zip_prefix,
                "loyalty_tier": "Platinum",
                "updated_at": "2026-10-20 00:00:00",
            })

    base_dt = datetime(2026, 10, 1, 9, 0, 0)
    sales = []
    for idx in range(1, num_sales + 1):
        cust_id = f"cust_{rng.randint(1, 50):03d}"
        prod = rng.choice(products)
        store = rng.choice(stores)
        qty = rng.randint(1, 4)
        sale_dt = base_dt + timedelta(hours=idx * 3)
        discount = round(rng.choice([0.0, 0.0, 0.05, 0.10]), 2)
        gross_amount = round(prod["unit_price"] * qty * (1.0 - discount), 2)
        cost_amount = round(prod["unit_cost"] * qty, 2)
        sales.append({
            "sale_id": f"sale_{idx:05d}",
            "order_id": f"ord_{(idx + 1) // 2:05d}",
            "customer_id": cust_id,
            "product_id": prod["product_id"],
            "store_id": store["store_id"],
            "order_status": "delivered",
            "sale_timestamp": sale_dt.isoformat(sep=" "),
            "sale_date": sale_dt.date().isoformat(),
            "quantity": qty,
            "unit_price": prod["unit_price"],
            "freight_value": 0.0,
            "discount_rate": discount,
            "revenue": gross_amount,
            "cost": cost_amount,
            "gross_margin": round(gross_amount - cost_amount, 2),
        })

    for fname, rows in [
        ("stores.csv", stores),
        ("products.csv", products),
        ("customers.csv", customers),
        ("sales.csv", sales),
    ]:
        with (output_dir / fname).open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)

    return {
        "stores": len(stores),
        "products": len(products),
        "customer_versions": len(customers),
        "sales": len(sales),
    }


if __name__ == "__main__":
    print(generate_retail_dataset(Path("data/raw")))
