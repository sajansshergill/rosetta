select
  ol.order_line_id,
  ol.order_id,
  o.store_id,
  o.channel_id,
  o.customer_id,
  o.order_date,
  ol.oms_sku,
  p.product_id,
  p.category,
  ol.quantity,
  ol.unit_price,
  ol.line_amount
from {{ ref('int_order_lines_deduped') }} ol
join {{ ref('stg_pos__orders') }} o using (order_id)
left join {{ ref('dim_product') }} p on ol.oms_sku = p.oms_sku
