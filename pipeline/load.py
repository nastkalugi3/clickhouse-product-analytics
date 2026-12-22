"""Load raw events into ClickHouse one day at a time.

Each day is written to a side table and swapped in with REPLACE PARTITION. The swap is atomic,
so a retry or a re-run never leaves duplicates or a half-loaded day.
"""

import argparse
import logging
from datetime import date, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
from clickhouse_connect.driver.client import Client

from pipeline.config import FIRST_DAY, LAST_DAY, SOURCE_FILE, get_client

log = logging.getLogger(__name__)

RAW_COLUMNS = """
    event_time DateTime('UTC'),
    event_type LowCardinality(String),
    product_id UInt64,
    category_id UInt64,
    category_code LowCardinality(Nullable(String)),
    brand LowCardinality(Nullable(String)),
    price Decimal(12, 2),
    user_id UInt64,
    user_session Nullable(String),
    loaded_at DateTime('UTC') DEFAULT now()
"""
# A partition per day is what makes the atomic daily swap possible. 158 days is far below the
# ~1000 partitions where ClickHouse starts to suffer; for years of data, use months.
RAW_ENGINE = "ENGINE = MergeTree PARTITION BY toYYYYMMDD(event_time) ORDER BY (user_id, event_time)"


def create_raw_tables(client: Client) -> None:
    """Create the raw database and tables if they do not exist."""
    client.command("CREATE DATABASE IF NOT EXISTS raw")
    for table in ("events", "events_swap"):
        client.command(f"CREATE TABLE IF NOT EXISTS raw.{table} ({RAW_COLUMNS}) {RAW_ENGINE}")


def read_source(path: Path = SOURCE_FILE) -> pa.Table:
    """Read the source file (all columns are strings) and cast it to the raw types."""
    table = pq.read_table(path)
    text_time = pc.replace_substring(table["event_time"], " UTC", "")
    columns = {
        "event_time": pc.strptime(text_time, format="%Y-%m-%d %H:%M:%S", unit="s"),
        "event_type": table["event_type"],
        "price": table["price"].cast(pa.decimal128(12, 2)),
    }
    for name in ("product_id", "category_id", "user_id"):
        columns[name] = table[name].cast(pa.uint64())
    for name in ("category_code", "brand", "user_session"):
        columns[name] = table[name]
    return pa.table(columns)


def select_day(events: pa.Table, day: date) -> pa.Table:
    """Return the events of one UTC day."""
    start = pa.scalar(day, pa.date32()).cast(pa.timestamp("s"))
    end = pa.scalar(day + timedelta(days=1), pa.date32()).cast(pa.timestamp("s"))
    mask = pc.and_(
        pc.greater_equal(events["event_time"], start), pc.less(events["event_time"], end)
    )
    return events.filter(mask)


def load_day(client: Client, events: pa.Table, day: date) -> int:
    """Replace one day in raw.events and return the number of loaded rows."""
    rows = select_day(events, day)
    if rows.num_rows == 0:
        # An empty day is a broken export, not a quiet day: keep the old partition and fail loudly.
        raise ValueError(f"No events for {day}")
    partition = f"{day:%Y%m%d}"
    client.command("TRUNCATE TABLE raw.events_swap")
    client.insert_arrow("raw.events_swap", rows)
    client.command(f"ALTER TABLE raw.events REPLACE PARTITION {partition} FROM raw.events_swap")
    client.command("TRUNCATE TABLE raw.events_swap")
    log.info("Loaded %s: %s rows", day, rows.num_rows)
    return rows.num_rows


def load_range(client: Client, start: date, end: date, path: Path = SOURCE_FILE) -> int:
    """Load every day from start to end inclusive."""
    create_raw_tables(client)
    events = read_source(path)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    return sum(load_day(client, events, day) for day in days)


def main() -> None:
    """Command-line entry point used by Make and Airflow."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", type=date.fromisoformat, default=FIRST_DAY)
    parser.add_argument("--end", type=date.fromisoformat, default=LAST_DAY)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    log.info("Total rows: %s", load_range(get_client(), args.start, args.end))


if __name__ == "__main__":
    main()
