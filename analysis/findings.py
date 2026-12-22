"""Compute every number quoted in the README and draw the figures.

Run after the marts are built: python -m analysis.findings
"""

import json
import logging

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from analysis.stats import bootstrap_change, newcombe_diff
from pipeline.config import ROOT, get_client

log = logging.getLogger(__name__)

ACCENT, GREY, DARK = "#C2410C", "#A8B0BA", "#1F2933"
GPU = "computers.components.videocards"
REPORTS = ROOT / "reports"
SOURCE_NOTE = "Source: REES46 electronics store events, Sep 2020 - Feb 2021. Days in UTC."

USER_REVENUE = """
SELECT
    user_id,
    toFloat64(sumIf(price, toYYYYMM(event_date) = 202012)) AS december,
    toFloat64(sumIf(price, toYYYYMM(event_date) = 202101)) AS january
FROM marts.fct_events
WHERE event_type = 'purchase' AND toYYYYMM(event_date) IN (202012, 202101)
    AND {condition}
GROUP BY user_id
ORDER BY user_id -- fixed order: the seeded bootstrap must give the same result every time
"""


def query(sql: str) -> pd.DataFrame:
    """Run a query and return a DataFrame."""
    return get_client().query_df(sql)


def data_quality() -> dict:
    """Measure repeated checkouts and how much they inflate revenue."""
    row = query("""
        SELECT
            countIf(event_type = 'purchase') AS purchase_rows,
            countIf(is_repeat_purchase) AS repeat_rows,
            toFloat64(sumIf(price, event_type = 'purchase')) AS revenue_naive,
            toFloat64(sumIf(price, event_type = 'purchase' AND NOT is_repeat_purchase)) AS revenue
        FROM marts.fct_events
    """).iloc[0]
    changed = query("""
        SELECT countIf(prices > 1) AS changed, count() AS products
        FROM (
            SELECT product_id, uniqExact(price) AS prices, count() AS n
            FROM marts.fct_events GROUP BY product_id HAVING n > 1
        )
    """).iloc[0]
    return {
        "purchase_rows": int(row.purchase_rows),
        "repeat_rows": int(row.repeat_rows),
        "repeat_share": row.repeat_rows / row.purchase_rows,
        "revenue": row.revenue,
        "revenue_naive": row.revenue_naive,
        "overstatement": row.revenue_naive / row.revenue - 1,
        "products_seen_twice": int(changed.products),
        "products_with_price_change": int(changed.changed),
    }


def november_drop() -> dict:
    """Describe the fall of the audience in the week of 23 November 2020."""
    weeks = query("""
        SELECT * FROM marts.mart_period_drivers
        WHERE period_type = 'week' AND period_start IN ('2020-11-16', '2020-11-23')
        ORDER BY period_start
    """)
    before, after = weeks.iloc[0], weeks.iloc[1]
    groups = query("""
        SELECT
            category_group,
            uniqExactIf(user_id, event_date < '2020-11-23') AS before,
            uniqExactIf(user_id, event_date >= '2020-11-23') AS after,
            100 * (after / before - 1) AS change_pct
        FROM marts.fct_events
        WHERE event_date BETWEEN '2020-11-16' AND '2020-11-29'
        GROUP BY category_group
        HAVING before >= 300
        ORDER BY change_pct
    """)
    alert = (
        query("""
        SELECT min(event_date) AS day FROM marts.mart_metric_alerts
        WHERE metric = 'visitors' AND is_alert AND change_pct < 0
    """)
        .iloc[0]
        .day
    )
    effects = ["visitors_effect", "conversion_effect", "items_effect", "price_mix_effect"]
    return {
        "visitors_before": int(before.visitors),
        "visitors_after": int(after.visitors),
        "visitors_change": after.visitors / before.visitors - 1,
        "revenue_change": after.revenue / before.revenue - 1,
        "revenue_change_abs": after.revenue_change,
        "effects": {name: float(after[name]) for name in effects},
        "conversion_diff_ci": newcombe_diff(
            int(after.buyers), int(after.visitors), int(before.buyers), int(before.visitors)
        ),
        "first_alert": str(pd.Timestamp(alert).date()),
        "groups": groups.to_dict("records"),
    }


def january_growth() -> dict:
    """Split January growth into video cards and everything else."""
    cats = query(f"""
        SELECT month, category_code = '{GPU}' AS is_gpu, sum(revenue) AS revenue
        FROM marts.mart_category_monthly
        WHERE month IN ('2020-12-01', '2021-01-01') GROUP BY month, is_gpu ORDER BY month, is_gpu
    """)
    rest0, gpu0, rest1, gpu1 = cats.revenue
    gpu = query(f"""
        SELECT visitors, buyers, revenue_share FROM marts.mart_category_monthly
        WHERE category_code = '{GPU}' AND month >= '2020-10-01' ORDER BY month
    """)
    december, january, february = gpu.iloc[2], gpu.iloc[3], gpu.iloc[4]
    february_total = (
        query("""
        SELECT revenue FROM marts.mart_period_drivers
        WHERE period_type = 'month' AND period_start = '2021-02-01'
    """)
        .iloc[0]
        .revenue
    )

    def change(condition: str) -> tuple[float, ...]:
        users = query(USER_REVENUE.format(condition=condition))
        return bootstrap_change(users.december.to_numpy(), users.january.to_numpy())

    clean = "NOT is_repeat_purchase"
    return {
        "total_change_ci": change(clean),
        "gpu_change_ci": change(f"{clean} AND category_code = '{GPU}'"),
        "rest_change_ci": change(f"{clean} AND category_code != '{GPU}'"),
        "rest_change_with_repeats_ci": change(f"category_code != '{GPU}'"),
        "gpu_share_of_growth": (gpu1 - gpu0) / (gpu1 + rest1 - gpu0 - rest0),
        "gpu_visitors": [int(december.visitors), int(january.visitors)],
        "gpu_conversion": [december.buyers / december.visitors, january.buyers / january.visitors],
        "gpu_conversion_diff_ci": newcombe_diff(
            int(january.buyers), int(january.visitors), int(december.buyers), int(december.visitors)
        ),
        "gpu_revenue_share": [float(x) for x in gpu.revenue_share],
        "loss_if_gpu_returns_to_december": (
            (february.revenue_share * february_total - gpu0) / february_total
        ),
    }


