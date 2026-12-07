-- Key question: do 5-star hospitals beat 1-2-star hospitals?
select
    star_rating_tier,
    count(*)                              as hospitals,
    round(avg(pct_definitely_recommend), 1) as avg_pct_recommend,
    round(median(er_median_minutes), 0)     as median_er_minutes,
    round(avg(hospital_wide_death_rate), 2) as avg_hospital_wide_death_rate,
    round(avg(pct_sepsis_care), 1)          as avg_pct_sepsis_care
from {{ ref('fct_hospital_scorecard') }}
group by star_rating_tier
order by star_rating_tier
