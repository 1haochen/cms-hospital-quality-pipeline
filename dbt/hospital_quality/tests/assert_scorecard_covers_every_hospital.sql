-- The scorecard must have exactly one row for every hospital in dim_hospital.
select 'row count mismatch' as issue
from (select count(*) as n from {{ ref('dim_hospital') }}) as d
cross join (select count(*) as n from {{ ref('fct_hospital_scorecard') }}) as s
where d.n <> s.n