def funnel_and_retention() -> dict:
    """Overall funnel, purchases without a cart and repeat buying."""
    funnel = query("""
        SELECT sum(viewed) AS viewed, sum(added_to_cart) AS cart, sum(purchased) AS bought,
               sum(all_purchases) AS all_purchases, sum(purchases_without_cart) AS no_cart
        FROM marts.mart_funnel_monthly
    """).iloc[0]
    cohorts = query("""
        SELECT cohort_month, buyers, cohort_size, retention FROM marts.mart_buyer_cohorts
        WHERE months_since_first = 1 AND cohort_month >= '2020-10-01' ORDER BY cohort_month
    """)
    return {
        "view_to_cart": funnel.cart / funnel.viewed,
        "cart_to_purchase": funnel.bought / funnel.cart,
        "purchases_without_cart_share": funnel.no_cart / funnel.all_purchases,
        "next_month_retention": dict(
            zip(cohorts.cohort_month.dt.strftime("%Y-%m"), cohorts.retention, strict=True)
        ),
    }


def style(ax: plt.Axes, title: str) -> None:
    """Apply one look to all figures: conclusion as the title, no clutter."""
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color=DARK, pad=12)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=DARK, labelsize=9)
    ax.figure.text(0.01, 0.005, SOURCE_NOTE, fontsize=7.5, color="#5F6B7A")


def save(fig: plt.Figure, name: str) -> None:
    """Save a figure to reports/figures."""
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(REPORTS / "figures" / f"{name}.png", dpi=160)
    plt.close(fig)


def plot_audience() -> None:
    """Weekly visitors with the November drop highlighted."""
    data = query("""
        SELECT period_start, visitors FROM marts.mart_period_drivers
        WHERE period_type = 'week' ORDER BY period_start
    """)
    fig, ax = plt.subplots(figsize=(9, 4))
    drop = pd.Timestamp("2020-11-23")
    colors = [ACCENT if day == drop else GREY for day in data.period_start]
    ax.bar(data.period_start, data.visitors / 1000, width=5.5, color=colors)
    value = data.loc[data.period_start == drop, "visitors"].iloc[0]
    ax.annotate(
        "-28% in one week",
        (drop, value / 1000),
        (drop, 22.5),
        color=ACCENT,
        fontweight="bold",
        arrowprops={"arrowstyle": "-", "color": ACCENT},
    )
    ax.set_ylabel("Visitors per week, thousand")
    style(ax, "The audience fell by 28% in the week of 23 November and stayed below the peak")
    save(fig, "audience_weekly")


def plot_gpu_revenue() -> None:
    """Monthly revenue: video cards against the rest of the shop."""
    data = query(f"""
        SELECT month, sumIf(revenue, category_code = '{GPU}') AS gpu,
               sumIf(revenue, category_code != '{GPU}') AS rest
        FROM marts.mart_category_monthly WHERE month >= '2020-10-01' GROUP BY month ORDER BY month
    """)
    labels = data.month.dt.strftime("%b %Y")
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(labels, data.rest / 1000, color=GREY, label="All other categories", width=0.6)
    ax.bar(
        labels,
        data.gpu / 1000,
        bottom=data.rest / 1000,
        color=ACCENT,
        label="Video cards",
        width=0.6,
    )
    for i, row in data.iterrows():
        total = row.gpu + row.rest
        ax.text(
            i,
            total / 1000 + 15,
            f"{row.gpu / total:.0%} video cards",
            ha="center",
            fontsize=9,
            color=ACCENT,
        )
    ax.set_ylabel("Revenue, thousand (currency not stated)")
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    style(ax, "All of January's growth came from video cards; the rest of the shop stood still")
    save(fig, "revenue_gpu_vs_rest")


def main() -> dict:
    """Compute the findings, write them to JSON and draw the figures."""
    (REPORTS / "figures").mkdir(parents=True, exist_ok=True)
    findings = {
        "data_quality": data_quality(),
        "november_drop": november_drop(),
        "january_growth": january_growth(),
        "funnel_and_retention": funnel_and_retention(),
    }
    # The last digits of parallel float sums vary between runs; 10 decimals keep the file stable.
    findings = json.loads(
        json.dumps(findings, default=float), parse_float=lambda x: round(float(x), 10)
    )
    text = json.dumps(findings, indent=2)
    (REPORTS / "findings.json").write_text(text + "\n")
    plot_audience()
    plot_gpu_revenue()
    log.info("Findings and figures are in %s", REPORTS)
    return findings


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
