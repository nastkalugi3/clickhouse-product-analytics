from datetime import date

import numpy as np
import pytest

from analysis.stats import bootstrap_change, newcombe_diff
from pipeline.alerts import format_alert
from pipeline.load import read_source, select_day
from tests.fixture import write_fixture


def test_days_cover_the_source_without_overlap(tmp_path):
    path = tmp_path / "events.parquet"
    rows = write_fixture(path)
    events = read_source(path)
    days = {r["event_time"].date() for r in rows}
    assert sum(select_day(events, day).num_rows for day in days) == len(rows)


def test_missing_day_is_empty(tmp_path):
    path = tmp_path / "events.parquet"
    write_fixture(path)
    assert select_day(read_source(path), date(2019, 1, 1)).num_rows == 0


def test_newcombe_matches_published_example():
    # Newcombe (1998), method 10: 56/70 vs 48/80 gives 0.2000 (0.0524, 0.3339).
    assert newcombe_diff(56, 70, 48, 80) == pytest.approx((0.2, 0.0524, 0.3339), abs=1e-4)


def test_bootstrap_interval_covers_the_change_and_is_reproducible():
    rng = np.random.default_rng(0)
    before = rng.exponential(10, 2000)
    after = before * 1.5
    change, low, high = bootstrap_change(before, after, n_boot=200)
    assert change == pytest.approx(0.5)
    assert low <= change <= high
    assert bootstrap_change(before, after, n_boot=200) == (change, low, high)


def test_bootstrap_rejects_different_users():
    with pytest.raises(ValueError, match="same users"):
        bootstrap_change(np.ones(3), np.ones(4))


def test_alert_text():
    assert format_alert("visitors", 2913, 3840, -24.2, -7.0) == (
        "visitors: 2,913 vs usual 3,840 (-24.2%, z = -7.0)"
    )
