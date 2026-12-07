# US Hospital Quality Pipeline

**MLDS 430 Data Warehousing final project. An end-to-end ELT pipeline built on CMS Hospital Care Compare data.**

> **Question:** Do hospitals with higher CMS star ratings also have better patient
> experience, faster emergency care and lower death rates?

```mermaid
flowchart LR
    A[CMS Provider Data<br/>Catalog API<br/>4 datasets] -->|Python extract<br/>or Fivetran Connector SDK| B[(Snowflake<br/>RAW.CMS_HOSPITAL)]
    B -->|dbt staging views| C[(DBT_DB.HQ_STAGING)]
    C -->|dbt mart tables| D[(DBT_DB.HQ_MARTS)]
    D --> E[Streamlit app]
    F[Airflow DAG<br/>weekly] -.orchestrates.-> A
    F -.-> C
    F -.verifies.-> D
```

| Layer | Tool | What it does |
|---|---|---|
| Extract | Python + CMS API (also packaged as a **Fivetran Connector SDK** connector) | Pages through 4 CMS datasets (≈334k rows) |
| Load | Snowflake (`write_pandas`, key-pair auth) | Raw, untouched text tables in `RAW.CMS_HOSPITAL` |
| Transform | dbt (11 models + 1 seed, 46 tests) | Staging views → intermediate → dimensional marts |
| Visualize | Streamlit + Plotly | Filters, KPI row, box/strip plots, state map, ownership and Chicago comparisons, hospital lookup |
| Orchestrate (extra credit) | Airflow (Astro CLI) | Weekly DAG: parallel loads → `dbt build` → Snowflake row-count check |

---

## Data

