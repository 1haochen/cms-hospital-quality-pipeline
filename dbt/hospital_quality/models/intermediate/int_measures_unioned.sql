-- Stack the three measure sources into one long table:
-- one row per hospital per measure, numeric score only.
with hcahps as (
    select facility_id, measure_id, measure_name, score,
           'HCAHPS' as measure_source, cast(null as varchar) as cms_compared_to_national,
           period_start_date, period_end_date
    from {{ ref('stg_cms__hcahps') }}
),

timely as (
    select facility_id, measure_id, measure_name, score,
           'Timely and Effective Care' as measure_source, cast(null as varchar) as cms_compared_to_national,
           period_start_date, period_end_date
    from {{ ref('stg_cms__timely_care') }}
),

complications as (
    select facility_id, measure_id, measure_name, score,
           'Complications and Deaths' as measure_source, cms_compared_to_national,
           period_start_date, period_end_date
    from {{ ref('stg_cms__complications') }}
)

select * from hcahps
union all
select * from timely
union all
select * from complications
