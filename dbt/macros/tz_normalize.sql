{% macro tz_normalize(ts_col, tz_col) -%}
case
  when {{ ts_col }} like '%Z' then
    cast(
      timezone(
        {{ tz_col }},
        cast(strptime(replace({{ ts_col }}, 'Z', ''), '%Y-%m-%dT%H:%M:%S') as timestamp)
      ) as timestamp
    )
  else cast(strptime({{ ts_col }}, '%Y-%m-%d %H:%M:%S') as timestamp)
end
{%- endmacro %}

{% macro local_business_date(ts_col, tz_col) -%}
cast({{ tz_normalize(ts_col, tz_col) }} as date)
{%- endmacro %}

{% macro normalize_sku(sku_col) -%}
upper(trim(replace({{ sku_col }}, '-', '')))
{%- endmacro %}

{% macro latest_batch(relation, key_cols) -%}
select * from (
  select *, row_number() over (
    partition by {{ key_cols | join(', ') }}
    order by _loaded_at desc
  ) as _rn
  from {{ relation }}
) where _rn = 1
{%- endmacro %}
