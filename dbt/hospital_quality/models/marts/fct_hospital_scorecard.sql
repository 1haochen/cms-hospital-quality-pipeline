-- One row per hospital: the key measures pivoted into columns next to the
-- hospital's attributes. This is the main table behind the Streamlit app.
with pivoted as (
    select
        facility_id,
        max(case when measure_id = 'H_RECMND_DY'       then score end) as pct_definitely_recommend,
        max(case when measure_id = 'H_HSP_RATING_9_10' then score end) as pct_rating_9_10,
        max(case when measure_id = 'H_COMP_1_LINEAR_SCORE' then score end) as nurse_communication_score,
        max(case when measure_id = 'H_COMP_2_LINEAR_SCORE' then score end) as doctor_communication_score,
        max(case when measure_id = 'H_CLEAN_LINEAR_SCORE'  then score end) as cleanliness_score,
        max(case when measure_id = 'OP_18b'      then score end) as er_median_minutes,
        max(case when measure_id = 'OP_22'       then score end) as pct_left_er_before_seen,
        max(case when measure_id = 'SEP_1'       then score end) as pct_sepsis_care,
        max(case when measure_id = 'MORT_30_AMI' then score end) as death_rate_heart_attack,
        max(case when measure_id = 'MORT_30_HF'  then score end) as death_rate_heart_failure,
        max(case when measure_id = 'MORT_30_PN'  then score end) as death_rate_pneumonia,
        max(case when measure_id = 'MORT_30_STK' then score end) as death_rate_stroke,
        max(case when measure_id = 'Hybrid_HWM'  then score end) as hospital_wide_death_rate,
        max(case when measure_id = 'PSI_90'      then score end) as patient_safety_index,
        -- share of this hospital's measures that beat the national average
        avg(case when vs_national_avg = 'Better' then 1.0
                 when vs_national_avg in ('Worse', 'Same') then 0.0 end) as pct_measures_better_than_avg,
        count(*) as measures_reported
    from {{ ref('fct_hospital_measures') }}
    group by facility_id
),

er_volume as (
    select facility_id, score_category as er_volume
    from {{ ref('stg_cms__timely_care') }}
    where measure_id = 'EDV'
)

select
    h.facility_id,
    h.facility_name,
    h.city,
    h.state,
    h.county,
    h.hospital_type,
    h.ownership_group,
    h.has_emergency_services,
    h.is_chicago_area,
    h.overall_star_rating,
    h.star_rating_tier,
    h.patient_survey_star_rating,
    e.er_volume,
    p.pct_definitely_recommend,
    p.pct_rating_9_10,
    p.nurse_communication_score,
    p.doctor_communication_score,
    p.cleanliness_score,
    p.er_median_minutes,
    p.pct_left_er_before_seen,
    p.pct_sepsis_care,
    p.death_rate_heart_attack,
    p.death_rate_heart_failure,
    p.death_rate_pneumonia,
    p.death_rate_stroke,
    p.hospital_wide_death_rate,
    p.patient_safety_index,
    p.pct_measures_better_than_avg,
    coalesce(p.measures_reported, 0) as measures_reported
from {{ ref('dim_hospital') }} as h
left join pivoted   as p on p.facility_id = h.facility_id
left join er_volume as e on e.facility_id = h.facility_id
