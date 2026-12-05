select * from {{ ref('int_return_matching_exact') }}
union all
select * from {{ ref('int_return_matching_fuzzy') }}
