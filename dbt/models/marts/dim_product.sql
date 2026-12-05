select
  product_id,
  oms_sku,
  wms_sku,
  product_name,
  category,
  cast(unit_price as double) as unit_price
from {{ ref('sku_mapping') }}
