"""Create the Superset dashboard through its REST API, so the dashboard is code, not clicks.

Running it again replaces the previous version: python superset/build_dashboard.py
"""

import json
import logging
import os

import requests

log = logging.getLogger(__name__)

URL = os.getenv("SUPERSET_URL", "http://localhost:8088")
DASHBOARD_TITLE = "Electronics store: what drives revenue"
DATABASE_NAME = "ClickHouse marts"
GPU = "computers.components.videocards"
ACCENT, GREY, TEAL, SAND = "#C2410C", "#A8B0BA", "#0F766E", "#D6B36A"

# Small SQL views on top of the marts: they only rename and reshape for the charts.
DATASETS = {
    "kpi_monthly": f"""
        SELECT d.period_start AS month, d.revenue AS revenue, d.visitors AS visitors,
               d.conversion AS conversion, c.revenue_share AS gpu_share
        FROM marts.mart_period_drivers AS d
        INNER JOIN marts.mart_category_monthly AS c
            ON c.month = d.period_start AND c.category_code = '{GPU}'
        WHERE d.period_type = 'month'""",
    "revenue_by_source": f"""
        SELECT month, if(category_code = '{GPU}', 'Video cards', 'All other categories') AS source,
               sum(revenue) AS revenue
        FROM marts.mart_category_monthly WHERE month >= '2020-10-01' GROUP BY month, source""",
    "drivers": """
        SELECT period_start, pair.1 AS driver, pair.2 AS effect
        FROM marts.mart_period_drivers
        ARRAY JOIN [('Visitors', visitors_effect), ('Conversion', conversion_effect),
                    ('Items per buyer', items_effect), ('Product mix', price_mix_effect)] AS pair
        WHERE period_type = 'month'""",
    "visitors_weekly": """
        SELECT period_start AS week, visitors FROM marts.mart_period_drivers
        WHERE period_type = 'week'""",
    "funnel": """
        SELECT category_group AS category, sum(f.viewed) AS viewed,
               sum(f.added_to_cart) / sum(f.viewed) AS view_to_cart,
               sum(f.purchased) / sum(f.added_to_cart) AS cart_to_purchase
        FROM marts.mart_funnel_monthly AS f GROUP BY category_group HAVING sum(f.viewed) > 5000""",
    "alerts": """
        SELECT event_date AS day, metric, value, baseline AS usual_level,
               change_pct / 100 AS change
        FROM marts.mart_metric_alerts WHERE is_alert""",
}


def metric(expression: str, label: str) -> dict:
    """Describe an SQL metric in the format of the Superset API."""
    return {
        "expressionType": "SQL",
        "sqlExpression": expression,
        "label": label,
        "optionName": f"metric_{label}",
    }


def kpi(column: str, number_format: str) -> dict:
    """Big number with a trend line and the change against the previous month."""
    return {
        "viz_type": "big_number",
        "x_axis": "month",
        "time_grain_sqla": "P1M",
        "metric": metric(f"max({column})", column),
        "y_axis_format": number_format,
        "compare_lag": 1,
        "compare_suffix": "vs January",
        "show_trend_line": True,
        "color_picker": {"r": 95, "g": 107, "b": 122, "a": 1},
        "rolling_type": "None",
    }


def bars(x: str, y: str, label: str, series: list[str], colors: dict, **extra: object) -> dict:
    """Bar chart over time, stacked if there are several series."""
    return {
        "viz_type": "echarts_timeseries_bar",
        "x_axis": x,
        "time_grain_sqla": None,
        "metrics": [metric(f"sum({y})", label)],
        "groupby": series,
        "row_limit": 1000,
        "stack": "Stack" if series else None,
        "show_legend": bool(series),
        "legendOrientation": "top",
        "label_colors": colors,
        "y_axis_format": "~s",
        "rich_tooltip": True,
        "truncateYAxis": False,
        "color_scheme": "supersetColors",
        **extra,
    }


