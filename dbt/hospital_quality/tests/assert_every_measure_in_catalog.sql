-- Every measure that appears in the data must be described in the
-- measure_catalog seed (otherwise its direction/category is unknown).
select measure_id
from {{ ref('dim_measure') }}
where measure_id not in (select measure_id from {{ ref('measure_catalog') }})
