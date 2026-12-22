"""Daily pipeline: load one day of events, rebuild the marts, report unusual metrics."""

from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

PYTHON = "cd /opt/project && /opt/airflow/dbt_venv/bin/python"
DBT = "cd /opt/project/dbt && /opt/airflow/dbt_venv/bin/dbt"
ONE_DAY = """--vars '{start_date: "{{ ds }}", end_date: "{{ ds }}"}'"""

with DAG(
    dag_id="product_analytics_daily",
    description="raw -> dbt marts -> alerts, one day per run",
    schedule="@daily",
    start_date=datetime(2020, 9, 24),
    end_date=datetime(2021, 2, 28),
    # History is loaded with `make backfill` in one pass; replaying 158 runs adds nothing.
    catchup=False,
    # The loader uses one shared swap table, so two days must never load at the same time.
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=1)},
    tags=["product-analytics"],
):
    load_day = BashOperator(
        task_id="load_day",
        bash_command=f"{PYTHON} -m pipeline.load --start {{{{ ds }}}} --end {{{{ ds }}}}",
    )
    # Bad source data stops the run here, before it reaches the marts.
    test_source = BashOperator(task_id="test_source", bash_command=f"{DBT} test -s source:raw")
    build_marts = BashOperator(task_id="build_marts", bash_command=f"{DBT} build {ONE_DAY}")
    report_alerts = BashOperator(
        task_id="report_alerts", bash_command=f"{PYTHON} -m pipeline.alerts --date {{{{ ds }}}}"
    )

    load_day >> test_source >> build_marts >> report_alerts
