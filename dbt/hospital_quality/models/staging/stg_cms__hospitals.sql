-- One row per hospital: cleaned names, typed star rating, grouped ownership,
-- and a Chicago-metro flag.
with source as (
    select * from {{ source('cms', 'raw_hospitals') }}
),

renamed as (
    select
        facility_id,
        facility_name,
        address,
        citytown                                        as city,
        state,
        zip_code,
        upper(countyparish)                             as county,
        telephone_number                                as phone,
        hospital_type,
        hospital_ownership                              as ownership,
        emergency_services = 'Yes'                      as has_emergency_services,
        {{ to_int('hospital_overall_rating') }}         as overall_star_rating,
        {{ to_int('count_of_mort_measures_better') }}   as mortality_measures_better,
        {{ to_int('count_of_mort_measures_no_different') }} as mortality_measures_no_different,
        {{ to_int('count_of_mort_measures_worse') }}    as mortality_measures_worse,
        {{ to_int('count_of_safety_measures_better') }} as safety_measures_better,
        {{ to_int('count_of_safety_measures_worse') }}  as safety_measures_worse,
        {{ to_int('count_of_readm_measures_better') }}  as readmission_measures_better,
        {{ to_int('count_of_readm_measures_worse') }}   as readmission_measures_worse
    from source
)

select
    *,
    -- Collapse 12 CMS ownership types into 3 groups (+ federal/tribal)
    case
        when ownership like 'Voluntary non-profit%'          then 'Non-profit'
        when ownership in ('Proprietary', 'Physician')       then 'For-profit'
        when ownership like 'Government - Federal'
          or ownership in ('Veterans Health Administration',
                           'Department of Defense', 'Tribal') then 'Federal / Tribal'
        when ownership like 'Government%'                    then 'State / Local Government'
        else 'Other'
    end as ownership_group,
    -- Chicago metropolitan area (Illinois counties of the Chicago MSA)
    state = 'IL'
      and county in ('COOK', 'DU PAGE', 'DUPAGE', 'KANE', 'KENDALL', 'LAKE',
                     'MC HENRY', 'MCHENRY', 'WILL', 'GRUNDY', 'DE KALB', 'DEKALB')
        as is_chicago_area
from renamed
