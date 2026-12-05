select
  r.refund_id,
  r.store_id,
  r.channel_id,
  r.customer_id,
  r.refund_date,
  r.oms_sku,
  r.quantity,
  r.refund_amount,
  r.is_exchange,
  r.reason_code,
  b.order_id,
  b.order_line_id,
  b.match_method,
  b.match_confidence,
  b.refund_id is null as is_orphan
from {{ ref('stg_returns__refunds') }} r
left join {{ ref('bridge_return_to_order_line') }} b using (refund_id)
