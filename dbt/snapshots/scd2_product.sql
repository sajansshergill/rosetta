{% snapshot scd2_product %}
{{
  config(
    target_schema='snapshots',
    unique_key='product_id',
    strategy='check',
    check_cols=['product_name', 'category', 'unit_price', 'wms_sku'],
  )
}}
select
  product_id,
  oms_sku,
  wms_sku,
  product_name,
  category,
  cast(unit_price as double) as unit_price
from {{ ref('sku_mapping') }}
{% endsnapshot %}