# (key, title that states the conclusion, dataset, width of 12, height, parameters)
ROWS = [
    [
        ("revenue", "Revenue, February 2021", "kpi_monthly", 3, 26, kpi("revenue", ",.0f")),
        ("visitors", "Visitors, February 2021", "kpi_monthly", 3, 26, kpi("visitors", ",.0f")),
        ("conversion", "Visitors who bought", "kpi_monthly", 3, 26, kpi("conversion", ".2%")),
        ("gpu_share", "Revenue from video cards", "kpi_monthly", 3, 26, kpi("gpu_share", ".0%")),
    ],
    [
        (
            "source",
            "Video cards made all of January's growth; other categories stood still",
            "revenue_by_source",
            6,
            50,
            bars(
                "month",
                "revenue",
                "Revenue",
                ["source"],
                {"Video cards": ACCENT, "All other categories": GREY},
                x_axis_time_format="%b %Y",
            ),
        ),
        (
            "drivers",
            "January: more expensive product mix added most, then visitors and conversion",
            "drivers",
            6,
            50,
            bars(
                "period_start",
                "effect",
                "Effect on revenue",
                ["driver"],
                {
                    "Visitors": GREY,
                    "Conversion": TEAL,
                    "Items per buyer": SAND,
                    "Product mix": ACCENT,
                },
                x_axis_time_format="%b %Y",
            ),
        ),
    ],
    [
        (
            "weekly",
            "The audience fell 28% in the week of 23 November and stayed below the peak",
            "visitors_weekly",
            6,
            46,
            bars(
                "week", "visitors", "Visitors", [], {"Visitors": GREY}, x_axis_time_format="%d %b"
            ),
        ),
        (
            "alerts",
            "The drop was flagged on its first day, 23 November",
            "alerts",
            6,
            46,
            {
                "viz_type": "table",
                "query_mode": "raw",
                "all_columns": ["day", "metric", "value", "usual_level", "change"],
                "order_by_cols": ['["day", true]'],
                "row_limit": 100,
                "show_cell_bars": False,
                "table_timestamp_format": "%d %b %Y",
                "column_config": {
                    "change": {"d3NumberFormat": "+.0%"},
                    "value": {"d3NumberFormat": ",.0f"},
                    "usual_level": {"d3NumberFormat": ",.0f"},
                },
            },
        ),
    ],
    [
        (
            "funnel",
            "Most interest is lost before the cart, in every category",
            "funnel",
            6,
            40,
            {
                "viz_type": "table",
                "query_mode": "raw",
                "all_columns": ["category", "viewed", "view_to_cart", "cart_to_purchase"],
                "order_by_cols": ['["viewed", false]'],
                "row_limit": 50,
                "show_cell_bars": False,
                "column_config": {
                    "viewed": {"d3NumberFormat": ",.0f"},
                    "view_to_cart": {"d3NumberFormat": ".1%"},
                    "cart_to_purchase": {"d3NumberFormat": ".1%"},
                },
            },
        ),
    ],
]

NOTES = """**How to read this page**

* Data: REES46 electronics store, 24 Sep 2020 to 28 Feb 2021, 884 thousand events. It is a closed
  archive, not a live feed. Days are in UTC; the currency is not stated in the source.
* Revenue counts a product once per session and day. Repeated checkouts of the same basket
  (26% of purchase rows) are excluded; with them revenue would be 29% higher.
* Product mix is the change of the average item price. Prices of single products never change in
  this export, so it shows *what* people bought, not price rises.
* Changes on the tiles are relative (5.87% to 5.82% is -0.9%). February has 28 days and January
  31: the monthly revenue is 7% lower, but revenue per day is 3% higher.
* The source has no traffic channels: the page shows when and where the audience fell, not why."""


class Superset:
    """Minimal API client: log in, create, find and delete objects."""

    def __init__(self, password: str) -> None:
        """Log in and prepare the headers."""
        self.http = requests.Session()
        token = self.call(
            "post",
            "security/login",
            {
                "username": "admin",
                "password": password,
                "provider": "db",
                "refresh": True,
            },
        )["access_token"]
        self.http.headers["Authorization"] = f"Bearer {token}"
        self.http.headers["X-CSRFToken"] = self.call("get", "security/csrf_token/")["result"]
        self.http.headers["Referer"] = URL

    def call(self, method: str, path: str, body: dict | None = None) -> dict:
        """Send a request and raise an error that shows the server's explanation."""
        response = self.http.request(method, f"{URL}/api/v1/{path}", json=body, timeout=60)
        if not response.ok:
            raise RuntimeError(f"{method} {path}: {response.status_code} {response.text[:500]}")
        return response.json()

    def replace(self, kind: str, name_field: str, body: dict) -> int:
        """Delete objects with the same name, create a new one and return its id."""
        for item in self.call("get", f"{kind}/?q=(page_size:100)")["result"]:
            if item[name_field] == body[name_field]:
                self.call("delete", f"{kind}/{item['id']}")
        return self.call("post", f"{kind}/", body)["id"]


