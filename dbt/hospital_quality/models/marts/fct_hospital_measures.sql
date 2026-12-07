-- One row per hospital per measure (only rows with a numeric score), compared
-- with the national average and median across all reporting hospitals.
with scores as (
    select *
    from {{ ref('int_measures_unioned') }}
    where score is not null
),

with_national as (
    select
        s.*,
        avg(s.score)    over (partition by s.measure_id) as national_avg,
        median(s.score) over (partition by s.measure_id) as national_median,
        percent_rank()  over (partition by s.measure_id order by s.score) as score_percentile
    from scores as s
)

select
    w.facility_id || '-' || w.measure_id as hospital_measure_id,
    w.facility_id,
    w.measure_id,
    d.category,
    w.measure_source,
    w.score,
    w.national_avg,
    w.national_median,
    w.score - w.national_avg            as diff_from_national_avg,
    -- percentile where 1.0 = best, regardless of measure direction
    case when d.higher_is_better = false
         then 1 - w.score_percentile else w.score_percentile end as performance_percentile,
    case
        when d.higher_is_better is null then null
        when w.score = w.national_avg  then 'Same'
        when (w.score > w.national_avg) = d.higher_is_better then 'Better'
        else 'Worse'
    end as vs_national_avg,
    w.cms_compared_to_national,
    w.period_start_date,
    w.period_end_date
from with_national as w
inner join {{ ref('dim_measure') }} as d
    on d.measure_id = w.measure_id
