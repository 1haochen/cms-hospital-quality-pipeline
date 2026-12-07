-- One row per state: hospital counts and average quality, used for the map.
select
    state,
    count(*)                                            as hospitals,
    count(overall_star_rating)                          as rated_hospitals,
    avg(overall_star_rating)                            as avg_star_rating,
    avg(case when overall_star_rating >= 4 then 1.0
             when overall_star_rating is not null then 0.0 end) as pct_4_5_star,
    avg(pct_definitely_recommend)                       as avg_pct_definitely_recommend,
    median(er_median_minutes)                           as median_er_minutes,
    avg(pct_sepsis_care)                                as avg_pct_sepsis_care,
    avg(hospital_wide_death_rate)                       as avg_hospital_wide_death_rate
from {{ ref('fct_hospital_scorecard') }}
group by state
