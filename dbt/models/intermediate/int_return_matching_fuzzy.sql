with candidates as (
  select
    r.refund_id,
    ol.order_line_id,
    o.order_id,
    abs(date_diff('day', o.order_date, r.refund_date)) as days_apart,
    row_number() over (
      partition by r.refund_id
      order by abs(date_diff('day', o.order_date, r.refund_date)), ol.order_line_id
    ) as rn
  from {{ ref('stg_returns__refunds') }} r
  join {{ ref('stg_pos__orders') }} o
    on r.customer_id = o.customer_id
   and r.customer_id is not null
  join {{ ref('int_order_lines_deduped') }} ol
    on o.order_id = ol.order_id
   and r.oms_sku = ol.oms_sku
   and abs(ol.unit_price * r.quantity - r.refund_amount) < 0.02
  where r.original_order_id is null
    and r.refund_date between o.order_date and o.order_date + interval 45 day
    and r.refund_id not in (select refund_id from {{ ref('int_return_matching_exact') }})
)
select
  refund_id,
  order_line_id,
  order_id,
  'fuzzy' as match_method,
  greatest(0.5, 1.0 - days_apart / 45.0) as match_confidence
from candidates
where rn = 1
