"""Execute dbt snapshot (multi-pass SCD2 replay), dbt run, and dbt test programmatically."""
import os
from pathlib import Path
import time
from typing import Dict, Any
from dbt.cli.main import dbtRunner
import duckdb

from src.data.warehouse_loader import get_postgres_connection


def _run_dbt(runner: dbtRunner, args: list[str]) -> float:
    t0 = time.perf_counter()
    res = runner.invoke(args)
    elapsed = round(time.perf_counter() - t0, 3)
    if not res.success:
        exc_info = f"\nException: {res.exception}" if res.exception else ""
        raise RuntimeError(f"dbt command failed: dbt {' '.join(args)}{exc_info}")
    return elapsed


def _prepare_snapshot_passes(target: str, duckdb_path: Path | None) -> int:
    if target == "local":
        with get_postgres_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("CREATE SCHEMA IF NOT EXISTS snapshots;")
                cur.execute("DROP TABLE IF EXISTS snapshots.snap_customers CASCADE;")
                cur.execute(
                    "SELECT COALESCE(MAX(cnt), 1) FROM "
                    "(SELECT COUNT(*) AS cnt FROM raw_retail.customers GROUP BY customer_id) t;"
                )
                max_passes = int(cur.fetchone()[0])
            conn.commit()
        return max_passes

    if target == "duckdb":
        assert duckdb_path is not None
        with duckdb.connect(str(duckdb_path)) as con:
            con.execute("CREATE SCHEMA IF NOT EXISTS snapshots;")
            con.execute("DROP TABLE IF EXISTS snapshots.snap_customers;")
            max_passes = int(
                con.execute(
                    "SELECT COALESCE(MAX(cnt), 1) FROM "
                    "(SELECT COUNT(*) AS cnt FROM raw_retail.customers GROUP BY customer_id) t;"
                ).fetchone()[0]
            )
        return max_passes

    return 1


def _collect_warehouse_stats(target: str, duckdb_path: Path | None) -> Dict[str, Any]:
    queries = {
        "snap_customers": "SELECT COUNT(*) FROM snapshots.snap_customers",
        "dim_customer": "SELECT COUNT(*) FROM analytics_marts.dim_customer",
        "dim_customer_current": "SELECT COUNT(*) FROM analytics_marts.dim_customer WHERE is_current",
        "dim_customer_historical": "SELECT COUNT(*) FROM analytics_marts.dim_customer WHERE NOT is_current",
        "dim_product": "SELECT COUNT(*) FROM analytics_marts.dim_product",
        "dim_store": "SELECT COUNT(*) FROM analytics_marts.dim_store",
        "dim_date": "SELECT COUNT(*) FROM analytics_marts.dim_date",
        "fact_sales": "SELECT COUNT(*) FROM analytics_marts.fact_sales",
    }
    stats: Dict[str, Any] = {}
    if target == "local":
        with get_postgres_connection() as conn:
            with conn.cursor() as cur:
                for key, sql in queries.items():
                    cur.execute(sql)
                    stats[key] = int(cur.fetchone()[0])
    elif target == "duckdb" and duckdb_path is not None:
        with duckdb.connect(str(duckdb_path)) as con:
            for key, sql in queries.items():
                stats[key] = int(con.execute(sql).fetchone()[0])
    return stats


def run_dbt_pipeline(
    dbt_dir: Path,
    target: str = "local",
    duckdb_path: Path | None = None,
) -> Dict[str, Any]:
    """Run full dbt snapshot SCD2 replay, dbt run, and dbt test against target warehouse."""
    if target == "duckdb" and duckdb_path is not None:
        os.environ["DUCKDB_PATH"] = str(duckdb_path.resolve())
    os.environ["DBT_TARGET"] = target

    max_passes = _prepare_snapshot_passes(target, duckdb_path)
    runner = dbtRunner()
    common_flags = [
        "--project-dir",
        str(dbt_dir.resolve()),
        "--profiles-dir",
        str(dbt_dir.resolve()),
        "--target",
        target,
    ]

    snap_total_sec = 0.0
    for p in range(1, max_passes + 1):
        snap_total_sec += _run_dbt(
            runner,
            ["snapshot", *common_flags, "--vars", f"{{scd_pass: {p}}}"],
        )

    run_sec = _run_dbt(runner, ["run", *common_flags])
    test_sec = _run_dbt(runner, ["test", *common_flags])

    stats = _collect_warehouse_stats(target, duckdb_path)
    return {
        "target": target,
        "snapshot_passes": max_passes,
        "snapshot_sec": round(snap_total_sec, 3),
        "run_sec": run_sec,
        "test_sec": test_sec,
        "row_counts": stats,
    }


if __name__ == "__main__":
    target_env = os.getenv("DBT_TARGET", "local")
    duck_path = Path("data/warehouse/retail_warehouse.duckdb") if target_env == "duckdb" else None
    print(run_dbt_pipeline(Path("dbt_warehouse"), target=target_env, duckdb_path=duck_path))
