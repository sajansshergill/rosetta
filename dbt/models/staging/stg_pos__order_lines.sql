with latest as (
  {{ latest_batch(source('bronze', 'pos_order_lines'), ['order_line_id']) }}
)
select
  order_line_id,
  order_id,
  cast(line_number as integer) as line_number,
  oms_sku,
  cast(quantity as integer) as quantity,
  cast(unit_price as double) as unit_price,
  {{ money_round('line_amount') }} as line_amount,
  _batch_id,
  _loaded_at
from latest
