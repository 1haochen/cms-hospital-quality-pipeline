-- One row per hospital: descriptive attributes + CMS overall star rating.
select
    h.facility_id,
    h.facility_name,
    h.address,
    h.city,
    h.state,
    h.zip_code,
    h.county,
    h.hospital_type,
    h.ownership,
    h.ownership_group,
    h.has_emergency_services,
    h.is_chicago_area,
    h.overall_star_rating,
    case
        when h.overall_star_rating >= 4 then 'High (4-5 stars)'
        when h.overall_star_rating = 3  then 'Middle (3 stars)'
        when h.overall_star_rating <= 2 then 'Low (1-2 stars)'
        else 'Not rated'
    end as star_rating_tier,
    s.star_rating as patient_survey_star_rating,
    s.completed_surveys,
    h.mortality_measures_better,
    h.mortality_measures_no_different,
    h.mortality_measures_worse,
    h.safety_measures_better,
    h.safety_measures_worse,
    h.readmission_measures_better,
    h.readmission_measures_worse
from {{ ref('stg_cms__hospitals') }} as h
left join {{ ref('stg_cms__hcahps') }} as s
    on s.facility_id = h.facility_id
   and s.measure_id = 'H_STAR_RATING'
