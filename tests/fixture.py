"""Synthetic events in the format of the source file, with known defects planted in them.

The real data are not stored in the repository, so CI runs on this file.
"""

import random
from datetime import datetime, timedelta
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

START = datetime(2020, 11, 1)
DAYS = 92  # three full months: November, December, January
DUPLICATED_ROWS = 7
REPEATED_CHECKOUTS = 11
CATEGORIES = {
    1: ("computers.components.videocards", 400.0),
    2: ("electronics.telephone", 50.0),
    3: (None, 20.0),
}


def build_rows(seed: int = 42) -> list[dict]:
    """Generate visits; some continue to a cart and a purchase."""
    rng = random.Random(seed)
    rows, checkouts = [], []
    for day in range(DAYS):
        for _ in range(rng.randint(35, 45)):
            product = rng.choice(list(CATEGORIES))
            category, price = CATEGORIES[product]
            time = START + timedelta(days=day, seconds=rng.randint(0, 80_000))
            base = {
                "product_id": str(product),
                "category_id": str(100 + product),
                "category_code": category,
                "brand": rng.choice(["acme", None]),
                "price": f"{price:.2f}",
                "user_id": str(rng.randint(1, 1500)),
                "user_session": f"s{len(rows)}",
            }
            steps = ["view"] + ["cart"] * (rng.random() < 0.4)
            if len(steps) == 2 and rng.random() < 0.6:
                steps.append("purchase")
            for i, step in enumerate(steps):
                rows.append(base | {"event_type": step, "event_time": time + timedelta(minutes=i)})
            if steps[-1] == "purchase":
                checkouts.append(rows[-1])
    for row in rng.sample(checkouts, REPEATED_CHECKOUTS):
        rows.append(row | {"event_time": row["event_time"] + timedelta(minutes=5)})
    rows += [dict(row) for row in rng.sample(rows, DUPLICATED_ROWS)]
    return rows


def write_fixture(path: Path) -> list[dict]:
    """Write the events as strings, as in the source file."""
    rows = build_rows()
    text = [r | {"event_time": f"{r['event_time']:%Y-%m-%d %H:%M:%S} UTC"} for r in rows]
    pq.write_table(pa.Table.from_pylist(text), path)
    return rows