Four datasets from the [CMS Provider Data Catalog](https://data.cms.gov/provider-data/) (Hospital Care Compare), pulled from its free public API (`https://data.cms.gov/provider-data/api/1/datastore/query/<dataset-id>/0`). CMS refreshes them quarterly. They all join on `facility_id` (the hospital's CMS Certification Number).

| Raw table | CMS dataset | Rows | Grain |
|---|---|---|---|
| `RAW_HOSPITALS` | [Hospital General Information](https://data.cms.gov/provider-data/dataset/xubh-q36u) | 5,435 | hospital |
| `RAW_HCAHPS` | [Patient survey (HCAHPS)](https://data.cms.gov/provider-data/dataset/dgck-syfz), 15 summary measures | 71,805 | hospital × survey measure |
| `RAW_TIMELY_CARE` | [Timely and Effective Care](https://data.cms.gov/provider-data/dataset/yv7e-xc69) | 161,313 | hospital × measure |
| `RAW_COMPLICATIONS` | [Complications and Deaths](https://data.cms.gov/provider-data/dataset/ynj2-r877) | 95,740 | hospital × measure |

HCAHPS has about 110 answer rows per hospital (512k rows). The extractor filters it server-side to the 15 summary measures the project uses: star rating, "would recommend", overall rating and topic linear scores.

## Key findings (acute-care hospitals, from `snowflake/02_verify.sql`)

| Star rating tier | Hospitals | Would definitely recommend | Median ER time | Hospital-wide death rate |
|---|---|---|---|---|
| High (4–5 ★) | 1,067 | **73.1%** | 172 min | **3.55%** |
| Middle (3 ★) | 842 | 67.7% | 174 min | 3.91% |
| Low (1–2 ★) | 745 | **62.0%** | 174 min | **4.28%** |

* **Patient experience tracks the star rating closely.** Among 1-star hospitals, a median of 57% of patients would definitely recommend the hospital. Among 5-star hospitals the median is 78%.
* **Death rates are lower at higher-rated hospitals**: 3.55% vs 4.28% hospital-wide mortality.
* **ER wait time barely changes with the rating.** The median is 172–174 minutes in every tier, so star ratings say little about ER speed.
* **Ownership:** non-profit hospitals average 3.32★, for-profit 2.81★ and state/local government 2.86★.
* **Chicago:** Chicago-metro hospitals average more stars than the rest of Illinois (3.2 vs 2.8), but fewer of their patients would definitely recommend them.

## Screenshots

**Streamlit app**, star rating vs outcomes: patient experience rises with stars, ER time stays flat.
![App overview](docs/screenshots/01_app_overview.png)

| | |
|---|---|
| ![Explore any outcome](docs/screenshots/02_app_explore_outcome.png) Explore any outcome (hover for hospital names) | ![State map](docs/screenshots/03_app_state_map.png) Quality by state |
| ![Ownership and Chicago](docs/screenshots/04_app_ownership_chicago.png) Ownership + Chicago vs Illinois vs US | ![Hospital lookup](docs/screenshots/05_app_hospital_lookup.png) Hospital lookup |
| ![Chicago filter](docs/screenshots/06_app_chicago_filter.png) Chicago-metro filter: KPIs compared with the US | ![dbt build](docs/screenshots/11_dbt_build.png) `dbt build` on Snowflake: 57/57 pass |

**dbt lineage** (`dbt docs serve`): raw sources → staging → intermediate → marts, plus the seed and singular tests.
![dbt lineage](docs/screenshots/10_dbt_lineage.png)

**Airflow**: successful run of `hospital_quality_pipeline` (≈3 min). Four parallel loads → `dbt build` → Snowflake verification.
![Airflow graph](docs/screenshots/07_airflow_graph.png)

| | |
|---|---|
| ![Task instances](docs/screenshots/08_airflow_task_instances.png) Task instances and durations | ![Report log](docs/screenshots/09_airflow_report_log.png) `report_results` log: row counts pulled from XCom |

**Snowflake**: raw and mart tables, plus the verification queries.

| | |
|---|---|
| ![Snowsight catalog](docs/screenshots/13_snowflake_catalog.png) | ![Verify queries](docs/screenshots/12_snowflake_verify.png) Results of `snowflake/02_verify.sql` (run with the Python connector) |

---

## Repository layout

```
.
├── extract/
│   ├── fivetran_connector/       # Fivetran Connector SDK connector
│   │   ├── cms_source.py         #   shared CMS API client (datasets, paging, filters)
│   │   ├── connector.py          #   schema() + update() with per-page checkpoints
│   │   ├── configuration.json
│   │   └── requirements.txt
│   └── load_to_snowflake.py      # API -> Snowflake loader (used by Airflow); --duckdb for offline dev
├── snowflake/
│   ├── 01_setup.sql              # key-pair auth, warehouse, databases
│   └── 02_verify.sql             # row counts + headline query
├── dbt/hospital_quality/         # dbt project
│   ├── models/staging/           #   4 stg_ views + sources.yml
│   ├── models/intermediate/      #   int_measures_unioned
│   ├── models/marts/             #   dim_hospital, dim_measure, fct_hospital_measures,
│   │                             #   fct_hospital_scorecard, agg_state_quality
│   ├── seeds/measure_catalog.csv #   curated measure metadata (category, direction)
│   ├── macros/                   #   cleaning helpers, cross-db date parsing, schema naming
│   ├── tests/                    #   2 singular tests
│   ├── analyses/                 #   star rating vs outcomes query
│   └── profiles.yml              #   env-var based (Snowflake `dev`, DuckDB `local`)
├── streamlit_app/app.py          # the dashboard
├── airflow/                      # Astro project
│   ├── dags/hospital_quality_pipeline.py
│   ├── Dockerfile                #   Astro runtime + dbt in its own venv
│   └── sync_project.sh           #   copies extract/ + dbt project into include/
├── docs/                         # architecture notes, video script, screenshots
├── .env.example
└── requirements.txt
```

## dbt models

| Model | Type | Grain | Purpose |
|---|---|---|---|
| `stg_cms__hospitals` | view | hospital | rename, `"Not Available"` → NULL, star rating → int, ownership grouped into 4 buckets, Chicago-metro flag |
| `stg_cms__hcahps` | view | hospital × measure | casts %, linear scores and stars to numbers; one `score` column |
| `stg_cms__timely_care` | view | hospital × measure | numeric score + ER-volume category |
| `stg_cms__complications` | view | hospital × measure | score, CI bounds, CMS "better/worse than national" normalised |
| `int_measures_unioned` | view | hospital × measure | the three measure sources stacked into one long table |
| `dim_hospital` | table | hospital | attributes, star rating and tier, patient-survey stars |
| `dim_measure` | table | measure | category, unit, `higher_is_better` from the seed |
| `fct_hospital_measures` | table | hospital × measure | score vs national avg/median, direction-adjusted percentile, Better/Worse flag |
| `fct_hospital_scorecard` | table | hospital | key measures pivoted wide. **Feeds the app.** |
| `agg_state_quality` | table | state | state averages for the map |

**Tests (46):** `unique` and `not_null` on every key, `relationships` from the facts to the dims, `accepted_values` (star ratings 1–5, ownership groups, comparison labels), `dbt_utils.unique_combination_of_columns` on composite keys, `dbt_utils.accepted_range` on percentages and percentiles, plus singular tests:
the scorecard covers every hospital, and every measure in the data has an entry in the seed catalog.

Run `dbt docs generate && dbt docs serve` to browse the lineage graph.

---

## How to run

### 0. Prerequisites
* Python 3.11–3.13, a Snowflake account (ACCOUNTADMIN), Docker + [Astro CLI](https://www.astronomer.io/docs/astro/cli/install-cli) for Airflow.
* Run `snowflake/01_setup.sql` in a Snowsight worksheet. It registers your RSA public key and creates the databases.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # fill in account, user (login name), key path
```

### 1. Extract + load (API → Snowflake)
```bash
python extract/load_to_snowflake.py          # ~7 min, full refresh of the 4 raw tables
```

### 2. Transform (dbt)
```bash
cd dbt/hospital_quality
set -a; source ../../.env; set +a
dbt deps --profiles-dir .
dbt build --profiles-dir .                   # seed + 10 models + 46 tests
```

### 3. App
```bash
streamlit run streamlit_app/app.py
```

### 4. Orchestrate with Airflow (extra credit)
```bash
cd airflow
cp .env.example .env                         # same values; key path is inside the container
./sync_project.sh                            # copy extract/ + dbt project + key into include/
astro dev start                              # prints the Airflow UI URL
```
Then trigger **`hospital_quality_pipeline`**. A full run takes about 3 minutes. The Snowflake connection is defined through the `AIRFLOW_CONN_SNOWFLAKE_DEFAULT` env var (key-pair, `"authenticator": "SNOWFLAKE_JWT"`), so no UI setup is needed.

> **After changing `extract/` or the dbt project, re-run `./sync_project.sh`.** The container only sees the copies in `airflow/include/`.
> The DAG uses `max_active_runs=1`: runs overwrite the same raw tables and share dbt's package folder, so overlapping runs would race each other.

### Alternative extract: Fivetran Connector SDK
The same extraction logic is packaged as a Fivetran connector:
```bash
cd extract/fivetran_connector
fivetran debug --configuration configuration.json         # local test -> files/warehouse.db
fivetran deploy --api-key <BASE64_API_KEY> --destination <DESTINATION> \
    --connection cms_hospital_quality --configuration configuration.json
```
Then point dbt at the Fivetran schema: `RAW_DATABASE=<destination db>` and `RAW_SCHEMA=CMS_HOSPITAL_QUALITY` in `.env`.

### Offline mode (no Snowflake)
```bash
python extract/load_to_snowflake.py --duckdb                 # -> data/local.duckdb
cd dbt/hospital_quality && DBT_TARGET=local dbt build --profiles-dir .
DATA_BACKEND=duckdb streamlit run streamlit_app/app.py
```

---

## Design decisions

* **ELT, raw stays raw.** Raw tables keep every column as text, exactly as the API returns it. All typing and cleaning happens in dbt, where it is versioned and tested.
* **Full refresh.** CMS publishes complete quarterly snapshots without change timestamps, so each run replaces the raw tables. The Fivetran connector checkpoints after every page so an interrupted sync can resume.
* **Measure direction is data, not code.** `seeds/measure_catalog.csv` records whether higher is better for each of the 70 measures. `fct_hospital_measures` uses it to compute direction-adjusted percentiles and Better/Worse flags. A singular test fails if CMS adds a measure that is not in the catalog.
* **Cross-database SQL.** The models stick to portable SQL (`try_cast`, `median`, window functions). The one difference (date parsing) goes through `adapter.dispatch`, so the same project runs on Snowflake and on DuckDB.
* **Secrets never committed.** Key-pair auth everywhere. Credentials come from `.env` and env vars, and `*.p8` and `.env` are git-ignored.

## Limitations
* Star ratings cover about 58% of hospitals. Critical-access, psychiatric and VA hospitals are mostly unrated, so the app defaults to rated acute-care hospitals.
* Measures cover different time windows (for example, HCAHPS is 2025 and mortality is 2022–2025). The scorecard puts them side by side and does not adjust for this.
* Results are correlations across hospitals, not causal effects.
