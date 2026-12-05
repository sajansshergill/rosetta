select
  r.refund_id,
  ol.order_line_id,
  r.original_order_id as order_id,
  'exact' as match_method,
  1.0 as match_confidence
from {{ ref('stg_returns__refunds') }} r
join {{ ref('int_order_lines_deduped') }} ol
  on r.original_order_id = ol.order_id
 and r.oms_sku = ol.oms_sku
where r.original_order_id is not null
