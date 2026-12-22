"""Print metric alerts for one day; the Airflow DAG runs it as the last step."""

import argparse
import logging
from datetime import date

from pipeline.config import get_client

log = logging.getLogger(__name__)

QUERY = """
SELECT metric, value, baseline, change_pct, z_score
FROM marts.mart_metric_alerts
WHERE event_date = {day:Date} AND is_alert
ORDER BY abs(z_score) DESC
"""


def format_alert(metric: str, value: float, baseline: float, change: float, z: float) -> str:
    """Describe one alert in a single line."""
    return f"{metric}: {value:,.4g} vs usual {baseline:,.4g} ({change:+.1f}%, z = {z:+.1f})"


def main() -> None:
    """Log the alerts of the given day."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, required=True)
    day = parser.parse_args().date
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    rows = get_client().query(QUERY, parameters={"day": day}).result_rows
    if not rows:
        log.info("%s: no alerts", day)
    for row in rows:
        log.warning("%s %s", day, format_alert(*row))


if __name__ == "__main__":
    main()
