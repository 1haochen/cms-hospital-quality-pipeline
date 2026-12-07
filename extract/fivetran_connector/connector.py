"""Fivetran Connector SDK connector for CMS Hospital Care Compare data.

Syncs four CMS datasets into Snowflake as raw tables (all columns kept as text,
exactly as the API returns them; typing/cleaning happens in dbt).

Run locally (writes to a local DuckDB file, no Fivetran account needed):
    fivetran debug --configuration configuration.json
Deploy to Fivetran (needs your Fivetran API key):
    fivetran deploy --api-key <BASE64_KEY> --destination <DESTINATION_NAME> \
        --connection cms_hospital_quality --configuration configuration.json
"""
from fivetran_connector_sdk import Connector
from fivetran_connector_sdk import Logging as log
from fivetran_connector_sdk import Operations as op

from cms_source import DATASETS, fetch_pages, make_session


def schema(configuration: dict):
    """Declare tables + primary keys; Fivetran infers the (string) columns."""
    return [{"table": table, "primary_key": spec["primary_key"]} for table, spec in DATASETS.items()]


def update(configuration: dict, state: dict):
    """Full refresh of every dataset each sync (CMS publishes quarterly snapshots).

    State stores the table being synced and the next API offset, so an
    interrupted sync resumes where it stopped instead of starting over.
    """
    max_rows = int(configuration.get("max_rows_per_table") or 0) or None
    tables = list(DATASETS)
    current = state.get("table", tables[0])
    start_offset = int(state.get("offset", 0))

    with make_session() as session:
        for table in tables[tables.index(current):]:
            log.info(f"Syncing {table} from offset {start_offset}")
            total = start_offset
            for next_offset, rows in fetch_pages(session, table, start_offset, max_rows):
                for row in rows:
                    op.upsert(table=table, data=row)
                total = next_offset
                # checkpoint after every page so a failed sync can resume
                op.checkpoint({"table": table, "offset": next_offset})
            log.info(f"{table}: {total} rows")
            start_offset = 0

    # finished: next sync starts a fresh full refresh
    op.checkpoint({"table": tables[0], "offset": 0})


connector = Connector(update=update, schema=schema)

if __name__ == "__main__":
    import json
    with open("configuration.json") as f:
        connector.debug(configuration=json.load(f))
