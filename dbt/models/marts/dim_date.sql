with bounds as (
  select min(d) as start_date, max(d) as end_date from (
    select order_date as d from {{ ref('stg_pos__orders') }}
    union all select refund_date from {{ ref('stg_returns__refunds') }}
    union all select ship_date from {{ ref('stg_wms__shipments') }}
    union all select posting_date from {{ ref('stg_gl__entries') }}
  )
),
spine as (
  select cast(generate_series as date) as date_day
  from bounds, generate_series(start_date, end_date, interval 1 day)
)
select
  date_day as date_key,
  date_day,
  extract(year from date_day)::int as year,
  extract(month from date_day)::int as month,
  extract(day from date_day)::int as day_of_month,
  dayname(date_day) as day_name,
  date_trunc('week', date_day)::date as week_start,
  date_trunc('month', date_day)::date as month_start
from spine
