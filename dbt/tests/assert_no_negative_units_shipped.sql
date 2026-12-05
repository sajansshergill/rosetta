select *
from {{ ref('mart_units_shipped') }}
where units_shipped < 0
