{% snapshot scd2_store %}
{{
  config(
    target_schema='snapshots',
    unique_key='store_id',
    strategy='check',
    check_cols=['store_name', 'region', 'timezone', 'store_type'],
  )
}}
select store_id, store_name, region, timezone, store_type
from {{ ref('stores') }}
{% endsnapshot %}
