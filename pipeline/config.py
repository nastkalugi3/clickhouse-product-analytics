"""Settings read from environment variables, shared by the loader, tests and analysis."""

import os
from datetime import date
from pathlib import Path

import clickhouse_connect
from clickhouse_connect.driver.client import Client

ROOT = Path(__file__).resolve().parents[1]
SOURCE_FILE = Path(os.getenv("SOURCE_FILE", ROOT / "data" / "events.parquet"))

SOURCE_URL = (
    "https://huggingface.co/datasets/everyinfra/ecommerce-electronics-user-events-dataset/"
    "resolve/main/data/events.parquet"
)
SOURCE_SHA256 = "e66e7f9f275e4183d7890fd304f05b6dd966a2119d80afcd096e140cdb5a1e95"

FIRST_DAY = date(2020, 9, 24)
LAST_DAY = date(2021, 2, 28)


def get_client() -> Client:
    """Open an HTTP connection to ClickHouse."""
    return clickhouse_connect.get_client(
        host=os.getenv("CLICKHOUSE_HOST", "localhost"),
        port=int(os.getenv("CLICKHOUSE_PORT", "8123")),
        username=os.getenv("CLICKHOUSE_USER", "analytics"),
        password=os.getenv("CLICKHOUSE_PASSWORD", "local_only"),
    )
