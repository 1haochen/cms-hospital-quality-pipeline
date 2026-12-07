-- One row per hospital per HCAHPS summary measure. Each measure reports its
-- value in exactly one of three columns; `score` coalesces them.
with source as (
    select * from {{ source('cms', 'raw_hcahps') }}
)

select
    facility_id,
    hcahps_measure_id                                   as measure_id,
    hcahps_question                                     as measure_name,
    {{ to_int('patient_survey_star_rating') }}          as star_rating,
    {{ to_number('hcahps_answer_percent') }}            as answer_percent,
    {{ to_number('hcahps_linear_mean_value') }}         as linear_mean_value,
    coalesce(
        {{ to_number('hcahps_answer_percent') }},
        {{ to_number('hcahps_linear_mean_value') }},
        {{ to_number('patient_survey_star_rating') }}
    )                                                   as score,
    {{ to_int('number_of_completed_surveys') }}         as completed_surveys,
    {{ to_number('survey_response_rate_percent') }}     as survey_response_rate_pct,
    {{ parse_us_date('start_date') }}                   as period_start_date,
    {{ parse_us_date('end_date') }}                     as period_end_date
from source
