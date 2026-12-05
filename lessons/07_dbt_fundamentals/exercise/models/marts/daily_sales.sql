{{ config(materialized='table') }}

select
  o.store_id,
  s.region,
  o.order_date,
  count(distinct o.order_id) as orders,
  round(sum(o.amount), 2) as sales
from {{ ref("stg_orders") }} o
left join {{ ref("stores") }} s
  on o.store_id = s.store_id
group by 1, 2, 3
