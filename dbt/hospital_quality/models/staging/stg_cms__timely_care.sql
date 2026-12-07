-- One row per hospital per Timely & Effective Care measure.
-- Scores are numeric except EDV (ER volume), which is a category.
with source as (
    select * from {{ source('cms', 'raw_timely_care') }}
)

select
    facility_id,
    measure_id,
    measure_name,
    _condition                          as condition,
    {{ to_number('score') }}            as score,
    case when measure_id = 'EDV' then lower({{ clean_text('score') }}) end as score_category,
    {{ to_int('"SAMPLE"') }}            as sample_size,  -- SAMPLE is a reserved word in Snowflake
    {{ parse_us_date('start_date') }}   as period_start_date,
    {{ parse_us_date('end_date') }}     as period_end_date
from source
