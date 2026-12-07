"""Hospital Quality pipeline: CMS API -> Snowflake -> dbt -> verify.

Runs weekly. CMS republishes Hospital Care Compare quarterly, so most weekly
runs reload the same snapshot; the run is idempotent (full refresh of raw
tables, dbt rebuilds the marts).

    load_raw_hospitals  --\
    load_raw_hcahps     ---+--> dbt_build --> verify_snowflake --> report_results
    load_raw_timely_care --|
    load_raw_complications-/

Code for the extract step and the dbt project are copied into include/ by
airflow/sync_project.sh before the image is built.
"""
import sys
from datetime import datetime, timedelta

from airflow import DAG
from airflow.providers.common.sql.operators.sql import SQLExecuteQueryOperator
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.operators.python import PythonOperator

AIRFLOW_HOME = "/usr/local/airflow"
EXTRACT_DIR = f"{AIRFLOW_HOME}/include/extract"
DBT_DIR = f"{AIRFLOW_HOME}/include/hospital_quality"
DBT_BIN = f"{AIRFLOW_HOME}/dbt_venv/bin/dbt"
RAW_TABLES = ["raw_hospitals", "raw_hcahps", "raw_timely_care", "raw_complications"]

default_args = {
    "owner": "yihao",
    "retries": 2,
    "retry_delay": timedelta(minutes=1),
}


def load_table(table: str) -> None:
    """Extract one CMS dataset from the API and replace its raw table in Snowflake."""
    sys.path.insert(0, EXTRACT_DIR)
    import load_to_snowflake  # noqa: E402  (lives in include/extract)

    load_to_snowflake.main([table])


def report_results(**context) -> None:
    """Pull the verification query result from XCom and log it."""
    result = context["ti"].xcom_pull(task_ids="verify_snowflake")  # [[table, count], ...]
    print("=" * 60)
    print("HOSPITAL QUALITY PIPELINE - ROW COUNTS")
    for table_name, row_count in result:
        print(f"  {table_name:<28} {row_count:>10,}")
    print("=" * 60)
    empty = [t for t, n in result if n == 0]
    if empty:
        raise ValueError(f"Empty tables after run: {empty}")


with DAG(
    dag_id="hospital_quality_pipeline",
    description="CMS Hospital Care Compare: API -> Snowflake -> dbt -> verify",
    schedule="@weekly",
    start_date=datetime(2026, 12, 1),
    catchup=False,
    # one run at a time: runs overwrite the same raw tables and share dbt's
    # package/target folders, so overlapping runs would race each other
    max_active_runs=1,
    default_args=default_args,
    tags=["mlds430", "cms", "snowflake", "dbt"],
) as dag:

    # 1. EXTRACT + LOAD: one task per dataset, run in parallel
    load_tasks = [
        PythonOperator(task_id=f"load_{table}", python_callable=load_table, op_kwargs={"table": table})
        for table in RAW_TABLES
    ]

    # 2. TRANSFORM + TEST: dbt build = seed + run + test, in dependency order
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=(
            f"cd {DBT_DIR} && "
            f"{DBT_BIN} deps --profiles-dir . && "
            f"{DBT_BIN} build --profiles-dir . --target dev"
        ),
    )

    # 3. VERIFY: row counts of every raw and mart table
    verify = SQLExecuteQueryOperator(
        task_id="verify_snowflake",
        conn_id="snowflake_default",
        sql="""
            select 'RAW_HOSPITALS', count(*) from RAW.CMS_HOSPITAL.RAW_HOSPITALS
            union all select 'RAW_HCAHPS', count(*) from RAW.CMS_HOSPITAL.RAW_HCAHPS
            union all select 'RAW_TIMELY_CARE', count(*) from RAW.CMS_HOSPITAL.RAW_TIMELY_CARE
            union all select 'RAW_COMPLICATIONS', count(*) from RAW.CMS_HOSPITAL.RAW_COMPLICATIONS
            union all select 'DIM_HOSPITAL', count(*) from DBT_DB.HQ_MARTS.DIM_HOSPITAL
            union all select 'DIM_MEASURE', count(*) from DBT_DB.HQ_MARTS.DIM_MEASURE
            union all select 'FCT_HOSPITAL_MEASURES', count(*) from DBT_DB.HQ_MARTS.FCT_HOSPITAL_MEASURES
            union all select 'FCT_HOSPITAL_SCORECARD', count(*) from DBT_DB.HQ_MARTS.FCT_HOSPITAL_SCORECARD
            union all select 'AGG_STATE_QUALITY', count(*) from DBT_DB.HQ_MARTS.AGG_STATE_QUALITY
        """,
    )

    # 4. REPORT: log the counts; fail the run if any table is empty
    report = PythonOperator(task_id="report_results", python_callable=report_results)

    load_tasks >> dbt_build >> verify >> report
