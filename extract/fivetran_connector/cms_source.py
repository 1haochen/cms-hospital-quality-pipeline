"""Shared CMS Provider Data Catalog API client.

Used by both extraction paths so they pull exactly the same data:
  * connector.py          -> Fivetran Connector SDK (Fivetran-managed sync)
  * ../load_to_snowflake.py -> direct Python API -> Snowflake loader (used by Airflow)

API docs: https://data.cms.gov/provider-data/docs
Endpoint:  https://data.cms.gov/provider-data/api/1/datastore/query/<dataset-id>/0
"""
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://data.cms.gov/provider-data/api/1/datastore/query"
PAGE_SIZE = 1500  # the API's maximum rows per request

# HCAHPS has ~110 survey rows per hospital (512k rows total). We only keep the
# summary rows the project uses: overall/topic star ratings, linear scores and
# the "would recommend" / "overall rating" answer percentages.
HCAHPS_MEASURES = [
    "H_STAR_RATING",
    "H_RECMND_DY", "H_RECMND_PY", "H_RECMND_DN", "H_RECMND_LINEAR_SCORE",
    "H_HSP_RATING_9_10", "H_HSP_RATING_7_8", "H_HSP_RATING_0_6", "H_HSP_RATING_LINEAR_SCORE",
    "H_COMP_1_LINEAR_SCORE",   # nurse communication
    "H_COMP_2_LINEAR_SCORE",   # doctor communication
    "H_COMP_3_LINEAR_SCORE",   # staff responsiveness
    "H_COMP_5_LINEAR_SCORE",   # communication about medicines
    "H_COMP_6_LINEAR_SCORE",   # discharge information
    "H_CLEAN_LINEAR_SCORE",
]

# table name -> CMS dataset id, primary key, optional server-side filter
DATASETS = {
    "raw_hospitals": {
        "dataset_id": "xubh-q36u",  # Hospital General Information
        "primary_key": ["facility_id"],
        "conditions": None,
    },
    "raw_hcahps": {
        "dataset_id": "dgck-syfz",  # Patient survey (HCAHPS) - Hospital
        "primary_key": ["facility_id", "hcahps_measure_id"],
        "conditions": {"property": "hcahps_measure_id", "operator": "in", "value": HCAHPS_MEASURES},
    },
    "raw_timely_care": {
        "dataset_id": "yv7e-xc69",  # Timely and Effective Care - Hospital
        "primary_key": ["facility_id", "measure_id"],
        "conditions": None,
    },
    "raw_complications": {
        "dataset_id": "ynj2-r877",  # Complications and Deaths - Hospital
        "primary_key": ["facility_id", "measure_id"],
        "conditions": None,
    },
}


def make_session() -> requests.Session:
    """HTTP session that retries on rate limits and server errors."""
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retries))
    return session


def _params(offset: int, conditions: dict | None) -> list[tuple[str, str]]:
    params = [("limit", str(PAGE_SIZE)), ("offset", str(offset)),
              ("schema", "false"), ("keys", "true")]
    if conditions:
        params += [("conditions[0][property]", conditions["property"]),
                   ("conditions[0][operator]", conditions["operator"])]
        values = conditions["value"]
        if isinstance(values, list):
            params += [(f"conditions[0][value][{i}]", v) for i, v in enumerate(values)]
        else:
            params.append(("conditions[0][value]", values))
    return params


def fetch_pages(session: requests.Session, table: str, start_offset: int = 0, max_rows: int | None = None):
    """Yield (offset_after_page, rows) for one dataset, page by page.

    Yielding the next offset lets callers checkpoint and resume mid-dataset.
    """
    spec = DATASETS[table]
    url = f"{BASE_URL}/{spec['dataset_id']}/0"
    offset, fetched = start_offset, 0
    while True:
        response = session.get(url, params=_params(offset, spec["conditions"]), timeout=120)
        response.raise_for_status()
        rows = response.json().get("results", [])
        if max_rows is not None:
            rows = rows[: max_rows - fetched]
        if not rows:
            return
        offset += len(rows)
        fetched += len(rows)
        yield offset, rows
        if len(rows) < PAGE_SIZE or (max_rows is not None and fetched >= max_rows):
            return
        time.sleep(0.2)  # be polite to the public API
