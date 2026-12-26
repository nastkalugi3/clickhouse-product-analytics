# Why did revenue change? Product analytics on ClickHouse, dbt and Airflow

![Revenue up 88%. Is it a success?](docs/cover.png)

[![CI](https://github.com/nastkalugi3/clickhouse-product-analytics/actions/workflows/ci.yml/badge.svg)](https://github.com/nastkalugi3/clickhouse-product-analytics/actions/workflows/ci.yml)

[Русская версия](README.ru.md) · Author: Anastasia Kalugina · Code: MIT

An online electronics store lost 28% of its audience in one week, yet two months later its
revenue almost doubled. This project builds a small warehouse from 885 thousand raw events and
uses it to explain both changes and to say which of them to worry about.

![Dashboard](reports/figures/dashboard.png)

## Short answer

- **January's growth rests on one category.** Revenue rose by 88% (95% CI 75% to 103%), and video
  cards made all of it. The rest of the shop did not grow: −1% (95% CI −9% to +9%).
- **This is a risk, not a success.** Video cards give 71% of February revenue. If they fell back to
  the December level, the shop would lose 47% of its monthly revenue.
- **The November drop was about traffic, not the shop.** Visitors fell by 28% and revenue by 15%.
  The change of conversion cannot be told from zero, and every category lost 24-37% of its visitors.
- **Monitoring caught it on the first day.** On 23 November the visitors alert showed −24%.
- **A plain sum of purchases overstates revenue by 29%.** 26% of purchase rows are the same basket
  sent again in the same session.

**What I would do in the shop:** check traffic sources and tracking around 22-23 November; plan the
budget without the video card peak; find out why baskets are sent repeatedly; work on the step
from product page to cart, where only 8% of viewed products go further.

## How it works

```mermaid
flowchart LR
    P["events.parquet<br/>885k rows"] -->|"one day at a time,<br/>atomic partition swap"| R[("raw")]
    subgraph ClickHouse
        R --> S[("staging<br/>types, exact copies")] --> M[("marts<br/>facts, KPI, drivers,<br/>funnel, cohorts, alerts")]
    end
    M --> D["Superset<br/>dashboard as code"]
    M --> N["Notebook<br/>intervals, conclusions"]
    A["Airflow, daily"] -.-> R
    A -.->|"dbt build + 13 tests"| M
    A -.-> L["alerts in the log"]
```

| Mart | Question it answers |
|---|---|
| `fct_events` | Clean events; repeated checkouts are flagged, not deleted |
| `mart_daily_kpi` | How many visitors, buyers and how much revenue per day? |
| `mart_period_drivers` | Which factor moved revenue: visitors, conversion, items per buyer or product mix? |
| `mart_category_monthly` | Which category moved it? |
| `mart_funnel_monthly` | Where do people stop: view, cart or purchase? |
| `mart_buyer_cohorts` | Do buyers come back? |
| `mart_metric_alerts` | Is today unusual for this weekday? |

## Decisions worth explaining

- **Partition per day and `REPLACE PARTITION`.** A day is loaded into a side table and swapped in at
  once, so a retry never creates duplicates. The price is many partitions: fine for 158 days, but
  years of data would need months.
- **`insert_overwrite` in dbt.** A daily run rebuilds only its own day of the fact table. A test
  deletes a day, runs the daily job and checks that the result equals a full rebuild. The strategy
  is marked experimental in dbt-clickhouse, which is one more reason for that test.
- **LMDI for the drivers.** It splits a revenue change into factors with no unexplained rest, and the
  order of factors does not matter. A dbt test checks that the parts add up.
- **Alerts use medians.** A day is compared with the same weekday of the previous four weeks and
  scaled by a robust measure of noise, so one bad day does not spoil the baseline. Thresholds
  (3 sigmas and 15%) are my choice: there are no labelled incidents to tune them on. They gave
  18 alerts in 102 days, one on each of the first 11 days of the drop.

## Run it

Needs Docker, Python 3.12+ and about 4 GB of free memory.

```bash
make setup data up       # environment, dataset with a checksum, ClickHouse + Airflow + Superset
make backfill marts      # load 158 days, build and test the models
make dashboard findings  # Superset dashboard, numbers and figures of this page
make day DAY=2020-11-23  # run the Airflow DAG for the day of the drop
```

Superset: http://localhost:8088 (`admin`, the password is in `.env`). Airflow:
http://localhost:8080 (its log prints the password at the first start).

**Tests.** `make test` runs the unit tests. The integration tests drop and rebuild the databases, so
they start only with `ALLOW_DB_RESET=1` against a disposable ClickHouse, as in CI. They use
synthetic events with planted duplicates and repeated checkouts and check that all are found.

## Structure

```
pipeline/    download, daily loader, alert report
dbt/         staging and mart models, data tests
dags/        Airflow DAG: load, test the source, build the marts, report alerts
superset/    script that creates the dashboard through the API
analysis/    statistics, findings, notebook with conclusions
tests/       unit and end-to-end tests on synthetic data
reports/     findings.json and figures
```

## Limitations

- The archive is closed: Airflow replays past days, it is not a live feed.
- There are no traffic channels, so the cause of the November drop cannot be named.
- There is no order id. Treating repeated baskets as errors is an assumption; the main conclusions
  hold with them included.
- Each product has one price for the whole period, so real price changes are invisible.
- The growth of video cards coincides with their shortage in early 2021; the data cannot prove it.
- Five months of one shop: seasonality cannot be separated. Currency is not stated.
- The stack is for a laptop: Airflow runs in one container with SQLite.

## Related projects

Studied before the start, no code copied:
[reddevotion/rees46-ecommerce-dwh-pipeline](https://github.com/reddevotion/rees46-ecommerce-dwh-pipeline)
(411M events of the same family, strong orchestration) and
[XxArchiver27/streaming-analytics](https://github.com/XxArchiver27/streaming-analytics)
(the same stack with A/B tests). This project is smaller and concentrates on explaining
changes of revenue in real data.

Data: REES46 Open CDP, see [data/README.md](data/README.md). The dataset is not stored here.
