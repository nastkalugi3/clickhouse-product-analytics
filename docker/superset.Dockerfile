FROM apache/superset:6.0.0

USER root
RUN . /app/.venv/bin/activate && uv pip install --no-cache clickhouse-connect==1.14.0
USER superset
