"""Feast entity and FeatureView definitions for customer and product ML features."""
from datetime import timedelta
from feast import Entity, FeatureView, Field, FileSource
from feast.types import Float32, Int64, String

customer = Entity(name="customer_id", join_keys=["customer_id"], description="Retail customer identifier")
product = Entity(name="product_id", join_keys=["product_id"], description="Retail product identifier")

customer_features_source = FileSource(
    name="customer_features_parquet",
    path="data/customer_features.parquet",
    timestamp_field="event_timestamp",
)

product_features_source = FileSource(
    name="product_features_parquet",
    path="data/product_features.parquet",
    timestamp_field="event_timestamp",
)

customer_rfm_features = FeatureView(
    name="customer_rfm_features",
    entities=[customer],
    ttl=timedelta(days=30),
    schema=[
        Field(name="order_count_30d", dtype=Int64),
        Field(name="total_spend_30d", dtype=Float32),
        Field(name="avg_order_value_30d", dtype=Float32),
        Field(name="is_repeat_customer", dtype=Int64),
        Field(name="current_loyalty_tier", dtype=String),
    ],
    online=True,
    source=customer_features_source,
)

product_velocity_features = FeatureView(
    name="product_velocity_features",
    entities=[product],
    ttl=timedelta(days=30),
    schema=[
        Field(name="units_sold_30d", dtype=Int64),
        Field(name="revenue_30d", dtype=Float32),
        Field(name="avg_margin_pct", dtype=Float32),
    ],
    online=True,
    source=product_features_source,
)
