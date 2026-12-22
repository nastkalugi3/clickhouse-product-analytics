FROM apache/airflow:slim-3.4.1-python3.12

# dbt lives in its own environment: Airflow and dbt pin conflicting versions of shared packages.
COPY requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/airflow/dbt_venv \
    && /opt/airflow/dbt_venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt
