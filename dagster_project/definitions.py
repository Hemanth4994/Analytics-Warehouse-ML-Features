"""Dagster Definitions wiring assets and daily production schedule."""
from dagster import Definitions, ScheduleDefinition, AssetSelection
from dagster_project.assets import raw_retail_tables, dbt_star_schema, feast_ml_features

daily_retail_platform_schedule = ScheduleDefinition(
    name="daily_retail_warehouse_and_feast",
    target=AssetSelection.all(),
    cron_schedule="0 3 * * *",
)

defs = Definitions(
    assets=[raw_retail_tables, dbt_star_schema, feast_ml_features],
    schedules=[daily_retail_platform_schedule],
)
