# DE-04 Test & Performance Results

## Automated Verification (`python3 -m unittest discover -v tests`)
- **Total Tests Executed:** 3
- **Passed:** 3 / 3 (`OK` in `0.117s`)
- **Covered Scenarios:**
  1. `test_type2_scd_preserves_history_and_current_flag` — Verified historical and active (`Platinum`) customer versions, `valid_from`/`valid_to` boundaries, and exactly 50 active current customer records.
  2. `test_semantic_kpis_and_feast_materialization` — Verified reusable semantic KPI computation (`revenue`, `gross_margin_pct`, `repeat_customer_rate`) and Feast offline Parquet materialization.
  3. `test_yaml_and_json_configs_valid` — Verified syntax validity of `docker-compose.yml`, dbt warehouse/semantic configs, Feast `feature_store.yaml`, Airbyte JSON specs, and Metabase dashboard spec.

## Sample Pipeline & Feature Materialization Metrics
- **Sample Dataset Generated:** 4 stores, 30 products, 60 customer versions (50 customers + 10 Type 2 SCD updates), 200 sales rows
- **Feast Offline Store Output:** Parquet format (`49` customer feature rows, `30` product feature rows)
- **Computed Semantic KPIs:**
  - Total Revenue: `123,664.25`
  - Total Gross Margin: `51,459.61` (`41.61%`)
  - Distinct Customers: `49` (`41` repeat customers; `83.67%` repeat customer rate)
