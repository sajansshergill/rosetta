-- Q4. Day-over-day change in daily sales per store, from clean_lines.
-- Output: store_id, order_date, daily_sales, prev_day_sales, change
--   prev_day_sales = the store's previous row's daily_sales (NULL on its first day)
--   change         = daily_sales - prev_day_sales (NULL on its first day)
-- ordered by store_id, order_date
with daily as (
    select store_id, order_date, sum(line_amount) as daily_sales
    from clean_lines
    group by store_id, order_date
)

select
    store_id,
    order_date,
    daily_sales,
    lag(daily_sales) over (partition by store_id order by order_date) as prev_day_sales,
    daily_sales - lag(daily_sales) over (partition by store_id order by order_date) as change
from daily
order by store_id, order_date