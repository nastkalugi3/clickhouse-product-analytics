"""End-to-end checks on synthetic data. They DROP the raw, staging and marts databases.

To protect a loaded warehouse they run only with ALLOW_DB_RESET=1 (set in CI).
"""

import os
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from pipeline.config import ROOT, get_client
from pipeline.load import create_raw_tables, load_day, load_range, read_source
from tests.fixture import DAYS, DUPLICATED_ROWS, REPEATED_CHECKOUTS, START, write_fixture

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(os.getenv("ALLOW_DB_RESET") != "1", reason="needs ALLOW_DB_RESET=1"),
]
FIRST, LAST = START.date(), START.date() + timedelta(days=DAYS - 1)
SNAPSHOT = "SELECT count(), sum(cityHash64(*)) FROM marts.{}"
MARTS = ["fct_events", "mart_daily_kpi", "mart_period_drivers", "mart_metric_alerts"]


def dbt_build(*args: str) -> None:
    dbt = shutil.which("dbt") or str(Path(sys.executable).with_name("dbt"))
    done = subprocess.run(
        [dbt, "build", "--profiles-dir", ".", *args],
        cwd=ROOT / "dbt",
        capture_output=True,
        text=True,
    )
    assert done.returncode == 0, done.stdout


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    path = tmp_path_factory.mktemp("data") / "events.parquet"
    rows = write_fixture(path)
    client = get_client()
    for database in ("raw", "staging", "marts"):
        client.command(f"DROP DATABASE IF EXISTS {database}")
    load_range(client, FIRST, LAST, path)
    dbt_build("--full-refresh")
    return client, path, rows


def test_planted_defects_are_found(warehouse):
    client, _, rows = warehouse
    total, repeats = client.query(
        "SELECT count(), countIf(is_repeat_purchase) FROM marts.fct_events"
    ).first_row
    assert total == len(rows) - DUPLICATED_ROWS
    assert repeats == REPEATED_CHECKOUTS


def test_revenue_matches_an_independent_calculation(warehouse):
    client, _, rows = warehouse
    bought = {
        (r["user_session"], r["product_id"], r["price"])
        for r in rows
        if r["event_type"] == "purchase"
    }
    expected = sum(float(price) for *_, price in bought)
    assert float(client.command("SELECT sum(revenue) FROM marts.mart_daily_kpi")) == expected


def test_reloading_a_day_does_not_duplicate_it(warehouse):
    client, path, rows = warehouse
    load_day(client, read_source(path), date(2020, 12, 15))
    assert int(client.command("SELECT count() FROM raw.events")) == len(rows)


def test_empty_day_fails_and_keeps_the_old_data(warehouse):
    client, path, rows = warehouse
    with pytest.raises(ValueError, match="No events"):
        load_day(client, read_source(path).slice(0, 0), date(2020, 12, 15))
    assert int(client.command("SELECT count() FROM raw.events")) == len(rows)


def test_daily_run_equals_full_rebuild(warehouse):
    client, path, _ = warehouse
    expected = {mart: client.query(SNAPSHOT.format(mart)).first_row for mart in MARTS}
    # Break one day in the fact table and let the daily run repair it, as Airflow would do.
    client.command("ALTER TABLE marts.fct_events DROP PARTITION 20210115")
    assert client.query(SNAPSHOT.format("fct_events")).first_row != expected["fct_events"]
    create_raw_tables(client)
    load_day(client, read_source(path), date(2021, 1, 15))
    dbt_build("--vars", "{start_date: '2021-01-15', end_date: '2021-01-15'}")
    assert {m: client.query(SNAPSHOT.format(m)).first_row for m in MARTS} == expected
