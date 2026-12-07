FROM astrocrpublic.azurecr.io/runtime:3.4-1

# dbt lives in its own virtualenv so its dependencies never clash with Airflow's.
RUN python -m venv dbt_venv && \
    . dbt_venv/bin/activate && \
    pip install --no-cache-dir "dbt-core~=1.10" "dbt-snowflake~=1.10" && \
    deactivate
