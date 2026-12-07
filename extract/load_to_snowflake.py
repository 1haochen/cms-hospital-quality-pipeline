"""Extract CMS hospital data from the API and load it into Snowflake (raw layer).

This is the "API via Python" extraction path. It uses the same dataset
definitions as the Fivetran connector (fivetran_connector/cms_source.py) and
writes the same raw tables, so dbt works with either path.

Each run is a full refresh: every raw table is replaced with the latest CMS
snapshot (CMS republishes these datasets quarterly). Columns stay as text,
exactly as the API returns them, plus a _LOADED_AT timestamp.

Usage:
    python extract/load_to_snowflake.py                 # all tables -> Snowflake
    python extract/load_to_snowflake.py raw_hospitals   # one table  -> Snowflake
    python extract/load_to_snowflake.py --duckdb        # all tables -> local DuckDB
                                                        # (data/local.duckdb, for offline dev)
"""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

sys.path.insert(0, str(Path(__file__).parent / "fivetran_connector"))
from cms_source import DATASETS, fetch_pages, make_session  # noqa: E402

try:  # .env is optional (Airflow passes real environment variables)
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass


def snowflake_connection():
    """Key-pair authenticated connection; settings come from environment variables."""
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        private_key_file=os.path.expanduser(os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"]),
        role=os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        warehouse=os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
    )


def extract(table: str) -> pd.DataFrame:
    """Pull every page of one dataset into a DataFrame (all columns as text)."""
    rows = []
    with make_session() as session:
        for offset, page in fetch_pages(session, table):
            rows.extend(page)
            print(f"  {table}: {offset:,} rows fetched", flush=True)
    df = pd.DataFrame(rows).astype("string")
    df.columns = [c.upper() for c in df.columns]
    df["_LOADED_AT"] = datetime.now(timezone.utc).replace(tzinfo=None)
    return df


def load(conn, table: str, df: pd.DataFrame, database: str, schema: str) -> int:
    """Replace the raw table with this snapshot."""
    _, _, nrows, _ = write_pandas(
        conn, df, table_name=table.upper(), database=database, schema=schema,
        auto_create_table=True, overwrite=True,
        quote_identifiers=True,  # column names are upper-cased above; quoting handles reserved words (SAMPLE)
        use_logical_type=True,
    )
    return nrows


def load_duckdb(tables: list[str], path: Path) -> None:
    """Offline dev target: same raw tables in a local DuckDB file (schema = RAW_SCHEMA)."""
    import duckdb
    schema = os.environ.get("RAW_SCHEMA", "CMS_HOSPITAL")
    path.parent.mkdir(exist_ok=True)
    con = duckdb.connect(str(path))
    con.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    for table in tables:
        print(f"Extracting {table} ({DATASETS[table]['dataset_id']})", flush=True)
        df = extract(table)  # noqa: F841  (referenced by name in the SQL below)
        con.execute(f"CREATE OR REPLACE TABLE {schema}.{table.upper()} AS SELECT * FROM df")
        print(f"Loaded {len(df):,} rows into {path.name}:{schema}.{table.upper()}", flush=True)
    con.close()


def main(tables: list[str]) -> None:
    database = os.environ.get("RAW_DATABASE", "RAW")
    schema = os.environ.get("RAW_SCHEMA", "CMS_HOSPITAL")
    conn = snowflake_connection()
    try:
        cur = conn.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS {database}")
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {database}.{schema}")
        for table in tables:
            print(f"Extracting {table} ({DATASETS[table]['dataset_id']})", flush=True)
            df = extract(table)
            n = load(conn, table, df, database, schema)
            print(f"Loaded {n:,} rows into {database}.{schema}.{table.upper()}", flush=True)
    finally:
        conn.close()


if __name__ == "__main__":
    args = sys.argv[1:]
    use_duckdb = "--duckdb" in args
    requested = [a for a in args if a != "--duckdb"] or list(DATASETS)
    unknown = set(requested) - set(DATASETS)
    if unknown:
        raise SystemExit(f"Unknown table(s): {', '.join(unknown)}. Choose from {list(DATASETS)}")
    if use_duckdb:
        load_duckdb(requested, Path(__file__).resolve().parents[1] / "data" / "local.duckdb")
    else:
        main(requested)
