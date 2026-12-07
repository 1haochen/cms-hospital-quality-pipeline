-- One row per hospital per Complications & Deaths measure, with CMS's own
-- comparison to the national rate normalised to Better / No Different / Worse.
with source as (
    select * from {{ source('cms', 'raw_complications') }}
)

select
    facility_id,
    measure_id,
    measure_name,
    {{ to_number('score') }}            as score,
    {{ to_number('lower_estimate') }}   as lower_estimate,
    {{ to_number('higher_estimate') }}  as higher_estimate,
    {{ to_int('denominator') }}         as denominator,
    case
        when compared_to_national like 'Better%'       then 'Better'
        when compared_to_national like 'No Different%' then 'No Different'
        when compared_to_national like 'Worse%'        then 'Worse'
    end                                 as cms_compared_to_national,
    {{ parse_us_date('start_date') }}   as period_start_date,
    {{ parse_us_date('end_date') }}     as period_end_date
from source