def layout(chart_ids: dict[str, int]) -> dict:
    """Place the charts on a 12-column grid, with the notes next to the funnel."""
    tree: dict = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "GRID_ID": {"type": "GRID", "id": "GRID_ID", "parents": ["ROOT_ID"], "children": []},
        "HEADER_ID": {"type": "HEADER", "id": "HEADER_ID", "meta": {"text": DASHBOARD_TITLE}},
    }
    for number, row in enumerate(ROWS):
        row_id = f"ROW-{number}"
        parents = ["ROOT_ID", "GRID_ID", row_id]
        children = []
        for key, title, _, width, height, _ in row:
            node = f"CHART-{key}"
            children.append(node)
            tree[node] = {
                "type": "CHART",
                "id": node,
                "children": [],
                "parents": parents,
                "meta": {
                    "chartId": chart_ids[key],
                    "width": width,
                    "height": height,
                    "sliceName": title,
                },
            }
        if number == len(ROWS) - 1:
            children.append("MARKDOWN-notes")
            tree["MARKDOWN-notes"] = {
                "type": "MARKDOWN",
                "id": "MARKDOWN-notes",
                "children": [],
                "parents": parents,
                "meta": {"width": 6, "height": 40, "code": NOTES},
            }
        tree[row_id] = {
            "type": "ROW",
            "id": row_id,
            "children": children,
            "parents": parents[:2],
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
        }
        tree["GRID_ID"]["children"].append(row_id)
    return tree


def main() -> None:
    """Create the connection, datasets, charts and the dashboard."""
    api = Superset(os.getenv("SUPERSET_ADMIN_PASSWORD", "local_only"))
    # Dashboards and charts go first: Superset refuses to delete a database that is in use.
    for kind in ("dashboard", "chart", "dataset"):
        names = {
            "dashboard": ("dashboard_title", {DASHBOARD_TITLE}),
            "chart": ("slice_name", {chart[1] for row in ROWS for chart in row}),
            "dataset": ("table_name", set(DATASETS)),
        }
        field, ours = names[kind]
        for item in api.call("get", f"{kind}/?q=(page_size:100)")["result"]:
            if item[field] in ours:
                api.call("delete", f"{kind}/{item['id']}")

    user = os.getenv("CLICKHOUSE_USER", "analytics")
    password = os.getenv("CLICKHOUSE_PASSWORD", "local_only")
    database = api.replace(
        "database",
        "database_name",
        {
            "database_name": DATABASE_NAME,
            "sqlalchemy_uri": f"clickhousedb://{user}:{password}@clickhouse:8123/marts",
        },
    )
    datasets = {
        name: api.call(
            "post",
            "dataset/",
            {
                "database": database,
                "schema": "marts",
                "table_name": name,
                "sql": sql,
            },
        )["id"]
        for name, sql in DATASETS.items()
    }
    dashboard = api.call(
        "post",
        "dashboard/",
        {
            "dashboard_title": DASHBOARD_TITLE,
            "slug": "store",
            "published": True,
        },
    )["id"]
    charts = {}
    for key, title, dataset, _, _, params in (chart for row in ROWS for chart in row):
        source = f"{datasets[dataset]}__table"
        charts[key] = api.call(
            "post",
            "chart/",
            {
                "slice_name": title,
                "viz_type": params["viz_type"],
                "dashboards": [dashboard],
                "datasource_id": datasets[dataset],
                "datasource_type": "table",
                "params": json.dumps(params | {"datasource": source}),
            },
        )["id"]
    colors = {k: v for row in ROWS for c in row for k, v in c[5].get("label_colors", {}).items()}
    api.call(
        "put",
        f"dashboard/{dashboard}",
        {
            "position_json": json.dumps(layout(charts)),
            "json_metadata": json.dumps({"label_colors": colors, "color_scheme": "supersetColors"}),
        },
    )
    log.info("Dashboard is ready: %s/superset/dashboard/store/", URL)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
