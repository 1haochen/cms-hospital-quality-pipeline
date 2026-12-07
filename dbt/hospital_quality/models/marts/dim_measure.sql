-- One row per quality measure: full CMS name from the data plus the curated
-- short name, category, unit and direction (higher/lower is better) from the
-- measure_catalog seed.
with measures_in_data as (
    select
        measure_id,
        max(measure_source) as measure_source,
        max(measure_name)   as measure_name,
        count(score)        as hospitals_reporting
    from {{ ref('int_measures_unioned') }}
    group by measure_id
)

select
    m.measure_id,
    coalesce(c.measure_short_name, m.measure_name) as measure_short_name,
    m.measure_name,
    m.measure_source,
    coalesce(c.category, 'Other')                  as category,
    c.unit,
    c.higher_is_better,
    coalesce(c.is_key_measure, false)              as is_key_measure,
    m.hospitals_reporting
from measures_in_data as m
left join {{ ref('measure_catalog') }} as c
    on c.measure_id = m.measure_id
