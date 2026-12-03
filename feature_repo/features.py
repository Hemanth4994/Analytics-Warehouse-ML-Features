"""Feast entity and FeatureView definitions for customer and product ML features."""
from datetime import timedelta
from feast import Entity, FeatureView, Field, FileSource, ValueType
from feast.types import Float32, Int64, String

customer = Entity(
    name="customer_id",
    join_keys=["customer_id"],
    value_type=ValueType.STRING,
    description="Persistent customer identifier (Olist customer_unique_id)",
)
product = Entity(
    name="product_id",
    join_keys=["product_id"],
    value_type=ValueType.STRING,
    description="Retail product identifier",
)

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

# ttl=timedelta(days=0) disables age-based eviction so historical Olist 2016-2018 snapshots serve cleanly online
customer_rfm_features = FeatureView(
    name="customer_rfm_features",
    entities=[customer],
    ttl=timedelta(days=0),
    schema=[
        Field(name="recency_days", dtype=Int64),
        Field(name="order_count_30d", dtype=Int64),
        Field(name="order_count_lifetime", dtype=Int64),
        Field(name="total_spend_30d", dtype=Float32),
        Field(name="total_spend_lifetime", dtype=Float32),
        Field(name="avg_order_value", dtype=Float32),
        Field(name="is_repeat_customer", dtype=Int64),
        Field(name="current_loyalty_tier", dtype=String),
        Field(name="customer_state", dtype=String),
    ],
    online=True,
    source=customer_features_source,
)

product_velocity_features = FeatureView(
    name="product_velocity_features",
    entities=[product],
    ttl=timedelta(days=0),
    schema=[
        Field(name="units_sold_30d", dtype=Int64),
        Field(name="units_sold_lifetime", dtype=Int64),
        Field(name="revenue_30d", dtype=Float32),
        Field(name="revenue_lifetime", dtype=Float32),
        Field(name="avg_margin_pct", dtype=Float32),
        Field(name="avg_unit_price", dtype=Float32),
    ],
    online=True,
    source=product_features_source,
)
