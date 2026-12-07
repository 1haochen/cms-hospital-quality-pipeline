-- One-time Snowflake setup for the Hospital Quality pipeline.
-- Run in a Snowsight worksheet as ACCOUNTADMIN.

-- 1. Key-pair authentication for scripts, dbt, Streamlit and Airflow.
--    Generate the key locally first:
--      openssl genrsa 2048 | openssl pkcs8 -topk8 -inform PEM -out rsa_key.p8 -nocrypt
--      openssl rsa -in rsa_key.p8 -pubout -out rsa_key.pub
--    Paste the body of rsa_key.pub (without the BEGIN/END lines):
ALTER USER SET RSA_PUBLIC_KEY = '<contents of rsa_key.pub>';

-- 2. Compute
CREATE WAREHOUSE IF NOT EXISTS COMPUTE_WH
    WAREHOUSE_SIZE = XSMALL AUTO_SUSPEND = 60 AUTO_RESUME = TRUE;

-- 3. Storage layers
CREATE DATABASE IF NOT EXISTS RAW;                -- raw API data (extract/load_to_snowflake.py)
CREATE SCHEMA   IF NOT EXISTS RAW.CMS_HOSPITAL;
CREATE DATABASE IF NOT EXISTS DBT_DB;             -- dbt output: HQ_STAGING (views), HQ_MARTS (tables)

-- If using the Fivetran connector instead, Fivetran creates
-- <destination database>.CMS_HOSPITAL_QUALITY itself; point dbt at it with
-- RAW_DATABASE / RAW_SCHEMA in .env.
